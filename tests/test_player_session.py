import asyncio

from src.player.playback_health import PlaybackHealth
from src.player.player_session import TIMEOUT_SECONDS, EndReason, PlaybackError, PlaybackState, PlayerSession
from src.player.track import Track
from src.player.track_queue import Requester

TEXT_CHANNEL = 100
OTHER_CHANNEL = 200
VIKTOR = Requester(user_id=1, name="viktor")


def make_track(title: str) -> Track:
    return Track(title=title, webpage_url=f"https://youtu.be/{title}", duration=60)


class FakeConnection:
    """Behaves like discord's VoiceClient: is_playing() is False while paused."""

    def __init__(self, humans: int = 1, failing: tuple[str, ...] = ()):
        self.humans = humans
        self.failing = set(failing)
        self.playing = False
        self.paused = False
        self.played: list[str] = []
        self.disconnected = False
        # When set, play() waits for this event, like the seconds yt-dlp needs before audio starts
        self.gate: asyncio.Event | None = None
        self._on_end = None

    def is_playing(self) -> bool:
        return self.playing

    def is_paused(self) -> bool:
        return self.paused

    def human_count(self) -> int:
        return self.humans

    async def play(self, track, on_end) -> None:
        if self.gate is not None:
            await self.gate.wait()
        if track.title in self.failing:
            raise PlaybackError("refused")
        self.played.append(track.title)
        self.playing, self.paused = True, False
        self._on_end = on_end

    def pause(self) -> None:
        self.playing, self.paused = False, True

    def resume(self) -> None:
        self.playing, self.paused = True, False

    def stop(self) -> None:
        self.playing, self.paused = False, False

    async def disconnect(self) -> None:
        self.disconnected = True
        self.playing, self.paused = False, False

    async def finish(self, failure: str | None = None) -> None:
        """Simulate the current track ending, like discord calling the after= callback."""
        self.playing, self.paused = False, False
        on_end, self._on_end = self._on_end, None
        if on_end is not None:
            await on_end(failure)


class FakeTimer:
    def __init__(self):
        self.seconds: int | None = None
        self._callback = None

    @property
    def running(self) -> bool:
        return self._callback is not None

    def start(self, seconds, callback) -> None:
        self.seconds, self._callback = seconds, callback

    def cancel(self) -> None:
        self.seconds, self._callback = None, None

    async def fire(self) -> None:
        callback = self._callback
        self.cancel()
        assert callback is not None
        await callback()


class RecordingNotifier:
    def __init__(self):
        self.failed: list[tuple[str, str | None, int | None]] = []
        self.ended: list[tuple[EndReason, int | None]] = []
        self.broken_reports = 0
        self.started: list[tuple[str, str, int | None]] = []
        # When set, track_started() waits for this event, like the moment Discord needs to post
        self.gate: asyncio.Event | None = None

    def playback_broken(self) -> None:
        self.broken_reports += 1

    async def track_started(self, queued, text_channel_id) -> None:
        self.started.append((queued.track.title, queued.added_by.name, text_channel_id))
        if self.gate is not None:
            await self.gate.wait()

    async def track_failed(self, track, reason, text_channel_id) -> None:
        self.failed.append((track.title, reason, text_channel_id))

    async def session_ended(self, reason, text_channel_id) -> None:
        self.ended.append((reason, text_channel_id))


def attached_session(*titles: str, humans: int = 1, failing: tuple[str, ...] = ()):
    notifier, timer = RecordingNotifier(), FakeTimer()
    session = PlayerSession(notifier, timer, PlaybackHealth(on_broken=notifier.playback_broken))
    connection = FakeConnection(humans=humans, failing=failing)
    session.attach(connection, TEXT_CHANNEL)
    for title in titles:
        session.queue.enqueue(make_track(title), VIKTOR)
    return session, connection, timer, notifier


# Connecting

def test_new_session_is_disconnected():
    session = PlayerSession(RecordingNotifier(), FakeTimer(), PlaybackHealth(on_broken=lambda: None))

    assert session.state == PlaybackState.DISCONNECTED


