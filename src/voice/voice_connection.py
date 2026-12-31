import asyncio
import io
import logging
import subprocess
import tempfile
from collections.abc import Callable, Coroutine
from typing import Any

import discord

import src.messages.texts as msg
from src.player.track import Track
from src.sources.audio_stream import start_audio_stream, stop_stream_process, stream_failure

logger = logging.getLogger(__name__)

FFMPEG_OPTIONS = "-vn"
# Only real errors on FFmpeg's stderr, so anything written there means playback failed
FFMPEG_BEFORE_OPTIONS = "-v error"


class DiscordVoiceConnection:
    """VoiceConnection backed by a discord VoiceClient, streaming through yt-dlp and FFmpeg."""

    def __init__(self, vc: discord.VoiceClient):
        self._vc = vc

    def is_playing(self) -> bool:
        return self._vc.is_playing()

    def is_paused(self) -> bool:
        return self._vc.is_paused()

    def human_count(self) -> int:
        return sum(1 for member in self._vc.channel.members if not member.bot)

    async def play(self, track: Track, on_end: Callable[[str | None], Coroutine[Any, Any, None]]) -> None:
        loop = asyncio.get_running_loop()

        downloader = await start_audio_stream(track)
        stdout = downloader.stdout
        assert isinstance(stdout, io.BufferedReader)

        ffmpeg_errors = tempfile.TemporaryFile()
        source = discord.FFmpegPCMAudio(
            source=stdout,
            pipe=True,
            executable="ffmpeg",
            before_options=FFMPEG_BEFORE_OPTIONS,
            options=FFMPEG_OPTIONS,
            stderr=ffmpeg_errors,
        )

        # discord calls after= from its audio thread, so hand on_end back to the event loop
        def after(error: Exception | None) -> None:
            failure = self._playback_failure(track, error, ffmpeg_errors, downloader)
            # FFmpeg is gone (track ended, skip, stop); yt-dlp would otherwise block on a full pipe
            stop_stream_process(downloader)
            asyncio.run_coroutine_threadsafe(on_end(failure), loop)

        self._vc.play(source, after=after)

    @staticmethod
    def _playback_failure(track: Track, error: Exception | None, ffmpeg_errors, downloader: subprocess.Popen) -> str | None:
        """Why playback stopped early, as a reason for users, or None if it ended normally.

        A skip or stop kills FFmpeg without errors while yt-dlp is still running, so it counts as normal.
        """
        ffmpeg_errors.seek(0)
        ffmpeg_output = ffmpeg_errors.read().decode(errors="replace").strip()
        ffmpeg_errors.close()

        if error is not None:
            logger.warning("Failed while playing '%s': %s", track.title, error)
            return msg.PLAYBACK_FAIL_UNKNOWN

        if ffmpeg_output:
            logger.warning("FFmpeg failed while playing '%s': %s", track.title, ffmpeg_output)
            return msg.PLAYBACK_FAIL_DECODE

        return stream_failure(track, downloader)

    def pause(self) -> None:
        self._vc.pause()

    def resume(self) -> None:
        self._vc.resume()

    def stop(self) -> None:
        self._vc.stop()

    async def disconnect(self) -> None:
        await self._vc.disconnect()
