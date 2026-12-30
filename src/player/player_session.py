import asyncio
import logging
from collections.abc import Awaitable, Callable, Coroutine
from enum import StrEnum, auto
from functools import partial
from typing import Any, Protocol

from src.player.playback_health import PlaybackHealth
from src.player.track import Track
from src.player.track_queue import QueuedTrack, TrackQueue

logger = logging.getLogger(__name__)


class PlaybackState(StrEnum):
    DISCONNECTED = auto()
    IDLE = auto()
    STARTING = auto()  # a track was picked, but its audio has not begun yet (takes a few seconds)
    PLAYING = auto()
    PAUSED = auto()


class EndReason(StrEnum):
    NO_HUMANS = auto()
    IDLE = auto()
    PAUSED = auto()
    STOPPED = auto()
    DISCONNECTED = auto()
    SHUTDOWN = auto()


TIMEOUT_SECONDS = {
    EndReason.NO_HUMANS: 120,
    EndReason.IDLE: 600,
    EndReason.PAUSED: 1800,
}


class PlaybackError(Exception):
    """Raised by a VoiceConnection when a track can't be played; the message is shown to users."""


class VoiceConnection(Protocol):
    """What the session needs from a connected voice client."""

    def is_playing(self) -> bool: ...
    def is_paused(self) -> bool: ...
    def human_count(self) -> int: ...

    async def play(self, track: Track, on_end: Callable[[str | None], Coroutine[Any, Any, None]]) -> None:
        """Start streaming the track; raise PlaybackError if it can't start.

        Await on_end when it stops: on_end(None) for a normal end (finished, skipped, stopped),
        on_end(reason) if playback failed after it started.
        """
        ...

    def pause(self) -> None: ...
    def resume(self) -> None: ...
    def stop(self) -> None: ...
    async def disconnect(self) -> None: ...


class Timer(Protocol):
    """Runs one callback after a delay. start() replaces any running timeout."""

    def start(self, seconds: int, callback: Callable[[], Awaitable[None]]) -> None: ...
    def cancel(self) -> None: ...


class SessionNotifier(Protocol):
    """How the session tells users what happened, in the session text channel."""

    async def track_started(self, queued: QueuedTrack, text_channel_id: int | None) -> None:
        """A track that waited in the queue has begun; not called for one a command started right away."""
        ...
    async def track_failed(self, track: Track, reason: str | None, text_channel_id: int | None) -> None:
        """reason is a user-facing explanation, or None when it is unknown."""
        ...
    async def session_ended(self, reason: EndReason, text_channel_id: int | None) -> None: ...


