"""Hover styles written with palette and role names resolve to the theme's colors."""

import svgwriter as svg


def _hover_css(fill: str | None = None, stroke: str | None = None) -> str:
    doc = svg.Document(width=20, height=20, theme="default")
    doc.rect(0, 0, 10, 10, id="a", fill="teal").interact.hover(fill=fill, stroke=stroke)
    return doc.to_string()


def test_palette_name_resolves_to_its_color() -> None:
    palette = svg.themes.get("default").palette
    assert f"#a:hover {{ fill:{palette.foreground.svg_value()} !important }}" in _hover_css(fill="foreground")


def test_role_name_gives_the_role_paint() -> None:
    assert "stroke:#bcbfc2 !important" in _hover_css(stroke="outline")


def test_plain_colors_stay() -> None:
    assert "fill:tomato !important" in _hover_css(fill="tomato")
