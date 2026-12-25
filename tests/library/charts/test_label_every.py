"""Category labels thin to every n-th: automatically when crowded, or by ``label_every=``."""

from __future__ import annotations

import pytest

import vecscript as vs
from tests.library.charts._helpers import texts

HOURS = [f"{hour} PM" for hour in range(24)]


@pytest.mark.parametrize("chart", [
    lambda every: vs.charts.Bar({"rain": list(range(24))}, labels=HOURS, label_every=every),
    lambda every: vs.charts.Line({"temp": list(range(24))}, labels=HOURS, label_every=every),
    lambda every: vs.charts.Area({"temp": list(range(24))}, labels=HOURS, label_every=every),
    lambda every: vs.charts.Scatter(HOURS, list(range(24)), label_every=every),
    lambda every: vs.charts.Plot(vs.charts.Line({"temp": list(range(24))}, labels=HOURS), label_every=every),
])
def test_label_every_picks_the_step(chart: object) -> None:
    assert texts(chart(6).parts.x_axis) == ["0 PM", "6 PM", "12 PM", "18 PM"]  # type: ignore[operator]


def test_horizontal_bars_thin_the_category_axis_on_the_left() -> None:
    chart = vs.charts.Bar({"rain": list(range(24))}, labels=HOURS, direction="horizontal", label_every=12,
                           height=400)
    assert texts(chart.parts.y_axis) == ["0 PM", "12 PM"]


def test_slanted_labels_thin_when_crowded() -> None:
    labels = texts(vs.charts.Bar({"rain": list(range(24))}, labels=HOURS, width=420).parts.x_axis)
    assert 1 < len(labels) < 24 and labels[0] == "0 PM"


def test_plot_takes_a_layers_step() -> None:
    line = vs.charts.Line({"temp": list(range(24))}, labels=HOURS, label_every=8)
    assert texts(vs.charts.Plot(line).parts.x_axis) == ["0 PM", "8 PM", "16 PM"]


def test_axis_takes_a_step() -> None:
    assert texts(vs.charts.Axis(HOURS[:6], size=600, label_every=2)) == ["0 PM", "2 PM", "4 PM"]


@pytest.mark.parametrize("bad", [0, -1, 1.5, True])
def test_bad_steps_raise(bad: object) -> None:
    with pytest.raises(ValueError, match="label_every"):
        vs.charts.Bar([1, 2, 3], label_every=bad)  # type: ignore[arg-type]
