import ast
from pathlib import Path

import pytest

import vecscript as vs
from vecscript.model.color import NAMED_COLORS

pytestmark = pytest.mark.pure


def test_every_css_name_is_a_color():
    assert len(vs.colors.list()) == 148
    for name in vs.colors.list():
        color = getattr(vs.colors, name)
        assert isinstance(color, vs.Color)
        assert color.name == name
        assert color == vs.Color(name)


def test_the_catalog_answers_with_the_color_the_string_gives():
    assert vs.colors.blue == vs.Color.from_string("blue")
    assert vs.colors.tomato.uint8 == (255, 99, 71, 255)
    assert vs.colors.rebeccapurple.hex == "#663399"
    assert str(vs.rect(0, 0, 1, 1, fill=vs.colors.tomato)) == str(vs.rect(0, 0, 1, 1, fill="tomato"))


def test_strings_keep_working():
    assert 'fill="blue"' in str(vs.rect(0, 0, 1, 1, fill="blue"))
    assert 'fill="rebeccapurple"' in str(vs.rect(0, 0, 1, 1, fill="rebeccapurple"))


def test_browsing_the_catalog():
    assert {"tomato", "rebeccapurple", "list", "get", "swatches"} <= set(dir(vs.colors))
    assert vs.colors.get("Tomato") is vs.colors.tomato
    assert "<rect" in vs.colors.swatches().to_string()


def test_an_unknown_name_suggests_the_closest():
    with pytest.raises(AttributeError, match="did you mean 'tomato'"):
        vs.colors.tomatoo  # noqa: B018
    with pytest.raises(vs.errors.UnknownNameError, match="did you mean 'tomato'"):
        vs.colors.get("tomatoo")


def test_the_typed_names_are_every_color():
    source = Path(vs.colors.__file__).read_text(encoding="utf-8")
    typed = {
        node.target.id
        for branch in ast.parse(source).body
        if isinstance(branch, ast.If)
        for node in branch.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    assert typed == set(NAMED_COLORS)


def test_lowercase_color_builds_a_color():
    assert vs.Color is vs.Color
    assert vs.Color("teal") == vs.colors.teal
    assert vs.colors.as_color("teal") == vs.Color("#008080")
