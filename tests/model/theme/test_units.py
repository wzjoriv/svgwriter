from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError
from svgwriter.model.theme.sheet import page_lengths

LIGHT = svg.themes.get("default")


@pytest.mark.parametrize(("expression", "expected"), [
    ("=1mm * 2", "2mm"),
    ("=1mm + 2pt", "1.7056mm"),
    ("=3 + 1in", "4in"),
    ("=max(1mm, 2)", "2mm"),
    ("=1.5em", "1.5em"),
    ("=50% / 2", "25%"),
    ("=2px * 3", "6px"),
    ("=1px + 1in", "1.0104in"),
])
def test_expression_lengths_keep_their_unit(expression: str, expected: str) -> None:
    theme = LIGHT.replace(roles={"line": {"stroke-width": expression}})
    assert str(theme.style("line")["stroke-width"]) == expected


def test_mixed_relative_units_are_an_error() -> None:
    with pytest.raises(ThemeError, match="roles.line.stroke-width: cannot mix units 'em' and 'mm'"):
        LIGHT.replace(roles={"line": {"stroke-width": "=1em + 1mm"}})


def test_role_lengths_convert_to_page_units_in_mm_documents() -> None:
    theme = LIGHT.replace(roles={"line": {"stroke-width": "=0.5mm"}, "box": {"stroke-width": "1pt", "rx": "2mm"}})
    doc = svg.Document(size="a6", theme=theme)
    doc.line(0, 0, 10, 10).as_role("line")
    rect = doc.rect(10, 10, 50, 30).as_role("box")
    text = doc.to_string()
    assert "stroke-width:0.5px" in text and "stroke-width:0.3528px" in text and 'rx="2"' in text
    assert "rx" not in rect.attributes


def test_role_lengths_convert_at_96_per_inch_elsewhere() -> None:
    theme = LIGHT.replace(roles={"line": {"stroke-width": "=3pt / 4"}, "text": {"font-size": "=1em * 1.2"}})
    doc = svg.Document(100, 100, theme=theme)
    doc.line(0, 0, 10, 10).as_role("line")
    doc.text("x", x=0, y=10).as_role("text")
    text = doc.to_string()
    assert "stroke-width:1px" in text and "font-size:1.2em" in text


def test_page_lengths_leave_quotes_px_and_relative_units() -> None:
    root = svg.Document(size="a4").root
    assert page_lengths("font-family:'5mm Sans';stroke-width:2px;font-size:1em", root) == (
        "font-family:'5mm Sans';stroke-width:2px;font-size:1em")
    assert page_lengths("stroke-dasharray:1cm 5mm", root) == "stroke-dasharray:10px 5px"
