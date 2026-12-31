from src.player.track import Track
from src.player.track_queue import Placement, QueuedTrack, Requester, TrackQueue

VIKTOR = Requester(user_id=1, name="viktor")
ANNA = Requester(user_id=2, name="anna")


def make_track(title: str, duration: int = 60) -> Track:
    return Track(title=title, webpage_url=f"https://youtu.be/{title}", duration=duration)


def test_new_queue_is_empty():
    queue = TrackQueue()

    assert queue.is_empty
    assert queue.current is None
    assert queue.upcoming == ()
    assert queue.total_duration == 0


def test_enqueue_returns_number_and_position():
    queue = TrackQueue()

    assert queue.enqueue(make_track("a"), VIKTOR) == Placement(number=1, position=1)
    assert queue.enqueue(make_track("b"), VIKTOR) == Placement(number=2, position=2)
    assert [track.title for track in queue.upcoming] == ["a", "b"]


def test_number_and_position_differ_once_tracks_have_played():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.enqueue(make_track("b"), VIKTOR)
    queue.advance()
    queue.advance()

    assert queue.enqueue(make_track("c"), VIKTOR) == Placement(number=3, position=1)


def test_advance_moves_next_upcoming_to_current():
    queue = TrackQueue()
    a, b = make_track("a"), make_track("b")
    queue.enqueue(a, VIKTOR)
    queue.enqueue(b, VIKTOR)

    assert queue.advance() == a
    assert queue.current == a
    assert queue.upcoming == (b,)


def test_advance_on_empty_upcoming_clears_current():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.advance()

    assert queue.advance() is None
    assert queue.current is None
    assert queue.is_empty


def test_total_duration_counts_current_and_upcoming():
    queue = TrackQueue()
    queue.enqueue(make_track("a", 100), VIKTOR)
    queue.enqueue(make_track("b", 200), VIKTOR)
    queue.enqueue(make_track("c", 300), VIKTOR)
    assert queue.total_duration == 600

    queue.advance()
    assert queue.total_duration == 600

    queue.remove_number(3)
    assert queue.total_duration == 300

    queue.advance()
    assert queue.total_duration == 200

    queue.advance()
    assert queue.total_duration == 0


def test_clear_empties_current_and_upcoming():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.enqueue(make_track("b"), VIKTOR)
    queue.advance()

    queue.clear()

    assert queue.is_empty
    assert queue.total_duration == 0


def numbers(queue: TrackQueue) -> list[int]:
    return [queued.number for queued in queue.numbered_upcoming]


def test_numbers_count_up_from_one():
    queue = TrackQueue()
    a, b = make_track("a"), make_track("b")
    queue.enqueue(a, VIKTOR)
    queue.enqueue(b, VIKTOR)

    assert queue.numbered_upcoming == (QueuedTrack(1, a, VIKTOR), QueuedTrack(2, b, VIKTOR))


def test_the_same_track_remembers_who_added_it_each_time():
    queue = TrackQueue()
    queue.enqueue(make_track("same"), VIKTOR)
    queue.enqueue(make_track("same"), ANNA)

    assert [queued.added_by for queued in queue.numbered_upcoming] == [VIKTOR, ANNA]


def test_numbers_stay_the_same_as_tracks_play():
    queue = TrackQueue()
    for title in ("a", "b", "c"):
        queue.enqueue(make_track(title), VIKTOR)

    queue.advance()
    queue.advance()

    assert numbers(queue) == [3]


def test_numbers_are_not_reused_after_tracks_leave_the_queue():
    queue = TrackQueue()
    for title in ("a", "b", "c"):
        queue.enqueue(make_track(title), VIKTOR)
    queue.advance()  # a played, 1 is gone
    queue.remove_number(3)

    queue.enqueue(make_track("d"), VIKTOR)

    assert numbers(queue) == [2, 4]


def test_remove_number_tells_identical_tracks_apart():
    queue = TrackQueue()
    for title in ("a", "same", "same"):
        queue.enqueue(make_track(title), VIKTOR)
    queue.advance()

    assert queue.remove_number(3) == make_track("same")
    assert numbers(queue) == [2]


def test_remove_number_without_a_match_returns_none():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.enqueue(make_track("b"), VIKTOR)
    queue.advance()  # a is current, so number 1 can no longer be removed

    assert queue.remove_number(1) is None
    assert queue.remove_number(3) is None
    assert queue.current == make_track("a")
    assert numbers(queue) == [2]


