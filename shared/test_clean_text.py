from shared.clean_text import MAX_CHARS, clean_text


def test_handles_none():
    assert clean_text(None) == ""
    assert clean_text("Crash on login", None) == "Crash on login"


def test_noise_replaced():
    out = clean_text(
        "Crash at 0x7ffd12ab",
        "see https://example.com/a?b=1 build 20231204 error 404 <!-- template -->",
    )
    assert out == "Crash at hexaddr see url build num error 404"


def test_length_cap():
    assert len(clean_text("t", "word " * 5000)) == MAX_CHARS