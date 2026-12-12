"""svg.charts time axes: calendar ticks, datetime inputs of every kind, saving datetimes, annotations at times."""

from __future__ import annotations

import datetime as dt
import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.library.charts._scale import TimeScale, seconds


def _ticks(element: svg.Element) -> list[str]:
    return [text.text_content for text in element.find_all("text")]


@pytest.mark.parametrize(("low", "high", "labels"), [
    (dt.datetime(2026, 1, 1, 8), dt.datetime(2026, 1, 1, 17), ["08:00", "10:00", "12:00", "14:00", "16:00"]),
    (dt.datetime(2026, 1, 1, 8), dt.datetime(2026, 1, 5, 17), ["Jan 02", "Jan 03", "Jan 04", "Jan 05"]),
    (dt.datetime(2026, 1, 2), dt.datetime(2026, 1, 30), ["Jan 05", "Jan 12", "Jan 19", "Jan 26"]),
    (dt.datetime(2026, 1, 1), dt.datetime(2026, 8, 1), ["Jan 2026", "Apr 2026", "Jul 2026"]),
    (dt.datetime(2010, 1, 1), dt.datetime(2026, 1, 1), ["2010", "2015", "2020", "2025"]),
])
def test_ticks_fall_on_calendar_steps(low: dt.datetime, high: dt.datetime, labels: list[str]) -> None:
    start, end = seconds(np.array([low, high], dtype="datetime64[us]")).tolist()
    assert TimeScale(start, end, 0, 100).labels == labels


@pytest.mark.parametrize("span", [2, 7, 90, 3600, 86400 * 8, 86400 * 39, 86400 * 45, 86400 * 400, 86400 * 365 * 3,
                                  86400 * 365 * 25, 86400 * 365 * 90])
def test_every_span_gets_two_to_ten_ticks(span: int) -> None:
    low = seconds(np.array([dt.datetime(2026, 3, 9, 7, 13, 5)], dtype="datetime64[us]"))[0]
    assert 2 <= len(TimeScale(low, low + span, 0, 100).ticks) <= 10


def test_ticks_read_the_wall_clock_of_zoned_times() -> None:
    zone = dt.timezone(dt.timedelta(hours=-5))
    hours = [dt.datetime(2026, 3, 2, hour, tzinfo=zone) for hour in range(8, 18)]
    line = svg.charts.Line(list(range(10)), x=hours)
    assert _ticks(line.parts.x_axis)[:5] == ["08:00", "10:00", "12:00", "14:00", "16:00"]


def test_pandas_zoned_times_keep_their_wall_clock() -> None:
    pd = pytest.importorskip("pandas")

    hours = pd.date_range("2026-03-02 08:00", periods=10, freq="h", tz="Europe/Paris")
    line = svg.charts.Line(pd.Series(range(10), index=hours), x=hours)
    assert _ticks(line.parts.x_axis)[0] == "08:00"


def test_a_format_overrides_the_tick_labels() -> None:
    start, end = seconds(np.array(["2026-01-01", "2026-03-01"], dtype="datetime64[D]")).tolist()
    assert TimeScale(start, end, 0, 100, format="%m/%y").labels[0] == "01/26"


@pytest.mark.parametrize("days", [
    [dt.date(2026, 1, 1), dt.date(2026, 2, 1), dt.date(2026, 3, 1)],
    [dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc), dt.datetime(2026, 2, 1), dt.datetime(2026, 3, 1)],
    np.array(["2026-01-01", "2026-02-01", "2026-03-01"], dtype="datetime64[D]"),
])
def test_lines_and_scatters_take_datetimes(days: object) -> None:
    line = svg.charts.Line([1, 3, 2], x=days)
    assert _ticks(line.parts.x_axis)[0] == "Jan 2026"
    assert line.x.dtype.kind == "M"
    assert _ticks(svg.charts.Scatter(days, [1, 3, 2]).parts.x_axis)[0] == "Jan 2026"


def test_pandas_datetimes_become_numpy_times() -> None:
    pd = pytest.importorskip("pandas")

    line = svg.charts.Line([1, 2, 3], x=pd.date_range("2026-01-01", periods=3, freq="MS"))
    assert line.x.dtype.kind == "M"


def test_datetimes_save_and_reopen() -> None:
    plot = svg.charts.Plot(svg.charts.Line([1, 3, 2], x=[dt.date(2026, 1, 1), dt.date(2026, 2, 1),
                                                          dt.date(2026, 3, 1)]),
                           svg.charts.Rule(x=dt.date(2026, 2, 10), label="launch"))
    doc = svg.Document(400, 260)
    doc.add(plot)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        again = svg.Document.from_string(doc.to_string())[0]
    assert _ticks(again) == _ticks(plot)


def test_time_and_category_layers_do_not_mix() -> None:
    with pytest.raises(ValueError, match="mix"):
        svg.charts.Plot(svg.charts.Line([1, 2], x=[dt.date(2026, 1, 1), dt.date(2026, 2, 1)]),
                        svg.charts.Bar([1, 2]))