def test_attach_while_idle_starts_idle_timeout():
    session, _, timer, _ = attached_session()

    assert session.state == PlaybackState.IDLE
    assert timer.seconds == 600


# Playback

def test_start_plays_first_track_and_cancels_timeout():
    session, connection, timer, _ = attached_session("a", "b")

    asyncio.run(session.start(TEXT_CHANNEL))

    assert connection.played == ["a"]
    assert session.state == PlaybackState.PLAYING
    assert session.queue.current == make_track("a")
    assert not timer.running


def test_state_is_starting_until_the_audio_begins():
    async def scenario():
        session, connection, _, _ = attached_session("a")
        connection.gate = asyncio.Event()

        start = asyncio.create_task(session.start(TEXT_CHANNEL))
        await asyncio.sleep(0)
        assert session.state == PlaybackState.STARTING

        connection.gate.set()
        await start
        assert session.state == PlaybackState.PLAYING

    asyncio.run(scenario())


def test_state_returns_to_idle_when_no_track_could_start():
    session, connection, timer, _ = attached_session("a", failing=("a",))

    asyncio.run(session.start(TEXT_CHANNEL))
    assert session.state == PlaybackState.IDLE
    assert timer.seconds == 600

    connection.failing.clear()
    session.queue.enqueue(make_track("b"), VIKTOR)
    asyncio.run(session.start(TEXT_CHANNEL))
    assert connection.played == ["b"]


def test_second_start_while_a_track_is_starting_does_nothing():
    async def scenario():
        session, connection, _, notifier = attached_session("a", "b")
        connection.gate = asyncio.Event()

        first_start = asyncio.create_task(session.start(TEXT_CHANNEL))
        await asyncio.sleep(0)  # a is now waiting for its stream
        second_start = asyncio.create_task(session.start(TEXT_CHANNEL))
        await asyncio.sleep(0)

        connection.gate.set()
        await asyncio.gather(first_start, second_start)

        assert connection.played == ["a"]
        assert session.queue.current == make_track("a")
        assert session.queue.upcoming == (make_track("b"),)
        assert notifier.failed == []

    asyncio.run(scenario())


def test_track_ending_while_another_is_starting_does_not_start_a_third():
    async def scenario():
        session, connection, _, _ = attached_session("a", "b", "c")
        connection.gate = asyncio.Event()

        first_start = asyncio.create_task(session.start(TEXT_CHANNEL))
        await asyncio.sleep(0)
        track_ended = asyncio.create_task(session.on_track_ended())
        await asyncio.sleep(0)

        connection.gate.set()
        await asyncio.gather(first_start, track_ended)

        assert connection.played == ["a"]
        assert session.queue.current == make_track("a")
        assert session.queue.upcoming == (make_track("b"), make_track("c"))

    asyncio.run(scenario())


def test_start_while_playing_does_nothing():
    session, connection, _, _ = attached_session("a", "b")
    asyncio.run(session.start(TEXT_CHANNEL))

    asyncio.run(session.start(OTHER_CHANNEL))

    assert connection.played == ["a"]
    assert session.text_channel_id == TEXT_CHANNEL


def test_track_ending_plays_the_next_track():
    session, connection, _, _ = attached_session("a", "b")
    asyncio.run(session.start(TEXT_CHANNEL))

    asyncio.run(connection.finish())

    assert connection.played == ["a", "b"]
    assert session.queue.current == make_track("b")


def test_last_track_ending_starts_idle_timeout_and_keeps_connection():
    session, connection, timer, _ = attached_session("a")
    asyncio.run(session.start(TEXT_CHANNEL))

    asyncio.run(connection.finish())

    assert session.state == PlaybackState.IDLE
    assert session.queue.is_empty
    assert timer.seconds == 600
    assert not connection.disconnected


