"""Stream a track's audio from YouTube, using yt-dlp. Songs from !testsongs get a tone from FFmpeg instead."""

import asyncio
import io
import json
import logging
import shlex
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from typing import IO

import src.messages.texts as msg
from src.player.player_session import PlaybackError
from src.player.track import Track
from src.sources.tone_songs import TONE_SONGS, tone_command

logger = logging.getLogger(__name__)

YTDLP_AUDIO_FORMAT = "bestaudio[ext=m4a]/bestaudio/best"
# yt-dlp downloads the audio itself and pipes it to FFmpeg. YouTube can hand out stream
# URLs that are only valid after a few seconds (yt-dlp's "available_at"); yt-dlp waits
# for that, while FFmpeg would request right away and get 403 Forbidden.
YTDLP = (sys.executable, "-m", "yt_dlp")
YTDLP_OPTIONS = ("--quiet", "--no-warnings", "--no-playlist", "--format", YTDLP_AUDIO_FORMAT, "--output", "-")

STREAM_START_TIMEOUT_SECONDS = 30
# Shorter, because a normal start is tried after it
DETAILS_START_TIMEOUT_SECONDS = 15
# YouTube's audio links work for 6 hours. Long songs are downloaded in several requests, so the link
# must last until the song is over: a song can be 30 minutes long and be paused for a while too.
DETAILS_MAX_AGE_SECONDS = 4 * 60 * 60


async def start_audio_stream(track: Track, ytdlp: Sequence[str] = YTDLP) -> subprocess.Popen:
    """Start yt-dlp for the track (or FFmpeg for a test song), and return the process once audio arrives on stdout.

    Raises PlaybackError if no audio comes. The caller stops it with stop_stream_process().
    ytdlp is the command that runs yt-dlp; tests pass a fake one.
    """
    if track in TONE_SONGS:
        return await start_stream_process(tone_command(TONE_SONGS[track]), timeout=STREAM_START_TIMEOUT_SECONDS)

    if track.stream_details is not None and _is_recent(track, track.stream_details):
        try:
            return await _start_from_details(track, track.stream_details, ytdlp)
        except RuntimeError as error:
            # YouTube can refuse the links early, for example if the bot's IP address has changed
            logger.warning("Search details failed for '%s', looking it up again: %s", track.title, error)

    try:
        return await _start_ytdlp(track, [*ytdlp, *YTDLP_OPTIONS, track.webpage_url], STREAM_START_TIMEOUT_SECONDS)
    except RuntimeError as error:
        logger.warning("yt-dlp failed to start '%s': %s", track.title, error)
        raise PlaybackError(describe_stream_error(str(error))) from error


def _is_recent(track: Track, details: str) -> bool:
    """Whether the search was recent enough for its audio links to last the whole song."""
    age = time.time() - json.loads(details)["epoch"]  # yt-dlp's name for when it looked the video up
    logger.debug("Search details for '%s': age=%.0f s, max=%s s", track.title, age, DETAILS_MAX_AGE_SECONDS)
    return age < DETAILS_MAX_AGE_SECONDS


async def _start_from_details(track: Track, details: str, ytdlp: Sequence[str]) -> subprocess.Popen:
    """Start yt-dlp with what the search already found out, so it doesn't look the video up a second time."""
    # yt-dlp reads the details from stdin ("-"). A file rather than a pipe: they are too long to fit in
    # a pipe at once, so writing them would block the bot until yt-dlp has started and reads them.
    with tempfile.TemporaryFile() as stdin:
        stdin.write(details.encode())
        stdin.seek(0)
        command = [*ytdlp, *YTDLP_OPTIONS, "--load-info-json", "-"]
        return await _start_ytdlp(track, command, DETAILS_START_TIMEOUT_SECONDS, stdin)


async def _start_ytdlp(
    track: Track, command: list[str], timeout: float, stdin: IO[bytes] | None = None,
) -> subprocess.Popen:
    # shlex.join adds quotes where a shell needs them, so the logged command can be pasted and run
    # (one that ends in "--load-info-json -" also needs the details on stdin)
    logger.debug("Starting yt-dlp: %s", shlex.join(command))
    started = time.monotonic()
    process = await start_stream_process(command, timeout, stdin)
    logger.debug("yt-dlp audio for '%s' started after %.1f s", track.title, time.monotonic() - started)
    return process


def stream_failure(track: Track, process: subprocess.Popen) -> str | None:
    """Why yt-dlp stopped early, as a reason for users, or None if it finished or is still running."""
    if process.poll() in (None, 0):
        return None

    assert process.stderr is not None
    error = process.stderr.read().decode(errors="replace").strip()
    logger.warning("yt-dlp failed while playing '%s': %s", track.title, error)
    return describe_stream_error(error)


async def start_stream_process(
    args: list[str], timeout: float, stdin: IO[bytes] | None = None,
) -> subprocess.Popen:
    """Start a process that writes audio to stdout, and wait until its first bytes arrive.

    Raises RuntimeError if it exits without output (e.g. YouTube refused the stream)
    or produces nothing within the timeout. The waiting does not consume any output.
    """
    process = subprocess.Popen(args, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stdout = process.stdout
    assert isinstance(stdout, io.BufferedReader) and process.stderr is not None  # what Popen gives for PIPE

    loop = asyncio.get_running_loop()
    try:
        first_bytes = await asyncio.wait_for(loop.run_in_executor(None, stdout.peek), timeout)
    except asyncio.TimeoutError:
        stop_stream_process(process)
        raise RuntimeError(f"No audio after {timeout} seconds")
    except asyncio.CancelledError:  # the track was skipped before its audio began
        stop_stream_process(process)
        raise

    if not first_bytes:
        process.wait()
        error = process.stderr.read().decode(errors="replace").strip().splitlines()
        raise RuntimeError(error[-1] if error else f"Stream process exited with code {process.returncode}")

    return process


def describe_stream_error(error: str) -> str:
    """Turn yt-dlp's error text into a short reason for users."""
    text = error.lower()
    if "403" in text or "forbidden" in text:
        return msg.PLAYBACK_FAIL_FORBIDDEN
    if "unavailable" in text or "private video" in text:
        return msg.PLAYBACK_FAIL_UNAVAILABLE
    if "no audio after" in text:
        return msg.PLAYBACK_FAIL_TIMEOUT
    return msg.PLAYBACK_FAIL_UNKNOWN


def stop_stream_process(process: subprocess.Popen) -> None:
    process.kill()
    process.wait()
    if process.stdout is not None:
        process.stdout.close()
    if process.stderr is not None:
        process.stderr.close()
