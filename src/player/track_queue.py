from dataclasses import dataclass

from src.player.track import Track


@dataclass(frozen=True)
class Requester:
    """The person who added a track. Compare people by id, since names can change or be the same."""

    user_id: int
    name: str  # as shown in the server when the track was added


@dataclass(frozen=True)
class QueuedTrack:
    """A track in the queue: the number it keeps until it has played, and who added it."""

    number: int
    track: Track
    added_by: Requester


@dataclass(frozen=True)
class Placement:
    """Where a newly queued track ended up: its lasting number and its place in line."""

    number: int
    position: int


class TrackQueue:
    """The current track plus the upcoming tracks.

    Positions are 1-based indexes into the upcoming tracks, so they shift as tracks play; the
    current track has no position. Numbers identify a track instead: each enqueued track gets
    the next one, it never changes, and reset() is the only thing that reuses numbers.
    """

    def __init__(self):
        self._current: QueuedTrack | None = None
        self._upcoming: list[QueuedTrack] = []
        self._last_number = 0
        # Who voted to remove a track, as user ids per track number
        self._remove_votes: dict[int, set[int]] = {}

    @property
    def current(self) -> Track | None:
        return self._current.track if self._current is not None else None

    @property
    def current_queued(self) -> QueuedTrack | None:
        """The current track together with its number and who added it."""
        return self._current

    @property
    def current_number(self) -> int | None:
        return self._current.number if self._current is not None else None

    @property
    def upcoming(self) -> tuple[Track, ...]:
        return tuple(queued.track for queued in self._upcoming)

    @property
    def numbered_upcoming(self) -> tuple[QueuedTrack, ...]:
        return tuple(self._upcoming)

    @property
    def is_empty(self) -> bool:
        return self._current is None and not self._upcoming

    @property
    def total_duration(self) -> int:
        """Full length of the current track plus all upcoming tracks, not the time remaining."""
        current = self._current.track.duration if self._current is not None else 0
        return current + sum(queued.track.duration for queued in self._upcoming)

    def enqueue(self, track: Track, added_by: Requester) -> Placement:
        """Add a track to the end of upcoming and return its number and position."""
        self._last_number += 1
        self._upcoming.append(QueuedTrack(self._last_number, track, added_by))
        return Placement(self._last_number, len(self._upcoming))

    def advance(self) -> Track | None:
        """Make the next upcoming track current and return it, or None when upcoming is empty."""
        self._current = self._upcoming.pop(0) if self._upcoming else None
        return self.current

    def position_of(self, number: int) -> int | None:
        """The current position of the upcoming track with this number, or None if there is none."""
        for position, queued in enumerate(self._upcoming, start=1):
            if queued.number == number:
                return position
        return None

    def find_number(self, number: int) -> QueuedTrack | None:
        """The upcoming track with this number, or None if there is none."""
        for queued in self._upcoming:
            if queued.number == number:
                return queued
        return None

    def last_number_by(self, user_id: int) -> int | None:
        """The number of the last upcoming track this person added, or None if there is none."""
        for queued in reversed(self._upcoming):
            if queued.added_by.user_id == user_id:
                return queued.number
        return None

    def vote_to_remove(self, number: int, user_id: int) -> int:
        """Count this person's vote to remove a track, and return how many people have voted for it."""
        voters = self._remove_votes.setdefault(number, set())
        voters.add(user_id)
        return len(voters)

    def remove_number(self, number: int) -> Track | None:
        """Remove and return the upcoming track with this number, or None if there is none."""
        for index, queued in enumerate(self._upcoming):
            if queued.number == number:
                return self._upcoming.pop(index).track
        return None

    def remove_all_by(self, user_id: int) -> int:
        """Remove every upcoming track this person added, and return how many there were."""
        kept = [queued for queued in self._upcoming if queued.added_by.user_id != user_id]
        removed = len(self._upcoming) - len(kept)
        self._upcoming = kept
        return removed

    def clear(self) -> None:
        """Empty the queue but keep counting, so a number seen earlier can't mean a new track."""
        self._current = None
        self._upcoming.clear()
        self._remove_votes.clear()

    def reset(self) -> None:
        """Empty the queue and restart numbers at 1, for a new session."""
        self.clear()
        self._last_number = 0

    def time_until(self, position: int) -> int:
        """Estimated seconds until the track at position starts, counting the full current track."""
        current = self._current.track.duration if self._current is not None else 0
        return current + sum(queued.track.duration for queued in self._upcoming[:position - 1])
