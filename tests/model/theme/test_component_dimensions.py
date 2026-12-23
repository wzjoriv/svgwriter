"""Components left at None take their sizes from the theme's dimensions; given values win."""

from __future__ import annotations

import svgwriter as svg

DEFAULT = svg.themes.get("default")
SOFT = DEFAULT.replace(name="soft", dimensions={"radius": 14, "padding": 20, "line_height": 2})


def radii(element: svg.Element) -> set[object]:
    return {item.get("rx") for item in element.iter() if item.tag in ("rect", "path") and item.get("rx") is not None}


class TestCodeBlock:
    def test_padding_and_radius_follow_the_theme(self) -> None:
        with DEFAULT:
            plain = svg.CodeBlock("x = 1\ny = 2")
        with SOFT:
            soft = svg.CodeBlock("x = 1\ny = 2")
        small, large = plain.bbox, soft.bbox
        assert small is not None and large is not None
        assert large.width - small.width == 16 and large.height - small.height == 16
        assert radii(plain) == {6.0} and radii(soft) == {12.0}

    def test_given_values_win(self) -> None:
        with DEFAULT:
            plain = svg.CodeBlock("x", padding=3, corner_radius=1)
        with SOFT:
            soft = svg.CodeBlock("x", padding=3, corner_radius=1)
        assert plain.bbox == soft.bbox and radii(soft) == {1.0}

    def test_outside_a_theme_the_default_applies(self) -> None:
        with DEFAULT:
            inside = svg.CodeBlock("x = 1")
        assert svg.CodeBlock("x = 1").bbox == inside.bbox


class TestLayout:
    def test_callout_padding_follows_the_theme(self) -> None:
        tight = DEFAULT.replace(dimensions={"callout.padding": 2})
        with DEFAULT:
            plain = svg.Callout(svg.Text("hi")).bbox
            given = svg.Callout(svg.Text("hi"), padding=2).bbox
        with tight:
            themed = svg.Callout(svg.Text("hi")).bbox
        assert plain is not None and given is not None and themed is not None
        assert themed == given
        assert plain.width - themed.width == 12

    def test_text_block_line_height_follows_the_theme(self) -> None:
        with DEFAULT:
            plain = svg.TextBlock("a b c d e f", width=20).bbox
            given = svg.TextBlock("a b c d e f", width=20, line_height=2).bbox
        with SOFT:
            soft = svg.TextBlock("a b c d e f", width=20).bbox
        assert plain is not None and given is not None and soft is not None
        assert soft == given
        assert soft.height > plain.height

    def test_a_layout_measures_in_the_theme_in_effect(self) -> None:
        block = svg.TextBlock("a b c d e f", width=20)
        with DEFAULT:
            plain = block.bbox
        with SOFT:
            soft = block.bbox
        assert plain is not None and soft is not None and soft.height > plain.height


class TestCharts:
    def test_bar_radius_follows_the_theme(self) -> None:
        square = DEFAULT.replace(dimensions={"chart.bar.radius": 0})
        with DEFAULT:
            plain = svg.charts.Bar({"a": 3, "b": 5}, width=200, height=120)
        with square:
            flat = svg.charts.Bar({"a": 3, "b": 5}, width=200, height=120)
        assert radii(plain) == {2.0} and radii(flat) == {0.0}
