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


class FakeFont:
    """Stand in for a loaded font file. `instances` are its named variable styles."""

    def __init__(self, instances: tuple[str, ...]) -> None:
        self.instances = instances
        self.chosen: str | None = None

    def set_variation_by_name(self, name: str) -> None:
        if name not in self.instances:
            raise OSError("not a variation font")
        self.chosen = name


def load_bold(monkeypatch: pytest.MonkeyPatch, font: FakeFont) -> bool:
    """Load `font` as a bold face that has no bold file. Returns whether it needs fake bold."""
    monkeypatch.setattr(fonts, "resolve", lambda name, bold: ("family.ttf", False))
    monkeypatch.setattr(fonts.ImageFont, "truetype", lambda path, size, index=0: font)
    return fonts.load.__wrapped__("Family", 40, bold=True)[1]


def test_bold_uses_the_bold_style_of_a_variable_font(monkeypatch: pytest.MonkeyPatch) -> None:
    font = FakeFont(("Regular", "Bold"))

    assert load_bold(monkeypatch, font) is False
    assert font.chosen == "Bold"


def test_bold_is_faked_for_a_font_that_has_no_bold_style(monkeypatch: pytest.MonkeyPatch) -> None:
    assert load_bold(monkeypatch, FakeFont(())) is True
