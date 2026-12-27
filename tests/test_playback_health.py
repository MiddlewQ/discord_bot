from src.player.playback_health import PlaybackHealth


class BrokenCounter:
    def __init__(self):
        self.count = 0

    def __call__(self) -> None:
        self.count += 1


def health_after(*failed_songs: str) -> tuple[PlaybackHealth, BrokenCounter]:
    reports = BrokenCounter()
    health = PlaybackHealth(on_broken=reports)
    for song in failed_songs:
        health.song_failed(song)
    return health, reports


def test_two_failed_songs_are_not_reported():
    _, reports = health_after("a", "b")

    assert reports.count == 0


def test_three_different_failed_songs_are_reported():
    _, reports = health_after("a", "b", "c")

    assert reports.count == 1


def test_retrying_the_same_song_counts_once():
    _, reports = health_after("a", "a", "a", "b")

    assert reports.count == 0


def test_more_failures_are_not_reported_again():
    _, reports = health_after("a", "b", "c", "d", "e", "f", "g")

    assert reports.count == 1


def test_a_played_song_restarts_the_count():
    health, reports = health_after("a", "b")

    health.song_played()
    health.song_failed("c")

    assert reports.count == 0


def test_a_new_problem_after_a_played_song_is_reported():
    health, reports = health_after("a", "b", "c")

    health.song_played()
    for song in ("a", "b", "c"):
        health.song_failed(song)

    assert reports.count == 2