class PlayerSession:
    """One voice connection with its track queue, text channel lock and timeouts."""

    def __init__(self, notifier: SessionNotifier, timer: Timer, health: PlaybackHealth):
        self.queue = TrackQueue()
        # Where session messages go; admission only accepts commands from it while connected
        self.text_channel_id: int | None = None
        self._connection: VoiceConnection | None = None
        self._notifier = notifier
        self._timer = timer
        self._health = health
        # Commands currently working on the session; no timeout runs while there are any
        self._requests = 0
        self._end_count = 0
        # True while _play_next runs, so a second run can't take tracks from the queue at the same time
        self._starting = False
        # The running connection.play() call while a track starts, so skip() can cancel it
        self._start_task: asyncio.Task[None] | None = None

    @property
    def state(self) -> PlaybackState:
        if self._connection is None:
            return PlaybackState.DISCONNECTED
        if self._connection.is_paused():
            return PlaybackState.PAUSED
        if self._connection.is_playing():
            return PlaybackState.PLAYING
        if self._starting:
            return PlaybackState.STARTING
        return PlaybackState.IDLE

    @property
    def listeners(self) -> int:
        """How many people are in the bot's voice channel, not counting bots; 0 while disconnected."""
        return self._connection.human_count() if self._connection is not None else 0

    def attach(self, connection: VoiceConnection, text_channel_id: int) -> None:
        """Use a connection the cog has just opened or moved."""
        self._connection = connection
        self.text_channel_id = text_channel_id

        if self.state == PlaybackState.IDLE:
            self._start_timeout(EndReason.IDLE)

    async def start(self, text_channel_id: int, requested_number: int | None = None) -> None:
        """Play the next queued track, unless something is already playing, paused or starting.

        requested_number is the track the calling command just added. The command tells users about
        it, so the notifier is not told when that track starts.
        """
        if self.state in (PlaybackState.PLAYING, PlaybackState.PAUSED, PlaybackState.STARTING):
            return

        self.text_channel_id = text_channel_id
        await self._play_next(requested_number)

    async def on_track_ended(self, failure: str | None = None) -> None:
        if failure is None:
            self._health.song_played()
        elif self.queue.current is not None:
            logger.warning("Failed while playing '%s': %s", self.queue.current.title, failure)
            await self._report_failure(self.queue.current, failure)

        await self._play_next()

    def pause(self) -> None:
        if self._connection is None:
            return
        self._connection.pause()
        self._start_timeout(EndReason.PAUSED)

    def resume(self) -> None:
        if self._connection is None:
            return
        self._connection.resume()
        self._timer.cancel()

    def skip(self) -> Track | None:
        """Stop the current track and return it, even if its audio has not begun yet.

        A playing track ends through on_track_ended, which starts the next one. A track still
        starting has its start cancelled, and _start_first_playable moves on to the next one.
        """
        if self._connection is None:
            return None
        track = self.queue.current
        # cancel() is False if the start has just finished, so the track is playing by now
        if self._start_task is None or not self._start_task.cancel():
            self._connection.stop()
        return track

    def clear(self) -> None:
        self.queue.clear()

        if self._connection is None:
            return

        if self._connection.is_playing() or self._connection.is_paused():
            self._connection.stop()  # on_track_ended then finds nothing and starts the IDLE timeout
        else:
            self._start_timeout(EndReason.IDLE)

    @property
    def end_count(self) -> int:
        """How many times the session has ended; compare two readings to see if it ended in between."""
        return self._end_count

    def begin_request(self) -> None:
        """A command started working on the session: hold all timeouts until it finishes."""
        self._requests += 1
        self._timer.cancel()
        logger.debug("Timeouts held: commands running=%s", self._requests)

    def finish_request(self) -> None:
        """A command finished: once none are left, start the timeout that fits the current state."""
        self._requests -= 1
        if self._requests == 0:
            self.on_members_changed()

    def on_members_changed(self) -> None:
        """Start, restart or cancel the timeout to match who is in the channel and what is playing."""
        if self._connection is None:
            return

        listeners = self.listeners
        if listeners == 0:
            self._start_timeout(EndReason.NO_HUMANS)
            return

        match self.state:
            case PlaybackState.PLAYING:
                self._timer.cancel()
                logger.debug("No timeout needed: a track is playing, listeners=%s", listeners)
            case PlaybackState.PAUSED:
                self._start_timeout(EndReason.PAUSED)
            case PlaybackState.IDLE:
                self._start_timeout(EndReason.IDLE)

    async def end(self, reason: EndReason, reply_channel_id: int | None = None) -> None:
        """The only way a session ends: cancel the timeout, reset the queue, disconnect, notify.

        The message goes to the session text channel, or to reply_channel_id if one is given.
        """
        connection = self._connection
        text_channel_id = self.text_channel_id if reply_channel_id is None else reply_channel_id

        # Mark the session as gone before disconnecting, so on_track_ended has nothing to play.
        self._end_count += 1
        self._timer.cancel()
        self.queue.reset()
        self._connection = None
        self.text_channel_id = None

        if connection is not None:
            await connection.disconnect()

        logger.info("Voice session ended: reason=%s", reason)
        await self._notifier.session_ended(reason, text_channel_id)

    async def _play_next(self, requested_number: int | None = None) -> None:
        """Start the next track that works, or start the IDLE timeout when none is left.

        Starting takes a few seconds and nothing plays meanwhile, so commands and track ends can
        arrive during it. Only one run may go at a time: a second one would take another track
        from the queue, and Discord would refuse to play both.
        """
        if self._starting:
            return

        self._starting = True
        try:
            started = await self._start_first_playable()
        finally:
            self._starting = False

        # The session ended while the track was starting
        if self._connection is None:
            return

        # Told only after _starting is off: posting a message takes a moment, and a track that is
        # skipped during it must be able to start the next one
        queued = self.queue.current_queued
        if not started or queued is None:
            self._start_timeout(EndReason.IDLE)
        elif queued.number != requested_number:
            await self._notifier.track_started(queued, self.text_channel_id)

    async def _start_first_playable(self) -> bool:
        """Go through the queue until a track starts; return whether one did."""
        while (track := self.queue.advance()) is not None:
            if self._connection is None:
                self.queue.clear()
                return False

            # A separate task, so that cancelling it stops this start but not the loop
            start_task = asyncio.create_task(self._connection.play(track, on_end=self.on_track_ended))
            self._start_task = start_task
            await asyncio.wait({start_task})
            self._start_task = None

            if start_task.cancelled():
                logger.info("Skipped '%s' while it was starting", track.title)
                continue

            try:
                start_task.result()  # raises whatever went wrong in play()
            except PlaybackError as error:
                logger.warning("Failed to start '%s': %s", track.title, error)
                await self._report_failure(track, str(error))
                continue
            except Exception:
                logger.exception("Failed to start '%s'", track.title)
                await self._report_failure(track, None)
                continue

            self._timer.cancel()
            logger.debug("Timeout cancelled: a track started")
            logger.info("Now playing '%s'", track.title)
            return True

        return False

    async def _report_failure(self, track: Track, reason: str | None) -> None:
        self._health.song_failed(track.webpage_url)
        await self._notifier.track_failed(track, reason, self.text_channel_id)

    def _start_timeout(self, reason: EndReason) -> None:
        if self._requests > 0:
            # finish_request() picks the right timeout when the last command finishes
            logger.debug("Timeout not started: reason=%s, a command is still running", reason)
            return

        seconds = TIMEOUT_SECONDS[reason]
        logger.debug("Timeout started: reason=%s, seconds=%s, queued=%s", reason, seconds, len(self.queue.upcoming))
        self._timer.start(seconds, partial(self.end, reason))

