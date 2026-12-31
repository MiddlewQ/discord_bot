from src.messages.cards import queued_card_header


def test_header_of_a_track_that_plays_next():
    assert queued_card_header(0) == "Added to queue · up next"


def test_header_with_one_song_ahead():
    assert queued_card_header(1) == "Added to queue · 1 song ahead"


def test_header_with_several_songs_ahead():
    assert queued_card_header(3) == "Added to queue · 3 songs ahead"
