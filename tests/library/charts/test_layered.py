"""svg.charts.Plot: layers on shared axes, merged scales, colours, legends, a right axis, saving and errors."""

from __future__ import annotations

import warnings

import numpy as np
import pytest

import svgwriter as svg

MONTHS = ["Jan", "Feb", "Mar", "Apr"]


def _texts(element: svg.Element) -> list[str]:
    return [text.text_content for text in element.find_all("text")]


def _combo(**options: object) -> svg.charts.Plot:
    return svg.charts.Plot(svg.charts.Bar({"orders": [4, 7, 5, 8]}, labels=MONTHS),
                           svg.charts.Line({"rate": [0.1, 0.3, 0.2, 0.4]}, labels=MONTHS, markers=True),
                           **options)


def test_layers_share_merged_value_and_category_axes() -> None:
    plot = svg.charts.Plot(svg.charts.Line([1, 2, 3], labels=["a", "b", "c"]),
                           svg.charts.Line([10, 20], labels=["c", "d"]))
    ticks = _texts(plot.parts.x_axis)
    assert ticks == ["a", "b", "c", "d"]
    assert "20" in _texts(plot.parts.y_axis)


def test_numeric_layers_take_the_widest_range() -> None:
    plot = svg.charts.Plot(svg.charts.Scatter([0, 1], [0, 1]), svg.charts.Line([5, 50], x=[2, 9]))
    assert "50" in _texts(plot.parts.y_axis)
    assert _texts(plot.parts.x_axis)[0] == "0"


def test_later_layers_take_the_next_series_colours() -> None:
    plot = _combo()
    bars, line = plot.parts.series
    assert bars.find("rect").classes == ["role-chart-series-1"]
    assert line.find("path").classes == ["role-chart-line-2"]


def test_legend_has_each_layers_swatch_and_colour() -> None:
    legend = svg.charts.Plot(svg.charts.Scatter([1, 2], [1, 2], name="dots"), svg.charts.Scatter([1, 2], [2, 1]),
                             svg.charts.Line({"fit": [1, 2]}, x=[1, 2])).legend()
    assert legend.names == ["dots", "fit"]
    assert legend.swatch == ["dot", "line"]
    assert legend.series == [0, 2]
    assert legend.find("line").classes == ["role-chart-line-3"]


def test_right_axis_by_layer_or_position() -> None:
    bars = svg.charts.Bar({"orders": [4, 7, 5, 8]}, labels=MONTHS)
    rate = svg.charts.Line({"rate": [0.1, 0.3, 0.2, 0.4]}, labels=MONTHS)
    plot = svg.charts.Plot(bars, rate, right=rate, right_label="Rate")
    assert plot.right == [1]
    assert "Rate" in _texts(plot.parts.right_axis)
    assert "0.4" in _texts(plot.parts.right_axis)
    assert "0.4" not in _texts(plot.parts.y_axis)
    assert "right_axis" not in _combo().parts


def test_plot_options_override_the_layers() -> None:
    plot = _combo(y_label="Orders", y_range=(0, 20), ticks=4)
    assert "Orders" in _texts(plot.parts.y_axis)
    assert _texts(plot.parts.y_axis)[-2] == "20"


def test_saves_and_reopens_as_a_plot() -> None:
    plot = _combo(right=1)
    doc = svg.Document(400, 260)
    doc.add(plot)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        again = svg.Document.from_string(doc.to_string())[0]
    assert type(again) is svg.charts.Plot
    assert again.series_names() == ["orders", "rate"]
    assert again.right == [1]
    assert _texts(again) == _texts(plot)


def test_setting_a_parameter_redraws() -> None:
    plot = _combo()
    plot.layers = [svg.charts.Line([1, 2, 3, 99])]
    assert "100" in _texts(plot.parts.y_axis)


def test_many_points_stay_one_batch() -> None:
    rng = np.random.default_rng(0)
    plot = svg.charts.Plot(svg.charts.Scatter(rng.normal(size=2000), rng.normal(size=2000)),
                           svg.charts.Line([0, 1], x=[-2, 2]))
    assert len(plot.parts.series[0]) == 1


@pytest.mark.parametrize(("layers", "error"), [
    ((), ValueError),
    ((svg.charts.Pie([1, 2]),), TypeError),
    ((svg.charts.Bar([1, 2]), svg.charts.Scatter([1, 2], [1, 2])), ValueError),
    ((svg.charts.Rule(y=3),), ValueError),
])
def test_bad_layers_explain_themselves(layers: tuple[svg.Element, ...], error: type[Exception]) -> None:
    with pytest.raises(error):
        svg.charts.Plot(*layers)


def test_right_must_name_one_of_the_layers() -> None:
    with pytest.raises(ValueError, match="out of range"):
        svg.charts.Plot(svg.charts.Line([1, 2]), right=3)
    with pytest.raises(TypeError, match="both"):
        svg.charts.Plot(svg.charts.Line([1, 2]), layers=[svg.charts.Line([1, 2])])
