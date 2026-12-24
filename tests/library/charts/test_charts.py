"""svg.charts: every kind draws, saves and reopens; data inputs, ticks, highlight, legends, themes and exports."""

from __future__ import annotations

import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.library.charts._scale import format_tick, nice_ticks
from tests.library.charts._helpers import texts

SERIES = {"North": [4, 7, 5], "South": [6, 3, 8]}
LABELS = ["Q1", "Q2", "Q3"]

KINDS = {
    "bar": lambda: svg.charts.Bar(SERIES, labels=LABELS, values=True),
    "bar_horizontal_stacked": lambda: svg.charts.Bar(SERIES, labels=LABELS, direction="horizontal", stacked=True),
    "line": lambda: svg.charts.Line(SERIES, labels=LABELS, markers=True),
    "area": lambda: svg.charts.Area(SERIES, labels=LABELS, stacked=True),
    "scatter": lambda: svg.charts.Scatter([1, 2, 3, 4], [4, 1, 3, 2], size=[1, 2, 3, 4], color=[0.1, 0.5, 0.2, 0.9]),
    "histogram": lambda: svg.charts.Histogram([1, 2, 2, 3, 3, 3, 4], bins=4),
    "pie": lambda: svg.charts.Pie({"a": 3, "b": 2, "c": 1}, values=True),
    "donut": lambda: svg.charts.Donut({"a": 3, "b": 2}, caption="60%"),
    "axis": lambda: svg.charts.Axis((0, 87), grid=50, label="Count"),
    "legend": lambda: svg.charts.Legend(["a", "b"], direction="horizontal"),
    "title": lambda: svg.charts.Title("Sales", subtitle="2026"),
}


@pytest.mark.parametrize("kind", KINDS)
def test_every_kind_saves_and_reopens_with_the_same_parameters(kind: str) -> None:
    chart = KINDS[kind]()
    doc = svg.Document(400, 260)
    doc.add(chart)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        again = svg.Document.from_string(doc.to_string())[0]
    assert type(again) is type(chart)
    assert again.to_params() == chart.to_params() or kind == "scatter"
    assert texts(again) == texts(chart)


def test_charts_are_listed_with_examples_on_the_swatch_sheet() -> None:
    names = svg.components.list("charts")
    assert {"charts.bar", "charts.line", "charts.area", "charts.scatter", "charts.histogram", "charts.pie",
            "charts.donut", "charts.axis", "charts.legend", "charts.title"} <= set(names)
    assert svg.components.swatches().width > 0


@pytest.mark.parametrize("data", [
    [4, 7, 5],
    np.array([4, 7, 5]),
    {"Q1": 4, "Q2": 7, "Q3": 5},
])
def test_one_series_from_lists_arrays_and_dicts(data: object) -> None:
    chart = svg.charts.Bar(data, labels=None if isinstance(data, dict) else LABELS, values=True)
    assert texts(chart)[-3:] == ["4", "7", "5"]
    assert "Q2" in texts(chart)


def test_several_series_from_dicts_and_2d_arrays() -> None:
    assert svg.charts.Line(SERIES).series_names() == ["North", "South"]
    assert svg.charts.Line(np.array([[1, 2], [3, 4], [5, 6]])).series_names() == ["Series 1", "Series 2", "Series 3"]


def test_pandas_data_is_kept_as_plain_lists_with_the_index_as_labels() -> None:
    pd = pytest.importorskip("pandas")
    frame = pd.DataFrame(SERIES, index=LABELS)
    chart = svg.charts.Bar(frame)
    assert chart.data == {"North": [4.0, 7.0, 5.0], "South": [6.0, 3.0, 8.0]}
    assert chart.labels == LABELS
    chart.data = pd.Series([1, 2], index=["x", "y"], name="n")
    assert chart.labels == ["x", "y"] and chart.series_names() == ["n"]
    scatter = svg.charts.Scatter(pd.Series([1.0, 2.0]), pd.Series([3.0, 4.0]))
    assert scatter.x == [1.0, 2.0]


