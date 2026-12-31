from src.messages.queue_text import (
    format_queue_line,
    format_skipped_line,
    format_started_line,
    format_vote_line,
    shorten,
)
from src.player.track import Track
from src.player.track_queue import QueuedTrack, Requester


def make_queued(title: str, number: int = 7, duration: int = 249, name: str = "viktor") -> QueuedTrack:
    track = Track(title=title, webpage_url="https://youtu.be/a", duration=duration)
    return QueuedTrack(number, track, Requester(user_id=1, name=name))


def test_text_within_the_limit_is_unchanged():
    assert shorten("abcde", 5) == "abcde"


def test_longer_text_is_cut_to_the_limit():
    assert shorten("abcdef", 5) == "abcd…"


def test_queue_line_shows_number_title_and_length():
    assert format_queue_line(make_queued("Houdini")) == "`#7` Houdini · 4:09"


def test_queue_line_escapes_discord_formatting_in_titles():
    assert format_queue_line(make_queued("*NSYNC")) == "`#7` \\*NSYNC · 4:09"


def started_line(title: str, name: str) -> str:
    return f":notes: Started playing [{title}](https://youtu.be/a) · added by {name}"


def test_started_line_shows_a_short_title_and_name_in_full():
    queued = make_queued("Carl Douglas - Kung Fu Fighting", name="viktor")

    assert format_started_line(queued) == started_line("Carl Douglas - Kung Fu Fighting", "viktor")


def test_started_line_gives_the_title_the_room_a_short_name_leaves():
    queued = make_queued("a" * 100, name="bo")

    assert format_started_line(queued) == started_line("a" * 35 + "…", "bo")


def test_started_line_cuts_a_long_name_too():
    queued = make_queued("a" * 100, name="b" * 32)

    assert format_started_line(queued) == started_line("a" * 22 + "…", "b" * 14 + "…")


def test_skipped_line_cuts_a_long_title():
    track = make_queued("a" * 100).track

    assert format_skipped_line(track) == f":gear: [{'a' * 49}…](https://youtu.be/a) was skipped."


def test_skipped_line_shows_special_characters_as_typed():
    track = make_queued("*Live* Song").track

    assert format_skipped_line(track) == r":gear: [\*Live\* Song](https://youtu.be/a) was skipped."


def test_vote_line_shows_the_votes_and_the_number_to_type():
    assert format_vote_line(make_queued("Houdini"), votes=1, needed=2) == ":gear: 1/2 votes to remove `#7` **Houdini**"


def test_vote_line_cuts_a_long_title():
    line = format_vote_line(make_queued("a" * 100), votes=1, needed=2)

    assert line == f":gear: 1/2 votes to remove `#7` **{'a' * 37}…**"
