"""vs.charts annotations: rules, bands and notes in a plot, on value and category axes."""

from __future__ import annotations

import pytest

import vecscript as vs
from tests.library.charts._helpers import texts

MONTHS = ["Jan", "Feb", "Mar"]


def test_a_rule_widens_the_axis_to_stay_visible() -> None:
    plot = vs.charts.Plot(vs.charts.Line([1, 2, 3]), vs.charts.Rule(y=10, label="cap"))
    assert "10" in texts(plot.parts.y_axis)
    rule = plot.parts.series[1].find("line")
    assert rule.classes == ["role-chart-rule"]
    assert float(rule.y1) == pytest.approx(float(rule.y2))


def test_vertical_rule_and_band_on_categories() -> None:
    plot = vs.charts.Plot(vs.charts.Bar([3, 5, 4], labels=MONTHS), vs.charts.Rule(x="Feb"),
                           vs.charts.Band(x=("Feb", "Mar")))
    rule = plot.parts.series[1].find("line")
    assert float(rule.x1) == pytest.approx(float(rule.x2))
    band = plot.parts.series[2].find("rect")
    assert band.classes == ["role-chart-band"]
    assert float(band.width) > 0


def test_a_note_points_at_its_value() -> None:
    plot = vs.charts.Plot(vs.charts.Line([3, 9, 4], labels=MONTHS), vs.charts.Note("peak", x="Feb", y=9))
    group = plot.parts.series[1]
    assert texts(group) == ["peak"]
    assert group.find("path").classes == ["role-chart-arrow"]
    quiet = vs.charts.Plot(vs.charts.Line([3, 9, 4]), vs.charts.Note("peak", x=1, y=9, arrow=False))
    assert quiet.parts.series[1].find("path") is None


def test_annotations_draw_nothing_alone_and_add_no_legend_entries() -> None:
    assert len(vs.charts.Band(y=(1, 2))) == 0
    plot = vs.charts.Plot(vs.charts.Line({"a": [1, 2]}), vs.charts.Rule(y=1))
    assert plot.legend().names == ["a"]


@pytest.mark.parametrize("make", [
    lambda: vs.charts.Rule(),
    lambda: vs.charts.Rule(x=1, y=2),
    lambda: vs.charts.Band(y=3),
])
def test_bad_positions_explain_themselves(make: object) -> None:
    with pytest.raises(ValueError):
        vs.charts.Plot(vs.charts.Line([1, 2]), make())  # type: ignore[operator]
