"""svg.charts annotations: rules, bands and notes in a plot, on value and category axes."""

from __future__ import annotations

import pytest

import svgwriter as svg

MONTHS = ["Jan", "Feb", "Mar"]


def _texts(element: svg.Element) -> list[str]:
    return [text.text_content for text in element.find_all("text")]


def test_a_rule_widens_the_axis_to_stay_visible() -> None:
    plot = svg.charts.Plot(svg.charts.Line([1, 2, 3]), svg.charts.Rule(y=10, label="cap"))
    assert "10" in _texts(plot.parts.y_axis)
    rule = plot.parts.series[1].find("line")
    assert rule.classes == ["role-chart-rule"]
    assert float(rule.y1) == pytest.approx(float(rule.y2))


def test_vertical_rule_and_band_on_categories() -> None:
    plot = svg.charts.Plot(svg.charts.Bar([3, 5, 4], labels=MONTHS), svg.charts.Rule(x="Feb"),
                           svg.charts.Band(x=("Feb", "Mar")))
    rule = plot.parts.series[1].find("line")
    assert float(rule.x1) == pytest.approx(float(rule.x2))
    band = plot.parts.series[2].find("rect")
    assert band.classes == ["role-chart-band"]
    assert float(band.width) > 0


def test_a_note_points_at_its_value() -> None:
    plot = svg.charts.Plot(svg.charts.Line([3, 9, 4], labels=MONTHS), svg.charts.Note("peak", x="Feb", y=9))
    group = plot.parts.series[1]
    assert _texts(group) == ["peak"]
    assert group.find("path").classes == ["role-chart-arrow"]
    quiet = svg.charts.Plot(svg.charts.Line([3, 9, 4]), svg.charts.Note("peak", x=1, y=9, arrow=False))
    assert quiet.parts.series[1].find("path") is None


def test_annotations_draw_nothing_alone_and_add_no_legend_entries() -> None:
    assert len(svg.charts.Band(y=(1, 2))) == 0
    plot = svg.charts.Plot(svg.charts.Line({"a": [1, 2]}), svg.charts.Rule(y=1))
    assert plot.legend().names == ["a"]


@pytest.mark.parametrize("make", [
    lambda: svg.charts.Rule(),
    lambda: svg.charts.Rule(x=1, y=2),
    lambda: svg.charts.Band(y=3),
])
def test_bad_positions_explain_themselves(make: object) -> None:
    with pytest.raises(ValueError):
        svg.charts.Plot(svg.charts.Line([1, 2]), make())  # type: ignore[operator]
