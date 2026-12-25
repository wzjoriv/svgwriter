"""A layout's stroke takes palette color names and role names, like its fill takes role names."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError


def test_stroke_takes_a_palette_name() -> None:
    card = svg.VStack(svg.rect(0, 0, 5, 5), stroke="border")
    assert card.box is not None
    assert card.box.stroke == svg.themes.get("default").palette.border


def test_stroke_takes_a_role_name() -> None:
    card = svg.VStack(svg.rect(0, 0, 5, 5), stroke="outline")
    assert card.box is not None
    assert str(card.box.stroke) == "#bcbfc2"


def test_stroke_beside_a_role_fill_keeps_both() -> None:
    card = svg.VStack(svg.rect(0, 0, 5, 5), fill="surface", stroke="border")
    assert card.box is not None
    assert card.box.classes == ["role-surface"]
    assert card.box.stroke is not None


STRIPES = 'name = "stripes"\n[palette.tiger]\nbase = "orange"\nshade = "#8a4b00"\n'


@pytest.fixture
def stripes() -> Iterator[svg.Theme]:
    theme = svg.Theme.from_toml(STRIPES)
    svg.registry.theme.register(theme)
    yield theme
    svg.registry.theme.unregister("stripes")


def test_a_custom_palette_stroke_waits_for_the_document(stripes: svg.Theme) -> None:
    card = svg.VStack(svg.rect(0, 0, 5, 5), stroke="tiger.shade", padding=2)
    assert card.box is not None and card.box.stroke is None
    svg.Document(40, 40, theme="stripes").add(card)
    assert card.box.stroke == stripes.palette["tiger.shade"]


def test_an_unknown_stroke_name_raises_in_a_document(stripes: svg.Theme) -> None:
    with pytest.raises(ThemeError, match="did you mean 'tiger.shade'"):
        svg.Document(40, 40, theme="stripes").add(svg.VStack(svg.rect(0, 0, 5, 5), stroke="tiger.shad"))


def test_a_file_without_a_sheet_reopens_in_its_theme(stripes: svg.Theme) -> None:
    doc = svg.Document(60, 40, theme="stripes")
    doc.add(svg.VStack(svg.rect(0, 0, 5, 5), stroke="tiger.shade", padding=2))
    text = doc.to_string()
    back = svg.Document.from_string(text)
    assert isinstance(back[0], svg.VStack)
    assert back.theme.name == "stripes" and back.to_string() == text


def test_a_default_theme_file_names_no_theme() -> None:
    doc = svg.Document(60, 40)
    doc.add(svg.VStack(svg.rect(0, 0, 5, 5), padding=2))
    assert "document-theme" not in doc.to_string()
