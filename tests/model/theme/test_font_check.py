from __future__ import annotations

import warnings

import pytest

import svgwriter as svg
from svgwriter._internal._presets import FONTS
from svgwriter.model.theme import _font_check

from tests.ops.test_fonts import _box_font


@pytest.fixture(autouse=True)
def fresh() -> object:
    state = FONTS.state()
    _font_check._CHECKED.clear()
    yield
    _font_check._CHECKED.clear()
    FONTS.restore(state)


def _document(family: str) -> svg.Document:
    doc = svg.Document(100, 40, theme=svg.themes.get("light").replace(fonts={"family": family}))
    doc.text("AA", x=0, y=30).as_role("text")
    return doc


def test_unknown_family_warns_once_with_a_suggestion() -> None:
    svg.registry.font(_box_font("SvgwThemeBox"))
    doc = _document("SvgwThemeBx, sans-serif")
    with pytest.warns(UserWarning, match=r"role 'text': font family 'SvgwThemeBx' .* did you mean 'SvgwThemeBox'"):
        doc.to_string()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        doc.to_string()


def test_nothing_available_warns() -> None:
    with pytest.warns(UserWarning, match="none of the font families 'Qqzzqqzzqq'"):
        _document("Qqzzqqzzqq").to_string()


def test_available_or_generic_families_are_quiet() -> None:
    svg.registry.font(_box_font("SvgwQuietBox"))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _document("SvgwQuietBox").to_string()
        _document("Qqzzqqzzqq, serif").to_string()
        svg.Document(10, 10, theme="sketch").text("x", x=0, y=9).as_role("text").root.tag  # noqa: B018


def test_registered_theme_font_is_used_in_pdf(tmp_path) -> None:
    before, after = tmp_path / "before.pdf", tmp_path / "after.pdf"
    _document("SvgwPdfBox").save(before)
    svg.registry.font(_box_font("SvgwPdfBox"))
    _document("SvgwPdfBox").save(after)
    assert after.read_bytes() != before.read_bytes()   # skia on macOS draws the box glyphs without naming the font
