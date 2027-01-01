"""The automatic font choice."""

import pytest

from p21studio import fonts
from p21studio.render import render, text_label

LATIN_TEXT = "Garage Bin 4"
JAPANESE_TEXT = "注意：高温"


def latin_family() -> str:
    """Return the Latin font that "auto" picks on this machine, or skip the test."""
    family = fonts.auto_family(LATIN_TEXT, bold=True)
    if family == "auto":
        pytest.skip("no Latin font from fonts.LATIN_FAMILIES is installed")
    return family


def test_auto_picks_a_latin_font_for_latin_text() -> None:
    assert latin_family() in fonts.LATIN_FAMILIES


def test_auto_keeps_the_japanese_default_for_japanese_text() -> None:
    assert fonts.auto_family(JAPANESE_TEXT, bold=True) == "auto"


def test_auto_keeps_the_default_when_no_latin_font_is_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fonts, "lookup", lambda font, bold=False: None)

    assert fonts.auto_family(LATIN_TEXT, bold=False) == "auto"


def test_latin_text_is_drawn_with_the_latin_font() -> None:
    # Regression: the Japanese default font spaced Latin letters badly on a printed label.
    explicit = render(text_label(LATIN_TEXT, font=latin_family()))

    automatic = render(text_label(LATIN_TEXT))

    assert automatic.image.tobytes() == explicit.image.tobytes()
    assert automatic.warnings == []