def test_failed_track_is_reported_and_next_track_plays():
    session, connection, _, notifier = attached_session("a", "broken", "c", failing=("broken",))
    asyncio.run(session.start(TEXT_CHANNEL))

    asyncio.run(connection.finish())

    assert notifier.failed == [("broken", "refused", TEXT_CHANNEL)]
    assert connection.played == ["a", "c"]


def test_unexpected_error_is_reported_without_a_reason():
    session, connection, _, notifier = attached_session("a")

    async def crash(track, on_end):
        raise ValueError("bug")

    connection.play = crash
    asyncio.run(session.start(TEXT_CHANNEL))

    assert notifier.failed == [("a", None, TEXT_CHANNEL)]


def test_failure_after_start_is_reported_and_next_track_plays():
    session, connection, _, notifier = attached_session("a", "b")
    asyncio.run(session.start(TEXT_CHANNEL))

    asyncio.run(connection.finish(failure="decode error"))

    assert notifier.failed == [("a", "decode error", TEXT_CHANNEL)]
    assert connection.played == ["a", "b"]


def test_normal_end_is_not_reported_as_failure():
    session, connection, _, notifier = attached_session("a", "b")
    asyncio.run(session.start(TEXT_CHANNEL))

    asyncio.run(connection.finish())

    assert notifier.failed == []


def test_three_tracks_failing_to_start_are_reported_as_broken():
    session, _, _, notifier = attached_session("a", "b", "c", failing=("a", "b", "c"))

    asyncio.run(session.start(TEXT_CHANNEL))

    assert notifier.broken_reports == 1


def test_three_tracks_failing_after_they_started_are_reported_as_broken():
    async def scenario():
        session, connection, _, notifier = attached_session("a", "b", "c")
        await session.start(TEXT_CHANNEL)
        for _ in range(3):
            await connection.finish("403")

        assert notifier.broken_reports == 1

    asyncio.run(scenario())


def test_a_track_that_played_between_failures_means_playback_works():
    async def scenario():
        session, connection, _, notifier = attached_session("a", "b", "c", "d", failing=("a", "b", "d"))
        await session.start(TEXT_CHANNEL)
        await connection.finish()  # c played to its end, then d fails

        assert notifier.broken_reports == 0

    asyncio.run(scenario())


def test_all_tracks_failing_starts_idle_timeout():
    session, _, timer, notifier = attached_session("x", "y", failing=("x", "y"))

    asyncio.run(session.start(TEXT_CHANNEL))

    assert [title for title, _, _ in notifier.failed] == ["x", "y"]
    assert session.state == PlaybackState.IDLE
    assert timer.seconds == 600


# Telling users what is playing

def test_every_started_track_is_told_with_who_added_it():
    session, connection, _, notifier = attached_session("a", "b")

    asyncio.run(session.start(TEXT_CHANNEL))
    asyncio.run(connection.finish())

    assert notifier.started == [("a", "viktor", TEXT_CHANNEL), ("b", "viktor", TEXT_CHANNEL)]


def test_requested_track_is_not_told_but_the_one_after_it_is():
    session, connection, _, notifier = attached_session("a", "b")

    asyncio.run(session.start(TEXT_CHANNEL, requested_number=1))
    assert connection.played == ["a"]
    assert notifier.started == []

    asyncio.run(connection.finish())
    assert [title for title, _, _ in notifier.started] == ["b"]


def test_track_that_starts_because_the_requested_one_failed_is_told():
    session, _, _, notifier = attached_session("broken", "b", failing=("broken",))

    asyncio.run(session.start(TEXT_CHANNEL, requested_number=1))

    assert [title for title, _, _ in notifier.started] == ["b"]


def test_track_that_could_not_start_is_not_told_as_started():
    session, _, _, notifier = attached_session("broken", "b", failing=("broken",))

    asyncio.run(session.start(TEXT_CHANNEL))

    assert [title for title, _, _ in notifier.started] == ["b"]


