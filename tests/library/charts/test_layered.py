"""svg.charts.Plot: layers on shared axes, merged scales, colors, legends, a right axis, saving and errors."""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pytest

import svgwriter as svg

MONTHS = ["Jan", "Feb", "Mar", "Apr"]


def _texts(element: svg.Element) -> list[str]:
    return [text.text_content for text in element.find_all("text")]


def _combo(**options: Any) -> svg.charts.Plot:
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
    assert [line.classes for line in legend.find_all("line")] == [["role-chart-line-3"]]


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
def test_bad_layers_explain_themselves(layers: tuple[svg.charts.PlotLayer, ...], error: type[Exception]) -> None:
    with pytest.raises(error):
        svg.charts.Plot(*layers)


def test_right_must_name_one_of_the_layers() -> None:
    with pytest.raises(ValueError, match="out of range"):
        svg.charts.Plot(svg.charts.Line([1, 2]), right=3)
    with pytest.raises(TypeError, match="both"):
        svg.charts.Plot(svg.charts.Line([1, 2]), layers=[svg.charts.Line([1, 2])])


def test_share_puts_panels_on_one_range() -> None:
    small = svg.charts.Line([1, 2, 3], x=[0, 1, 2])
    big = svg.charts.Plot(svg.charts.Line([10, 40, 20], x=[0, 5, 9]), y_label="Count")
    panels = svg.charts.share(small, big)
    assert [panel.y_range for panel in panels] == [(0.0, 40.0), (0.0, 40.0)]
    assert panels[0].x_range == panels[1].x_range
    assert panels[1].y_label == "Count"
    assert big.y_range is None
    assert svg.charts.share(small, big, y=False)[0].y_range is None


def test_share_joins_category_axes_in_first_seen_order() -> None:
    first = svg.charts.Bar([1, 2], labels=["a", "b"])
    panels = svg.charts.share(first, svg.charts.Bar([5, 1], labels=["c", "a"]))
    assert [panel.x_range for panel in panels] == [["a", "b", "c"], ["a", "b", "c"]]
    assert [_texts(panel.parts.x_axis) for panel in panels] == [["a", "b", "c"]] * 2
    assert panels[0].y_range == panels[1].y_range
    assert first.plot is None and panels[0].layers[0] is not first


def test_layers_are_children_and_redraw_the_plot() -> None:
    line = svg.charts.Line([1, 3, 2], labels=["a", "b", "c"])
    plot = svg.charts.Plot(line, svg.charts.Rule(y=2))
    assert line.plot is plot and line.parent is plot.parts.series
    assert line.find("text") is None
    line.data = [1, 30, 2]
    assert "30" in _texts(plot.parts.y_axis)
    assert plot.parts.series[0] is line


def test_saved_plots_point_at_their_layers() -> None:
    doc = svg.Document(400, 260)
    doc.add(_combo())
    text = doc.to_string()
    assert text.count("$child") == 2
    assert "$element" not in text


def test_a_layer_left_out_draws_on_its_own_again() -> None:
    line = svg.charts.Line([1, 3, 2])
    plot = svg.charts.Plot(line)
    plot.layers = [svg.charts.Line([2, 2, 2])]
    assert line.plot is None and line.parent is None
    assert sorted(line.parts) == ["series", "x_axis", "y_axis"]


def test_a_cloned_plot_holds_its_own_layers() -> None:
    plot = _combo()
    copy = plot.clone()
    copy.layers[1].data = {"rate": [9, 9, 9, 9]}
    assert copy.layers[1].plot is copy and copy.layers[1].parent is copy.parts.series
    assert plot.layers[1].data == {"rate": [0.1, 0.3, 0.2, 0.4]}
    assert "9" not in _texts(plot)


def test_legend_keeps_a_layers_highlight() -> None:
    plot = svg.charts.Plot(svg.charts.Bar({"x": [1, 2], "y": [2, 1]}, labels=["a", "b"], highlight="y"),
                           svg.charts.Line({"fit": [1, 2]}, labels=["a", "b"]))
    legend = plot.legend()
    assert (legend.highlight, legend.highlight_among) == ([1], [0, 1])
    swatches = [mark.classes for mark in legend if mark.tag != "text"]
    assert swatches == [["role-chart-dim"], ["role-chart-highlight"], ["role-chart-line-3"]]
    assert plot.parts.series[1].find("path").classes == ["role-chart-line-3"]


def test_vertical_axis_titles_read_bottom_to_top() -> None:
    plot = _combo(right=1, y_label="Orders", right_label="Rate")
    titles = [plot.parts.y_axis.find_all("text")[-1], plot.parts.right_axis.find_all("text")[-1]]
    assert [title.text_content for title in titles] == ["Orders", "Rate"]
    assert all("rotate(-90" in str(title.transform) for title in titles)
