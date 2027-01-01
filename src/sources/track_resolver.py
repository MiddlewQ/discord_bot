"""Find the YouTube track for a search text or URL, using yt-dlp."""

import asyncio
import json
import logging
import time
from collections.abc import Callable
from enum import StrEnum, auto
from typing import Any, cast

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError, ExtractorError

from src.player.track import Track
from src.sources.audio_stream import YTDLP_AUDIO_FORMAT

logger = logging.getLogger(__name__)

# YouTube sometimes puts a channel first, so the bot needs a few results to find a video among them
SEARCH_RESULTS = 5
# A search normally takes 2 to 6 seconds
SEARCH_TIMEOUT_SECONDS = 30

# Parts of yt-dlp's error texts, in lower case, that mean YouTube doesn't let the bot play this one video
BLOCKED_VIDEO_TEXTS = (
    "this video is not available",
    "video unavailable",
    "video is unavailable",
    "private video",
    "video is private",
    "video has been removed",
    "available in your country",
    "members-only",
    "channel's members",
    "drm protected",
)


class LookupFailure(StrEnum):
    NOT_FOUND = auto()
    UNAVAILABLE = auto()
    AGE_RESTRICTED = auto()
    NO_JS_RUNTIME = auto()
    YTDLP_ERROR = auto()
    TOO_LONG = auto()


def is_link(query: str) -> bool:
    """Whether the user gave an address instead of words to search for."""
    return query.startswith("http")


def is_list(entry: dict) -> bool:
    """Whether yt-dlp found a channel or playlist here instead of a video."""
    return entry.get("_type") == "playlist" or entry.get("ie_key") == "YoutubeTab"


def youtube_extract() -> Callable[[str], Any]:
    """yt-dlp's metadata lookup, without downloading; the default for TrackResolver."""
    options: Any = {
        "format": YTDLP_AUDIO_FORMAT,
        "noplaylist": True,
        "quiet": True,
        # Only list what a search, channel or playlist contains. yt-dlp would otherwise look up every
        # video in it, which takes many minutes for a channel.
        "extract_flat": "in_playlist",
        "playlistend": SEARCH_RESULTS,
    }

    # A new YoutubeDL for each lookup, because searches can run at the same time and one object
    # can't handle that: it sees a second identical search as a repeat and returns None for it
    return lambda query: YoutubeDL(options).extract_info(query, download=False)