def test_session_ending_while_a_track_starts_does_not_tell_it_as_started():
    async def scenario():
        session, connection, _, notifier = attached_session("a")
        connection.gate = asyncio.Event()

        start = asyncio.create_task(session.start(TEXT_CHANNEL))
        await asyncio.sleep(0)
        await session.end(EndReason.STOPPED)
        connection.gate.set()
        await start

        assert notifier.started == []

    asyncio.run(scenario())


def test_track_ending_while_its_start_is_being_told_plays_the_next_track():
    async def scenario():
        session, connection, _, notifier = attached_session("a", "b")
        notifier.gate = asyncio.Event()

        start = asyncio.create_task(session.start(TEXT_CHANNEL))
        while not notifier.started:
            await asyncio.sleep(0)
        track_ended = asyncio.create_task(connection.finish())
        while len(notifier.started) < 2:
            await asyncio.sleep(0)
        notifier.gate.set()
        await asyncio.gather(start, track_ended)

        assert connection.played == ["a", "b"]

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))


# Commands

def test_pause_starts_paused_timeout_and_resume_cancels_it():
    session, _, timer, _ = attached_session("a")
    asyncio.run(session.start(TEXT_CHANNEL))

    session.pause()
    assert session.state == PlaybackState.PAUSED
    assert timer.seconds == 1800

    session.resume()
    assert session.state == PlaybackState.PLAYING
    assert not timer.running


def test_skip_returns_current_track_and_next_one_plays():
    session, connection, _, _ = attached_session("a", "b")
    asyncio.run(session.start(TEXT_CHANNEL))

    skipped = session.skip()
    asyncio.run(connection.finish())

    assert skipped == make_track("a")
    assert connection.played == ["a", "b"]


def test_skip_while_starting_cancels_the_start_and_plays_the_next_track():
    async def scenario():
        session, connection, _, notifier = attached_session("a", "b")
        connection.gate = asyncio.Event()

        start = asyncio.create_task(session.start(TEXT_CHANNEL))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert session.state == PlaybackState.STARTING

        skipped = session.skip()
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        connection.gate.set()
        await start

        assert skipped is not None and skipped.title == "a"
        assert connection.played == ["b"]
        assert notifier.failed == []  # skipping is not a failure

    asyncio.run(scenario())


def test_skip_of_the_last_track_while_starting_starts_idle_timeout():
    async def scenario():
        session, connection, timer, _ = attached_session("a")
        connection.gate = asyncio.Event()

        start = asyncio.create_task(session.start(TEXT_CHANNEL))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        session.skip()
        await start

        assert connection.played == []
        assert session.state == PlaybackState.IDLE
        assert session.queue.is_empty
        assert timer.seconds == TIMEOUT_SECONDS[EndReason.IDLE]

    asyncio.run(scenario())


def test_skip_right_after_the_start_finished_stops_the_track():
    async def scenario():
        session, connection, _, _ = attached_session("a")

        start = asyncio.create_task(session.start(TEXT_CHANNEL))
        await asyncio.sleep(0)
        await asyncio.sleep(0)  # play() is done, but the session has not noticed yet
        assert connection.playing

        session.skip()
        await start

        assert session.state == PlaybackState.IDLE

    asyncio.run(scenario())


def test_clear_while_playing_stops_and_then_idles():
    session, connection, timer, _ = attached_session("a", "b")
    asyncio.run(session.start(TEXT_CHANNEL))

    session.clear()
    asyncio.run(connection.finish())

    assert session.queue.is_empty
    assert connection.played == ["a"]
    assert timer.seconds == 600


def test_clear_while_idle_starts_idle_timeout():
    session, _, timer, _ = attached_session("a")
    timer.cancel()

    session.clear()

    assert session.queue.is_empty
    assert timer.seconds == 600


# Timeouts

def test_no_humans_starts_no_humans_timeout():
    session, connection, timer, _ = attached_session("a")
    asyncio.run(session.start(TEXT_CHANNEL))

    connection.humans = 0
    session.on_members_changed()

    assert timer.seconds == 120


