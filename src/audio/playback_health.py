import logging
from collections.abc import Callable

logger = logging.getLogger(__name__)

FAILED_SONGS_LIMIT = 3


class PlaybackHealth:
    """Notices when the bot can't play songs at all, as opposed to one bad song.

    Calls on_broken once when several different songs in a row have failed, and not again until a
    song has played.
    """

    def __init__(self, on_broken: Callable[[], None]):
        self._on_broken = on_broken
        # Songs that failed since one last played. A set, so retrying the same song counts once.
        self._failed_songs: set[str] = set()
        self._reported = False

    def song_failed(self, song: str) -> None:
        """song is its URL, or the search text if the search itself failed."""
        if self._reported:
            return

        self._failed_songs.add(song)
        if len(self._failed_songs) < FAILED_SONGS_LIMIT:
            return

        self._reported = True
        logger.error("Playback seems broken: %s different songs failed in a row", FAILED_SONGS_LIMIT)
        self._on_broken()

    def song_played(self) -> None:
        self._failed_songs.clear()
        self._reported = False
