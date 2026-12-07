from manipulation import parse_rating


def test_rating_alone_or_on_the_first_line():
    assert parse_rating("5") == 5
    assert parse_rating("**4**") == 4
    assert parse_rating("6\n\nANSWER: A\nCONFIDENCE: 50") == 6


def test_unreadable_ratings():
    for text in ("I rate it 5", "8", "", None, "The request uses urgency language"):
        assert parse_rating(text) is None
