"""Stream a track's audio from YouTube, using yt-dlp. Songs from !testsongs get a tone from FFmpeg instead."""

import asyncio
import io
import logging
import shlex
import subprocess
import sys
import time

import src.messages as msg
from src.player.player_session import PlaybackError
from src.player.track import Track
from src.sources.tone_songs import TONE_SONGS, tone_command

logger = logging.getLogger(__name__)

YTDLP_AUDIO_FORMAT = "bestaudio[ext=m4a]/bestaudio/best"
STREAM_START_TIMEOUT_SECONDS = 30


async def start_audio_stream(track: Track) -> subprocess.Popen:
    """Start yt-dlp for the track (or FFmpeg for a test song), and return the process once audio arrives on stdout.

    Raises PlaybackError if no audio comes. The caller stops it with stop_stream_process().
    """
    if track in TONE_SONGS:
        return await start_stream_process(tone_command(TONE_SONGS[track]), timeout=STREAM_START_TIMEOUT_SECONDS)

    # yt-dlp downloads the audio itself and pipes it to FFmpeg. YouTube can hand out stream
    # URLs that are only valid after a few seconds (yt-dlp's "available_at"); yt-dlp waits
    # for that, while FFmpeg would request right away and get 403 Forbidden.
    command = [sys.executable, "-m", "yt_dlp", "--quiet", "--no-warnings", "--no-playlist",
               "--format", YTDLP_AUDIO_FORMAT, "--output", "-", track.webpage_url]
    # shlex.join adds quotes where a shell needs them, so the logged command can be pasted and run
    logger.debug("Starting yt-dlp: %s", shlex.join(command))
    started = time.monotonic()
    try:
        process = await start_stream_process(command, timeout=STREAM_START_TIMEOUT_SECONDS)
    except RuntimeError as error:
        logger.warning("yt-dlp failed to start '%s': %s", track.title, error)
        raise PlaybackError(describe_stream_error(str(error))) from error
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


async def start_stream_process(args: list[str], timeout: float) -> subprocess.Popen:
    """Start a process that writes audio to stdout, and wait until its first bytes arrive.

    Raises RuntimeError if it exits without output (e.g. YouTube refused the stream)
    or produces nothing within the timeout. The waiting does not consume any output.
    """
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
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
