import asyncio
import io
import shutil
import tempfile

import discord
import pytest

from src.sources.audio_stream import start_audio_stream, stop_stream_process
from src.sources.tone_songs import TONE_SONG_SECONDS, TONE_SONGS
from src.voice.voice_connection import FFMPEG_BEFORE_OPTIONS, FFMPEG_OPTIONS

DISCORD_BYTES_PER_SECOND = 48000 * 2 * 2  # samples per second, 2 channels, 2 bytes per sample


async def decode_like_the_bot(track) -> tuple[bytes, bytes]:
    """The sound the bot would send to Discord, and what FFmpeg wrote to stderr meanwhile."""
    process = await start_audio_stream(track)
    assert isinstance(process.stdout, io.BufferedReader)

    # discord.py adds FFmpeg options of its own, so use its class instead of running FFmpeg here
    with tempfile.TemporaryFile() as errors:
        source = discord.FFmpegPCMAudio(
            process.stdout, pipe=True, before_options=FFMPEG_BEFORE_OPTIONS, options=FFMPEG_OPTIONS, stderr=errors,
        )
        sound = b"".join(iter(source.read, b""))
        source.cleanup()
        stop_stream_process(process)
        errors.seek(0)
        return sound, errors.read()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
def test_each_song_plays_its_own_tone_at_full_length_without_errors():
    sounds = []
    for track in TONE_SONGS:
        sound, errors = asyncio.run(decode_like_the_bot(track))

        assert errors == b""  # the bot reports a song as failed if FFmpeg writes anything here
        assert len(sound) == TONE_SONG_SECONDS * DISCORD_BYTES_PER_SECOND
        assert any(sound)  # not silence
        sounds.append(sound)

    assert len(set(sounds)) == len(TONE_SONGS)