def test_find_number_only_finds_waiting_tracks():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.enqueue(make_track("b"), ANNA)
    queue.advance()  # a is current

    assert queue.find_number(2) == QueuedTrack(2, make_track("b"), ANNA)
    assert queue.find_number(1) is None
    assert queue.find_number(3) is None


def test_last_number_by_skips_the_current_track_and_other_people():
    queue = TrackQueue()
    for title, person in (("a", ANNA), ("b", VIKTOR), ("c", VIKTOR), ("d", ANNA)):
        queue.enqueue(make_track(title), person)
    queue.advance()  # Anna's a is current

    assert queue.last_number_by(VIKTOR.user_id) == 3
    assert queue.last_number_by(ANNA.user_id) == 4
    queue.remove_number(4)
    assert queue.last_number_by(ANNA.user_id) is None


def test_remove_all_by_keeps_the_current_track_and_other_people():
    queue = TrackQueue()
    for title, person in (("a", VIKTOR), ("b", VIKTOR), ("c", ANNA), ("d", VIKTOR)):
        queue.enqueue(make_track(title), person)
    queue.advance()  # Viktor's a is current

    assert queue.remove_all_by(VIKTOR.user_id) == 2
    assert queue.current == make_track("a")
    assert numbers(queue) == [3]
    assert queue.remove_all_by(VIKTOR.user_id) == 0


def test_votes_to_remove_count_each_person_once_per_track():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.enqueue(make_track("b"), VIKTOR)

    assert queue.vote_to_remove(1, user_id=5) == 1
    assert queue.vote_to_remove(1, user_id=5) == 1
    assert queue.vote_to_remove(2, user_id=6) == 1
    assert queue.vote_to_remove(1, user_id=6) == 2


def test_votes_to_remove_do_not_carry_over_to_the_next_session():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.vote_to_remove(1, user_id=5)
    queue.reset()
    queue.enqueue(make_track("b"), VIKTOR)

    assert queue.vote_to_remove(1, user_id=6) == 1


def test_position_of_follows_the_track_as_the_queue_moves():
    queue = TrackQueue()
    for title in ("a", "b", "c"):
        queue.enqueue(make_track(title), VIKTOR)

    assert queue.position_of(3) == 3
    queue.advance()
    assert queue.position_of(3) == 2


def test_position_of_a_track_not_waiting_is_none():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.advance()  # a is current, so it is no longer waiting

    assert queue.position_of(1) is None
    assert queue.position_of(2) is None


def test_current_track_keeps_its_number():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.enqueue(make_track("b"), VIKTOR)
    assert queue.current_number is None

    queue.advance()
    assert queue.current_number == 1

    queue.advance()
    assert queue.current_number == 2


def test_current_number_is_gone_when_nothing_is_current():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.advance()

    queue.advance()
    assert queue.current_number is None

    queue.enqueue(make_track("b"), VIKTOR)
    queue.advance()
    queue.clear()
    assert queue.current_number is None


def test_clear_keeps_counting():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.enqueue(make_track("b"), VIKTOR)

    queue.clear()
    queue.enqueue(make_track("c"), VIKTOR)

    assert numbers(queue) == [3]


def test_reset_empties_the_queue_and_restarts_numbers():
    queue = TrackQueue()
    queue.enqueue(make_track("a"), VIKTOR)
    queue.enqueue(make_track("b"), VIKTOR)
    queue.advance()

    queue.reset()

    assert queue.is_empty
    queue.enqueue(make_track("c"), VIKTOR)
    assert numbers(queue) == [1]


def test_time_until_counts_current_and_tracks_ahead():
    queue = TrackQueue()
    queue.enqueue(make_track("a", 100), VIKTOR)
    queue.enqueue(make_track("b", 200), VIKTOR)
    queue.enqueue(make_track("c", 300), VIKTOR)
    queue.advance()  # a is current

    assert queue.time_until(1) == 100
    assert queue.time_until(2) == 300


def test_time_until_with_nothing_playing():
    queue = TrackQueue()
    queue.enqueue(make_track("a", 100), VIKTOR)
    queue.enqueue(make_track("b", 200), VIKTOR)

    assert queue.time_until(1) == 0
    assert queue.time_until(2) == 100
