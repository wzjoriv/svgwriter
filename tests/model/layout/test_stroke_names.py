"""A layout's stroke takes palette color names and role names, like its fill takes role names."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

import vecscript as vs
from vecscript.errors import ThemeError


def test_stroke_takes_a_palette_name() -> None:
    card = vs.VStack(vs.rect(0, 0, 5, 5), stroke="border")
    assert card.has_box
    assert card.box.stroke == vs.themes.get("default").palette.border


def test_stroke_takes_a_role_name() -> None:
    card = vs.VStack(vs.rect(0, 0, 5, 5), stroke="outline")
    assert card.has_box
    assert str(card.box.stroke) == "#bcbfc2"


def test_stroke_beside_a_role_fill_keeps_both() -> None:
    card = vs.VStack(vs.rect(0, 0, 5, 5), fill="surface", stroke="border")
    assert card.has_box
    assert card.box.classes == ["role-surface"]
    assert card.box.stroke is not None


STRIPES = 'name = "stripes"\n[palette.tiger]\nbase = "orange"\nshade = "#8a4b00"\n'


@pytest.fixture
def stripes() -> Iterator[vs.Theme]:
    theme = vs.Theme.from_toml(STRIPES)
    vs.registry.theme.register(theme)
    yield theme
    vs.registry.theme.unregister("stripes")


def test_a_custom_palette_stroke_waits_for_the_document(stripes: vs.Theme) -> None:
    card = vs.VStack(vs.rect(0, 0, 5, 5), stroke="tiger.shade", padding=2)
    assert card.has_box and card.box.stroke is None
    vs.Document(40, 40, theme="stripes").add(card)
    assert card.box.stroke == stripes.palette["tiger.shade"]


def test_an_unknown_stroke_name_raises_in_a_document(stripes: vs.Theme) -> None:
    with pytest.raises(ThemeError, match="did you mean 'tiger.shade'"):
        vs.Document(40, 40, theme="stripes").add(vs.VStack(vs.rect(0, 0, 5, 5), stroke="tiger.shad"))


def test_a_file_without_a_sheet_reopens_in_its_theme(stripes: vs.Theme) -> None:
    doc = vs.Document(60, 40, theme="stripes")
    doc.add(vs.VStack(vs.rect(0, 0, 5, 5), stroke="tiger.shade", padding=2))
    text = doc.to_string()
    back = vs.Document.from_string(text)
    assert isinstance(back[0], vs.VStack)
    assert back.theme.name == "stripes" and back.to_string() == text


def test_a_default_theme_file_names_no_theme() -> None:
    doc = vs.Document(60, 40)
    doc.add(vs.VStack(vs.rect(0, 0, 5, 5), padding=2))
    assert "document-theme" not in doc.to_string()
