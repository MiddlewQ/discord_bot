import asyncio
import json
import threading

import pytest
from yt_dlp.utils import DownloadError

from src.player.track import Track
from src.sources.track_resolver import LookupFailure, TrackResolver

THIRTY_MINUTES = 1800


def entry(title="Song", url="https://www.youtube.com/watch?v=abc", duration=200, **extra):
    return {"title": title, "webpage_url": url, "duration": duration, **extra}


def resolve(query: str, answer=None, error: Exception | None = None):
    """Resolve with a fake yt-dlp that returns `answer` or raises `error`; also returns what it was asked."""
    asked = []

    def fake_extract(search_query):
        asked.append(search_query)
        if error is not None:
            raise error
        return answer

    result = asyncio.run(TrackResolver(max_seconds=THIRTY_MINUTES, extract=fake_extract).resolve(query))
    return result, asked


def test_search_text_becomes_a_youtube_search_and_takes_the_first_result():
    result, asked = resolve("silver scrapes", {"entries": [entry("First"), entry("Second")]})

    assert asked == ["ytsearch5:silver scrapes"]
    assert result == Track(title="First", webpage_url="https://www.youtube.com/watch?v=abc", duration=200)


def listed(url: str, ie_key: str = "Youtube") -> dict:
    """A search result as yt-dlp lists it: only the address, which still has to be looked up."""
    return {"_type": "url", "ie_key": ie_key, "url": url}


def resolve_from(query: str, answers: dict):
    """Resolve with a fake yt-dlp that has a prepared answer for each address."""
    asked = []

    def fake_extract(search_query):
        asked.append(search_query)
        return answers[search_query]

    result = asyncio.run(TrackResolver(max_seconds=THIRTY_MINUTES, extract=fake_extract).resolve(query))
    return result, asked


def test_search_skips_a_channel_and_looks_up_only_the_first_video():
    result, asked = resolve_from("ava max", {
        "ytsearch5:ava max": {"_type": "playlist", "entries": [
            listed("https://youtube.com/channel/ava", ie_key="YoutubeTab"),
            listed("https://youtu.be/first"),
            listed("https://youtu.be/second"),
        ]},
        "https://youtu.be/first": entry("First video"),
    })

    assert asked == ["ytsearch5:ava max", "https://youtu.be/first"]
    assert isinstance(result, Track) and result.title == "First video"


def test_search_that_only_finds_channels_is_not_found():
    result, asked = resolve("ava max", {"entries": [listed("https://youtube.com/channel/ava", ie_key="YoutubeTab")]})

    assert result == LookupFailure.NOT_FOUND
    assert len(asked) == 1


def test_link_to_a_channel_is_not_found():
    # yt-dlp lists a channel's pages (videos, live, shorts), each of them a list again
    videos = {"_type": "playlist", "title": "Videos", "webpage_url": "https://youtube.com/channel/ava/videos"}
    result, _ = resolve("https://youtube.com/channel/ava", {"_type": "playlist", "entries": [videos]})

    assert result == LookupFailure.NOT_FOUND


def test_url_is_looked_up_directly():
    result, asked = resolve("https://youtu.be/abc", entry("From URL"))

    assert asked == ["https://youtu.be/abc"]
    assert isinstance(result, Track) and result.title == "From URL"


def test_track_keeps_everything_the_search_found_for_the_stream():
    found = entry(formats=[{"url": "https://audio.example/1"}])
    result, _ = resolve("x", {"entries": [found]})

    assert isinstance(result, Track) and result.stream_details is not None
    details = json.loads(result.stream_details)
    assert details["formats"] == found["formats"]
    assert details["epoch"] > 0  # added by yt-dlp; the stream needs it to know how old the details are


def test_missing_title_and_duration_get_defaults():
    result, _ = resolve("x", {"entries": [{"webpage_url": "https://youtu.be/abc"}]})

    assert result == Track(title="Unknown title", webpage_url="https://youtu.be/abc", duration=0)