def test_humans_returning_restores_the_right_timeout():
    session, connection, timer, _ = attached_session("a", humans=0)
    asyncio.run(session.start(TEXT_CHANNEL))

    connection.humans = 1
    session.on_members_changed()
    assert not timer.running

    session.pause()
    timer.cancel()
    session.on_members_changed()
    assert timer.seconds == 1800


def test_timeout_ends_session_and_notifies_session_channel():
    session, connection, timer, notifier = attached_session("a")
    asyncio.run(session.start(TEXT_CHANNEL))
    asyncio.run(connection.finish())

    asyncio.run(timer.fire())

    assert notifier.ended == [(EndReason.IDLE, TEXT_CHANNEL)]
    assert connection.disconnected
    assert session.state == PlaybackState.DISCONNECTED


# Ending

def test_end_clears_everything():
    session, connection, timer, notifier = attached_session("a", "b")
    asyncio.run(session.start(TEXT_CHANNEL))

    asyncio.run(session.end(EndReason.STOPPED))

    assert notifier.ended == [(EndReason.STOPPED, TEXT_CHANNEL)]
    assert connection.disconnected
    assert session.queue.is_empty
    assert session.text_channel_id is None
    assert not timer.running


def test_end_message_goes_to_the_reply_channel_when_one_is_given():
    session, _, _, notifier = attached_session("a", humans=0)

    asyncio.run(session.end(EndReason.STOPPED, reply_channel_id=OTHER_CHANNEL))

    assert notifier.ended == [(EndReason.STOPPED, OTHER_CHANNEL)]


def test_listeners_counts_the_people_in_the_channel_until_the_session_ends():
    session, _, _, _ = attached_session(humans=2)
    assert session.listeners == 2

    asyncio.run(session.end(EndReason.STOPPED))
    assert session.listeners == 0


def test_end_restarts_track_numbers_for_the_next_session():
    session, _, _, _ = attached_session("a", "b")

    asyncio.run(session.end(EndReason.STOPPED))
    session.queue.enqueue(make_track("c"), VIKTOR)

    assert [queued.number for queued in session.queue.numbered_upcoming] == [1]


def test_track_ending_after_session_ended_plays_nothing():
    session, connection, timer, _ = attached_session("a", "b")
    asyncio.run(session.start(TEXT_CHANNEL))
    asyncio.run(session.end(EndReason.STOPPED))

    asyncio.run(connection.finish())

    assert connection.played == ["a"]
    assert not timer.running



# Commands working on the session

def test_request_holds_the_timeout_until_it_finishes():
    session, _, timer, _ = attached_session()
    assert timer.seconds == 600

    session.begin_request()
    assert not timer.running
    session.clear()  # would normally restart the IDLE timeout
    assert not timer.running

    session.finish_request()
    assert timer.seconds == 600


def test_request_that_starts_playback_leaves_no_timeout():
    session, _, timer, _ = attached_session("a")

    session.begin_request()
    asyncio.run(session.start(TEXT_CHANNEL))
    session.finish_request()

    assert session.state == PlaybackState.PLAYING
    assert not timer.running


def test_request_while_paused_restarts_paused_timeout():
    session, _, timer, _ = attached_session("a")
    asyncio.run(session.start(TEXT_CHANNEL))
    session.pause()

    session.begin_request()
    session.finish_request()

    assert timer.seconds == 1800


def test_overlapping_requests_restart_timeout_only_after_the_last():
    session, _, timer, _ = attached_session()

    session.begin_request()
    session.begin_request()
    session.finish_request()
    assert not timer.running

    session.finish_request()
    assert timer.seconds == 600


def test_request_ending_the_session_leaves_no_timeout():
    session, _, timer, _ = attached_session("a")

    session.begin_request()
    asyncio.run(session.end(EndReason.STOPPED))
    session.finish_request()

    assert not timer.running


def test_end_count_changes_when_the_session_ends():
    session, _, _, _ = attached_session("a")
    before = session.end_count

    asyncio.run(session.end(EndReason.STOPPED))

    assert session.end_count != before
