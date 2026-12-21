import ast
from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.model.color import NAMED_COLORS

pytestmark = pytest.mark.pure


def test_every_css_name_is_a_color():
    assert len(svg.colors.list()) == 148
    for name in svg.colors.list():
        color = getattr(svg.colors, name)
        assert isinstance(color, svg.Color)
        assert color.name == name
        assert color == svg.Color(name)


def test_the_catalog_answers_with_the_color_the_string_gives():
    assert svg.colors.blue == svg.Color.from_string("blue")
    assert svg.colors.tomato.uint8 == (255, 99, 71, 255)
    assert svg.colors.rebeccapurple.hex == "#663399"
    assert str(svg.rect(0, 0, 1, 1, fill=svg.colors.tomato)) == str(svg.rect(0, 0, 1, 1, fill="tomato"))


def test_strings_keep_working():
    assert 'fill="blue"' in str(svg.rect(0, 0, 1, 1, fill="blue"))
    assert 'fill="rebeccapurple"' in str(svg.rect(0, 0, 1, 1, fill="rebeccapurple"))


def test_browsing_the_catalog():
    assert {"tomato", "rebeccapurple", "list", "get", "swatches"} <= set(dir(svg.colors))
    assert svg.colors.get("Tomato") is svg.colors.tomato
    assert "<rect" in svg.colors.swatches().to_string()


def test_an_unknown_name_suggests_the_closest():
    with pytest.raises(AttributeError, match="did you mean 'tomato'"):
        svg.colors.tomatoo  # noqa: B018
    with pytest.raises(svg.errors.UnknownNameError, match="did you mean 'tomato'"):
        svg.colors.get("tomatoo")


def test_the_typed_names_are_every_color():
    source = Path(svg.colors.__file__).read_text(encoding="utf-8")
    typed = {
        node.target.id
        for branch in ast.parse(source).body
        if isinstance(branch, ast.If)
        for node in branch.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    assert typed == set(NAMED_COLORS)


def test_lowercase_color_builds_a_color():
    assert svg.Color is svg.Color
    assert svg.Color("teal") == svg.colors.teal
    assert svg.colors.as_color("teal") == svg.Color("#008080")