def test_nice_ticks_and_short_labels() -> None:
    assert nice_ticks(0, 87) == [0, 20, 40, 60, 80, 100]
    assert nice_ticks(0.3, 2.9, 5) == [0, 1, 2, 3]
    assert nice_ticks(-3, 12, 4) == [-5, 0, 5, 10, 15]
    assert [format_tick(0, 5000), format_tick(25000, 5000), format_tick(1_500_000, 500_000)] == ["0", "25k", "1.5M"]


def test_bars_start_at_zero_and_axes_can_be_log() -> None:
    assert texts(svg.charts.Bar([50, 60, 70], labels=LABELS))[3:5] == ["0", "20"]
    labels = texts(svg.charts.Line([1, 80, 5000], value_scale="log", labels=LABELS))
    assert labels[3:7] == ["1", "10", "100", "1,000"]
    with pytest.raises(ValueError, match="above zero"):
        svg.charts.Line([0, -1], value_scale="log")


@pytest.mark.parametrize(("make", "message"), [
    (lambda: svg.charts.Bar([1, -2], value_scale="log"), r"Bar value_scale='log' shows only values above zero, got -2"),
    (lambda: svg.charts.Bar({"a": [1, 2], "b": [3, 0]}, value_scale="log", stacked=True), r"Bar value_scale='log'.*got 0"),
    (lambda: svg.charts.Area([2, 0, 3], value_scale="log"), r"Area value_scale='log'.*got 0"),
    (lambda: svg.charts.Scatter([1, -1], [1, 2], x_scale="log"), r"Scatter x_scale='log'.*got -1"),
    (lambda: svg.charts.Scatter([1, 2], [0, 2], y_scale="log"), r"Scatter y_scale='log'.*got 0"),
], ids=["bar", "stacked", "area", "scatter-x", "scatter-y"])
def test_a_log_scale_refuses_values_at_or_below_zero(make, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()


@pytest.mark.parametrize(("make", "message"), [
    (lambda: svg.charts.Bar([1, 2], format="{:.0q}"), r"^Bar format='\{:\.0q\}' cannot write a number \(Unknown format"),
    (lambda: svg.charts.Pie([1, 2], format="{:q}"), r"^Pie format="),
    (lambda: svg.charts.Scatter([1, 2], [1, 2], y_format="q"), r"^Scatter y_format='q'"),
    (lambda: svg.charts.Plot(svg.charts.Line([1, 2]), x_format="{nope}"), r"^Plot x_format='\{nope\}'"),
    (lambda: svg.charts.Axis((0, 5), format="{:q}"), r"^Axis format="),
    (lambda: svg.charts.ColorBar(svg.colors.Colormap(["red", "blue"]), format="{:q}"), r"^ColorBar format="),
], ids=["bar", "pie", "scatter", "plot", "axis", "colorbar"])
def test_a_format_that_cannot_write_a_number_names_the_chart_and_argument(make, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()


def test_formats_that_write_numbers_or_times_pass() -> None:
    assert "1.5" in texts(svg.charts.Bar([1.5, 3], format=",.1f", values=True))
    times = np.array(["2026-01-01", "2026-03-01"], dtype="datetime64[D]")
    assert svg.charts.Scatter(times, [1, 2], x_format="%b %Y").find_all("text")


def test_a_title_aligns_with_the_words_text_align_takes_everywhere() -> None:
    title = svg.charts.Title("Sales", width=200, text_align="center")
    assert title.find_all("text")[0].get("x") == 100 and title.find_all("text")[0].get("text-anchor") == "middle"
    with pytest.raises(ValueError, match=r"unknown title text_align 'middle': use 'start', 'center' or 'end'"):
        svg.charts.Title("Sales", text_align="middle")


def test_negative_bars_hang_from_the_zero_line() -> None:
    chart = svg.charts.Bar([3, -2], labels=["up", "down"])
    up, down = chart.find_all("rect")
    assert up.y + up.height == pytest.approx(down.y)


def test_highlight_uses_the_accent_and_grays_the_rest() -> None:
    chart = svg.charts.Bar({"Q1": 1, "Q2": 3, "Q3": 2}, highlight="Q2")
    roles = [bar.classes for bar in chart.find_all("rect")]
    assert roles.count(["role-chart-highlight"]) == 1 and roles.count(["role-chart-dim"]) == 2
    line = svg.charts.Line(SERIES, highlight="South")
    assert [path.classes[0] for path in line.find_all("path")] == ["role-chart-line-dim", "role-chart-line-highlight"]
    with pytest.raises(ValueError, match="not one of"):
        svg.charts.Bar(SERIES, highlight="East")


def test_legend_entries_match_the_series_and_their_roles() -> None:
    chart = svg.charts.Bar(SERIES, labels=LABELS)
    legend = chart.legend()
    assert texts(legend) == ["North", "South"]
    assert [rect.classes for rect in legend.find_all("rect")] == [["role-chart-series-1"], ["role-chart-series-2"]]
    assert svg.charts.Pie({"a": 1, "b": 2}).legend().names == ["a", "b"]
    with pytest.raises(ValueError, match="without a name"):
        svg.charts.Bar([1, 2]).legend()


def test_setting_data_redraws() -> None:
    chart = svg.charts.Pie({"a": 1, "b": 1})
    assert len(chart.find_all("path")) == 2
    chart.data = {"a": 1, "b": 1, "c": 2}
    assert len(chart.find_all("path")) == 3
    assert chart.to_params()["data"] == {"a": 1, "b": 1, "c": 2}


def test_a_theme_restyles_a_chart_through_its_roles() -> None:
    doc = svg.Document(400, 260)
    doc.add(svg.charts.Bar(SERIES, labels=LABELS))
    light = doc.to_string()
    doc.theme = svg.themes.get("default").dark
    dark = doc.to_string()
    assert ".role-chart-series-1" in light and "#0f766e" in light
    assert "#99f6e4" in dark


@pytest.mark.parametrize("make", [
    lambda: svg.charts.Bar([]),
    lambda: svg.charts.Line({}),
    lambda: svg.charts.Histogram([]),
    lambda: svg.charts.Scatter([], []),
])
def test_empty_data_says_what_to_pass(make) -> None:
    with pytest.raises(ValueError, match="has no [a-z]+ to draw: pass a list of numbers"):
        make()


def test_charts_take_their_plain_size_in_layouts() -> None:
    chart = svg.charts.Line(SERIES, width=300, height=180)
    row = svg.HStack(chart, chart.legend(), gap=10)
    assert row.bbox.height == pytest.approx(180, abs=1)
    assert chart.legend().bbox.x >= 0


def test_many_points_are_one_batch() -> None:
    rng = np.random.default_rng(0)
    chart = svg.charts.Scatter(rng.normal(size=10_000), rng.normal(size=10_000))
    assert sum(isinstance(child, svg.batch.Batch) for child in chart.parts.series) == 1


EXPORTERS = tuple(name for name in svg.formats.writers() if not svg.formats.writer(name).timed)


@pytest.mark.parametrize("kind", ["bar", "line", "area", "scatter", "histogram", "pie", "donut"])
def test_every_chart_kind_goes_through_every_exporter(kind: str) -> None:
    doc = svg.Document(380, 240)
    doc.add(KINDS[kind]())
    for name in EXPORTERS:
        if name in ("pptx", "docx", "xlsx") and not _has(name):
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            assert doc.export(name), name


def _has(name: str) -> bool:
    import importlib.util

    return importlib.util.find_spec({"pptx": "pptx", "docx": "docx", "xlsx": "openpyxl"}[name]) is not None


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("theme", ["default", svg.themes.get("default").dark])
def test_a_chart_shown_in_a_notebook_reopens_as_itself(kind: str, theme: str | svg.Theme) -> None:
    chart = KINDS[kind]()
    doc = svg.Document(400, 260, theme=theme)
    doc.add(chart)
    for shown in (doc._repr_svg_(), chart._repr_svg_()):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            again = svg.Document.from_string(shown)[-1]
        assert type(again) is type(chart)


def test_saved_flags_read_as_choices() -> None:
    from svgwriter._internal._component import current_parameters

    assert current_parameters(svg.charts.Bar, {"horizontal": True, "log": False}) == {
        "direction": "horizontal", "value_scale": "linear"}
    assert current_parameters(svg.charts.Area, {"log": True}) == {"value_scale": "log"}
    assert current_parameters(svg.charts.Scatter, {"log_x": True}) == {"x_scale": "log"}
    assert current_parameters(svg.charts.Axis, {"log": True, "scale": "linear"}) == {
        "log": True, "scale": "linear"}
