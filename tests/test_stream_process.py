import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time

import pytest

from src.player.player_session import PlaybackError
from src.player.track import Track
from src.sources.audio_stream import (
    DETAILS_MAX_AGE_SECONDS, describe_stream_error, start_audio_stream, start_stream_process, stop_stream_process,
)
from src.voice.voice_connection import DiscordVoiceConnection
import src.messages.texts as msg

TRACK = Track(title="Song", webpage_url="https://youtu.be/x", duration=60)


def python(code: str) -> list[str]:
    return [sys.executable, "-c", code]


def test_returns_process_once_output_arrives_without_consuming_it():
    async def scenario():
        process = await start_stream_process(python("import sys; sys.stdout.write('audio')"), timeout=10)
        assert process.stdout is not None
        data = process.stdout.read()
        stop_stream_process(process)
        return data

    assert asyncio.run(scenario()) == b"audio"


def test_raises_with_last_error_line_when_process_exits_without_output():
    code = "import sys; sys.stderr.write('WARNING: x\\nERROR: HTTP Error 403: Forbidden\\n'); sys.exit(1)"

    with pytest.raises(RuntimeError, match="HTTP Error 403"):
        asyncio.run(start_stream_process(python(code), timeout=10))


def test_raises_when_no_output_within_timeout():
    with pytest.raises(RuntimeError, match="No audio"):
        asyncio.run(start_stream_process(python("import time; time.sleep(30)"), timeout=0.5))


def test_cancelling_the_wait_stops_the_process(tmp_path):
    pid_file = tmp_path / "pid"
    code = f"import os, time; open({str(pid_file)!r}, 'w').write(str(os.getpid())); time.sleep(30)"

    async def scenario():
        start = asyncio.create_task(start_stream_process(python(code), timeout=20))
        while not pid_file.exists() or not pid_file.read_text():
            await asyncio.sleep(0.01)

        start.cancel()
        with pytest.raises(asyncio.CancelledError):
            await start

    asyncio.run(scenario())

    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text()), 0)  # signal 0 only checks that the process exists


# Answers like yt-dlp: plays the details from stdin if they are usable, or else the address it was given
FAKE_YTDLP = python('''
import json, sys
if "--load-info-json" in sys.argv:
    details = json.load(sys.stdin)
    if details["link"] == "refused":
        sys.exit("ERROR: HTTP Error 403: Forbidden")
    print("details", len(details["link"]), end="")
elif sys.argv[-1] == "https://youtu.be/gone":
    sys.exit("ERROR: This video is unavailable")
else:
    print("looked up", sys.argv[-1], end="")
''')


def details(link: str, age: int = 0) -> str:
    return json.dumps({"link": link, "epoch": int(time.time()) - age})


def streamed(url: str, stream_details: str | None) -> bytes:
    async def scenario():
        process = await start_audio_stream(Track("Song", url, 60, stream_details=stream_details), ytdlp=FAKE_YTDLP)
        assert process.stdout is not None
        data = process.stdout.read()
        stop_stream_process(process)
        return data

    return asyncio.run(scenario())


def test_stream_uses_the_details_from_the_search():
    # Longer than fits in a pipe at once (64 KB), like real ones
    assert streamed("https://youtu.be/x", details("x" * 200_000)) == b"details 200000"


def test_stream_looks_the_video_up_again_when_youtube_refuses_the_details():
    assert streamed("https://youtu.be/x", details("refused")) == b"looked up https://youtu.be/x"


def test_stream_looks_the_video_up_again_when_the_details_are_old():
    old = details("works", age=DETAILS_MAX_AGE_SECONDS + 1)

    assert streamed("https://youtu.be/x", old) == b"looked up https://youtu.be/x"


def test_stream_without_details_looks_the_video_up():
    assert streamed("https://youtu.be/x", None) == b"looked up https://youtu.be/x"


def test_stream_fails_with_the_reason_from_the_second_try():
    with pytest.raises(PlaybackError, match=msg.PLAYBACK_FAIL_UNAVAILABLE):
        streamed("https://youtu.be/gone", details("refused"))


def test_describe_stream_error_maps_known_failures():
    assert describe_stream_error("ERROR: unable to download video data: HTTP Error 403: Forbidden") == msg.PLAYBACK_FAIL_FORBIDDEN
    assert describe_stream_error("ERROR: [youtube] abc: This video is unavailable") == msg.PLAYBACK_FAIL_UNAVAILABLE
    assert describe_stream_error("No audio after 30 seconds") == msg.PLAYBACK_FAIL_TIMEOUT
    assert describe_stream_error("something new") == msg.PLAYBACK_FAIL_UNKNOWN


def finished_process(code: str) -> subprocess.Popen:
    process = subprocess.Popen(python(code), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    process.wait()
    return process


def errors_file(text: str):
    file = tempfile.TemporaryFile()
    file.write(text.encode())
    return file


def test_normal_end_is_not_a_failure():
    downloader = finished_process("pass")

    assert DiscordVoiceConnection._playback_failure(TRACK, None, errors_file(""), downloader) is None


def test_ffmpeg_errors_mean_the_audio_could_not_be_decoded():
    downloader = finished_process("pass")

    failure = DiscordVoiceConnection._playback_failure(TRACK, None, errors_file("Invalid data found"), downloader)

    assert failure == msg.PLAYBACK_FAIL_DECODE


def test_ytdlp_failing_mid_stream_is_reported_with_its_reason():
    downloader = finished_process("import sys; sys.stderr.write('ERROR: HTTP Error 403: Forbidden'); sys.exit(1)")

    failure = DiscordVoiceConnection._playback_failure(TRACK, None, errors_file(""), downloader)

    assert failure == msg.PLAYBACK_FAIL_FORBIDDEN


def test_skip_while_ytdlp_still_runs_is_not_a_failure():
    downloader = subprocess.Popen(python("import time; time.sleep(30)"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        assert DiscordVoiceConnection._playback_failure(TRACK, None, errors_file(""), downloader) is None
    finally:
        stop_stream_process(downloader)