class TrackResolver:
    """Turns what a user typed into a playable Track, or the reason it can't be queued."""

    def __init__(
        self, max_seconds: int, extract: Callable[[str], Any] | None = None, timeout: float = SEARCH_TIMEOUT_SECONDS,
    ):
        # extract does the actual lookup: yt-dlp in the bot, a fake returning prepared answers in tests
        self.max_seconds = max_seconds
        self._extract = extract or youtube_extract()
        self._timeout = timeout

    async def resolve(self, query: str) -> Track | LookupFailure:
        search_query = query if is_link(query) else f"ytsearch{SEARCH_RESULTS}:{query}"
        loop = asyncio.get_running_loop()

        logger.debug("yt-dlp lookup: '%s'", search_query)
        started = time.monotonic()
        try:
            # A thread can't be stopped, so after the timeout yt-dlp goes on and its answer is ignored
            info = await asyncio.wait_for(loop.run_in_executor(None, self._look_up, search_query), self._timeout)
        except TimeoutError:
            logger.warning("Search failed for '%s': no answer within %s seconds", query, self._timeout)
            return LookupFailure.YTDLP_ERROR
        except (DownloadError, ExtractorError) as error:
            return self._classify_error(query, error)
        except Exception:
            logger.exception("Search failed for '%s': unexpected error", query)
            return LookupFailure.YTDLP_ERROR

        search_seconds = time.monotonic() - started
        track = self._parse(query, info)

        if not isinstance(track, Track):
            return track

        logger.debug(
            "yt-dlp picked: '%s' (%s seconds) %s for query '%s', search took %.1f s",
            track.title, track.duration, track.webpage_url, query, search_seconds,
        )

        if track.duration > self.max_seconds:
            logger.info("Rejected '%s': '%s' is %s minutes long", query, track.title, track.duration // 60)
            return LookupFailure.TOO_LONG

        return track

    def _look_up(self, search_query: str) -> Any:
        """What yt-dlp knows about the video, or about the first video if it finds a list; None if there is none."""
        found = self._extract(search_query)

        # A search, channel or playlist gives a list of entries; a link to a video gives the video itself
        if not isinstance(found, dict) or not isinstance(found.get("entries"), list):
            return found

        for entry in found["entries"]:
            if not isinstance(entry, dict) or is_list(entry):
                continue
            # Most lists only hold the address of each video, so the chosen one still has to be looked up
            if entry.get("_type") in ("url", "url_transparent"):
                return self._look_up(entry["url"])
            return entry

        return None

    def _classify_error(self, query: str, error: Exception) -> LookupFailure:
        error_text = str(error).lower()

        # Checked first: this text also says "video unavailable", but YouTube is blocking the bot, not one video
        if "rate-limited" in error_text:
            logger.warning("Search failed for '%s': YouTube is rate-limiting the bot: %s", query, error)
            return LookupFailure.YTDLP_ERROR

        if any(text in error_text for text in BLOCKED_VIDEO_TEXTS):
            logger.info("Rejected '%s': video unavailable (%s)", query, error)
            return LookupFailure.UNAVAILABLE

        if "unsupported url" in error_text:
            logger.info("Rejected '%s': yt-dlp does not support this link", query)
            return LookupFailure.NOT_FOUND

        if (
            "sign in to confirm your age" in error_text
            or "age-restricted" in error_text
            or "this video may be inappropriate" in error_text
        ):
            logger.info("Rejected '%s': video is age-restricted (%s)", query, error)
            return LookupFailure.AGE_RESTRICTED

        if (
            "no supported javascript runtime" in error_text
            or ("javascript runtime" in error_text and "deno" in error_text)
        ):
            logger.error(
                "Search failed for '%s': yt-dlp found no supported JavaScript runtime (Deno): %s",
                query, error,
            )
            return LookupFailure.NO_JS_RUNTIME

        logger.warning("Search failed for '%s': %s", query, error)
        return LookupFailure.YTDLP_ERROR

    def _parse(self, query: str, entry: Any) -> Track | LookupFailure:
        if entry is None:
            logger.info("Rejected '%s': no video found", query)
            return LookupFailure.NOT_FOUND

        if not isinstance(entry, dict):
            logger.warning("Search failed for '%s': invalid result type %s", query, type(entry).__name__)
            return LookupFailure.NOT_FOUND

        webpage_url = entry.get("webpage_url") or entry.get("original_url")
        if not isinstance(webpage_url, str) or not webpage_url:
            logger.warning("Search failed for '%s': the result has no URL", query)
            return LookupFailure.NOT_FOUND

        return Track(
            title=entry.get("title") or "Unknown title",
            webpage_url=webpage_url,
            duration=int(entry.get("duration") or 0),
            thumbnail=self._thumbnail(entry),
            # sanitize_info turns what JSON can't hold into text
            stream_details=json.dumps(YoutubeDL.sanitize_info(cast(Any, entry))),
        )

    @staticmethod
    def _thumbnail(entry: dict) -> str | None:
        thumbnail = entry.get("thumbnail")
        if thumbnail:
            return thumbnail

        thumbnails = entry.get("thumbnails") or []
        if not isinstance(thumbnails, list) or not thumbnails:
            return None

        first, last = thumbnails[0], thumbnails[-1]
        first_url = first.get("url") if isinstance(first, dict) else None
        last_url = last.get("url") if isinstance(last, dict) else None
        return first_url or last_url