def test_original_url_is_used_when_webpage_url_is_missing():
    result, _ = resolve("x", {"entries": [{"original_url": "https://youtu.be/orig", "title": "T"}]})

    assert isinstance(result, Track) and result.webpage_url == "https://youtu.be/orig"


@pytest.mark.parametrize("thumbnails, expected", [
    ({"thumbnail": "direct.jpg"}, "direct.jpg"),
    ({"thumbnails": [{"url": "first.jpg"}, {"url": "last.jpg"}]}, "first.jpg"),
    ({"thumbnails": ["broken", {"url": "last.jpg"}]}, "last.jpg"),
    ({"thumbnails": []}, None),
    ({}, None),
])
def test_thumbnail_fallbacks(thumbnails, expected):
    result, _ = resolve("x", {"entries": [entry(**thumbnails)]})

    assert isinstance(result, Track) and result.thumbnail == expected


@pytest.mark.parametrize("answer", [
    None,
    "not a dict",
    {"entries": []},
    {"entries": ["not a dict"]},
    {"entries": [{"title": "No URL"}]},
])
def test_unusable_answers_mean_not_found(answer):
    result, _ = resolve("x", answer)

    assert result == LookupFailure.NOT_FOUND


def test_tracks_up_to_the_limit_are_accepted():
    result, _ = resolve("lofi", {"entries": [entry(duration=THIRTY_MINUTES)]})

    assert isinstance(result, Track)


def test_tracks_over_the_limit_are_too_long():
    result, _ = resolve("lofi", {"entries": [entry(duration=THIRTY_MINUTES + 1)]})

    assert result == LookupFailure.TOO_LONG


@pytest.mark.parametrize("error_text, expected", [
    ("ERROR: [youtube] abc: This video is not available", LookupFailure.UNAVAILABLE),
    ("ERROR: [youtube] abc: This video is unavailable", LookupFailure.UNAVAILABLE),
    ("ERROR: [youtube] abc: Private video. If the owner has granted you access, sign in", LookupFailure.UNAVAILABLE),
    ("ERROR: This video has been removed for violating YouTube's policy", LookupFailure.UNAVAILABLE),
    ("ERROR: The uploader has not made this video available in your country", LookupFailure.UNAVAILABLE),
    ("ERROR: Join this channel to get access to members-only content", LookupFailure.UNAVAILABLE),
    ("ERROR: Unsupported URL: https://example.com/", LookupFailure.NOT_FOUND),
    # These are about the bot, not one video
    ("ERROR: Video unavailable. The current session has been rate-limited by YouTube", LookupFailure.YTDLP_ERROR),
    ("ERROR: Sign in to confirm you're not a bot", LookupFailure.YTDLP_ERROR),
    ("ERROR: Sign in to confirm your age", LookupFailure.AGE_RESTRICTED),
    ("ERROR: This video may be inappropriate for some users", LookupFailure.AGE_RESTRICTED),
    ("ERROR: No supported JavaScript runtime could be found", LookupFailure.NO_JS_RUNTIME),
    ("ERROR: something new from YouTube", LookupFailure.YTDLP_ERROR),
])
def test_ytdlp_errors_map_to_reasons(error_text, expected):
    result, _ = resolve("x", error=DownloadError(error_text))

    assert result == expected


def test_unexpected_errors_are_ytdlp_errors():
    result, _ = resolve("x", error=ValueError("bug"))

    assert result == LookupFailure.YTDLP_ERROR


def test_a_search_that_takes_too_long_is_given_up():
    answer_now = threading.Event()

    def slow_extract(search_query):
        answer_now.wait(timeout=5)
        return entry("Too late")

    async def search():
        result = await TrackResolver(THIRTY_MINUTES, extract=slow_extract, timeout=0.01).resolve("x")
        answer_now.set()  # asyncio.run() waits for the thread, so let it finish
        return result

    assert asyncio.run(search()) == LookupFailure.YTDLP_ERROR
