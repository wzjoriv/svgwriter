"""
Category and series charts: ``Bar``, ``Line`` and ``Area``, each also a plot layer.
"""

from __future__ import annotations

from typing import Any, ClassVar, Literal

import numpy as np

from ..._internal._component import component
from ..._internal._messages import count
from ..._internal._roles import themed_role
from ...model import batch
from ...model.elements.core import Element
from ...model.elements.shapes import Circle, Path, Polygon, Rect
from ...model.elements.shapes import Line as LineShape
from ._constants import (
    AREA_OPACITY,
    BATCH_FROM,
    CHART_HEIGHT,
    CHART_WIDTH,
    STACKED_AREA_OPACITY,
    TICKS,
    VALUE_HEADROOM,
    VALUE_ROOM,
)
from ._data import Table, series_table, times_of, values_of
from ._parts import label_step
from ._plot import Chart, check_log, nan_range, paint, value_text
from ._plot_area import Axes, PlotArea, locate
from ._scale import BandScale, Scale, seconds
from ._style import dimension, font_size, highlighted, text, text_width

__all__ = ["Area", "Bar", "Line", "bars", "value_axes"]


def bars(x: np.ndarray, y: np.ndarray, w: np.ndarray, h: np.ndarray, index: int, highlight: set[int] | None,
          colors: Any, radius: float, *, edge: bool = False, start: int = 0) -> list[Element]:
    """Bars of one series as rects, or as one numpy batch when there are many."""
    if len(x) >= BATCH_FROM:
        marks = batch.rects(x, y, w, h, rx=radius)
        return [paint(marks, index, "series", highlight, colors, edge=edge, start=start)]
    return [paint(Rect(float(a), float(b), float(c), float(d), rx=radius), index, "series", highlight, colors,
                  edge=edge, start=start) for a, b, c, d in zip(x, y, w, h, strict=True)]


def value_axes(log: bool, low: float, high: float, label: str | None, format: str | None,  # noqa: A002
                ticks: int, grid: bool = True, labeled: bool = False) -> Axes:
    """The value axis from *low* to *high*; *labeled* leaves headroom past the ends for value labels."""
    if labeled and not log:
        pad = (high - low) * VALUE_HEADROOM
        low, high = (low - pad if low < 0 else low), (high + pad if high > 0 else high)
    if log:
        positive = [value for value in (low, high) if value > 0]
        if not positive:
            raise ValueError("a log axis needs values above zero")
        low = min(positive) if low <= 0 else low
    return Axes("log" if log else "linear", (low, high), label, format=format, ticks=ticks, grid=grid)


def _choice(value: str, choices: tuple[str, ...], what: str) -> str:
    """*value* when it is one of *choices*, else a ValueError naming them."""
    if value not in choices:
        raise ValueError(f"{what} is one of {', '.join(map(repr, choices))}, not {value!r}")
    return value


@component("charts.bar")
class Bar(Chart):
    """A bar chart: vertical or horizontal bars, grouped or stacked, on a zero baseline.

    Parameters
    ----------
    data : list, dict, numpy array or pandas Series or DataFrame
        One series (a list, a dict of category to value, a pandas Series) or several (a dict of series name to
        values, a 2-D array with one series per row, a DataFrame with one series per column).
    labels : list of str, optional
        Category names. Defaults to None (the dict keys or pandas index, else 1, 2, 3...).
    width, height : float, optional
        Size of the whole chart, labels included. Defaults to 360 by 220.
    direction : {"vertical", "horizontal"}, optional
        ``"horizontal"`` bars grow rightward from categories down the left side. Defaults to ``"vertical"``.
    stacked : bool, optional
        Stack the series in one bar per category rather than side by side. Defaults to False.
    highlight : int, str or list, optional
        Bars to show in the theme's accent color with the rest grayed: categories (by index or label) for one
        series, series (by index or name) for several. Defaults to None.
    values : bool, optional
        Write each bar's value at its end (each stack's total when stacked). Defaults to False.
    value_scale : {"linear", "log"}, optional
        The scale of the value axis. Defaults to ``"linear"``.
    format : str, optional
        Format of tick and value labels: a spec (``",.0f"``) or a template (``"{:.0%}"``). Defaults to None.
    x_label, y_label : str, optional
        Axis titles. Defaults to None.
    ticks : int, optional
        About how many value ticks to show. Defaults to 5.
    label_every : int, optional
        Label every n-th category only (``2`` labels every other one). Defaults to None (as often as the labels
        fit without overlapping, slanted or not).
    colors : list of color, optional
        Explicit series colors instead of the theme's. Defaults to None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> chart = svg.charts.Bar({"Q1": 12, "Q2": 18, "Q3": 9}, highlight="Q2", values=True)
    >>> [t.text_content for t in chart.find_all("text")][-3:]
    ['12', '18', '9']
    >>> chart.data = {"Q1": 4, "Q2": 6, "Q3": 5}
    >>> [t.text_content for t in chart.find_all("text")][-3:]
    ['4', '6', '5']
    """

    data: Any
    labels: Any = None
    width: float = CHART_WIDTH
    height: float = CHART_HEIGHT
    direction: Literal["vertical", "horizontal"] = "vertical"
    stacked: bool = False
    highlight: Any = None
    values: bool = False
    value_scale: Literal["linear", "log"] = "linear"
    format: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    ticks: int = TICKS
    label_every: int | None = None
    colors: Any = None

    @property
    def _horizontal(self) -> bool:
        return _choice(self.direction, ("vertical", "horizontal"), "direction") == "horizontal"

    @property
    def _log(self) -> bool:
        return _choice(self.value_scale, ("linear", "log"), "value_scale") == "log"

    def _table(self) -> Table:
        return series_table(self.data, self.labels, type(self).__name__)

    def series_names(self) -> list[str]:
        """The series names, in order.

        Returns
        -------
        list of str
            The names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> bar = svg.charts.Bar({"a": [1, 2], "b": [3, 4]})
        >>> bar.series_names()
        ['a', 'b']
        """
        return self._table().names

    def _series_highlight(self) -> bool:
        return len(self._table().names) > 1

    def _levels(self) -> tuple[Table, np.ndarray, np.ndarray, float, float]:
        """The table, each bar's start and end value, and the value range to show."""
        table = self._table()
        finite = np.where(np.isfinite(table.values), table.values, 0.0)
        if self.stacked:
            ends_up = np.cumsum(np.where(finite > 0, finite, 0.0), axis=0)
            ends_down = np.cumsum(np.where(finite < 0, finite, 0.0), axis=0)
            ends = np.where(finite >= 0, ends_up, ends_down)
            low, high = float(min(0.0, ends_down.min())), float(max(0.0, ends_up.max()))
            return table, ends - finite, ends, low, high
        low, high = nan_range(table.values, include_zero=not self._log)
        return table, np.zeros_like(finite), finite, low, high

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        table, _, _, low, high = self._levels()
        if self._log:
            check_log(table.values, type(self).__name__, "value_scale")
        value = value_axes(self._log, low, high, self.x_label if self._horizontal else self.y_label, self.format,
                            self.ticks, labeled=self.values)
        category = Axes("category", table.categories, self.y_label if self._horizontal else self.x_label,
                        gap=dimension("bar.gap"), every=label_step(self.label_every))
        return (value, category) if self._horizontal else (category, value)

    def _room(self) -> tuple[float, float]:
        if not self.values:
            return 0.0, 0.0
        if not self._horizontal:
            return font_size("chart.value") * VALUE_ROOM, 0.0
        _, _, ends, _, _ = self._levels()
        return 0.0, max(text_width(value_text(v, self.format), "chart.value") for v in ends.max(axis=0)) + 6

    def _marks(self, area: PlotArea, start: int) -> list[Element]:
        table, starts, ends, _, _ = self._levels()
        values = table.values
        count = len(table.names)
        value_scale, band = (area.x, area.y) if self._horizontal else (area.y, area.x)
        if not isinstance(band, BandScale):
            raise ValueError("Bar needs a category axis; it can't share a plot with numeric x values")
        if self._log:
            starts = np.full_like(starts, value_scale.low)  # type: ignore[attr-defined]
        centers = locate(band, table.categories)
        slot = band.band if self.stacked else band.band / count
        thickness = slot * (1 - (0 if self.stacked or count == 1 else dimension("bar.group_gap")))
        radius = min(dimension("bar.radius"), thickness / 4)
        picked = highlighted(self.highlight, table.categories if count == 1 else table.names, "Bar")
        marks: list[Element] = []
        for index in range(count):
            offset = 0.0 if self.stacked else -band.band / 2 + slot * (index + 0.5)
            shown = np.isfinite(values[index]) & (values[index] != 0 if self.stacked else True)
            a = value_scale.map(starts[index][shown])
            b = value_scale.map(ends[index][shown])
            across = centers[shown] + offset - thickness / 2
            if self._horizontal:
                rects = (area.left + np.minimum(a, b), area.top + across, np.abs(b - a),
                         np.full(a.shape, thickness))
            else:
                rects = (area.left + across, area.top + np.minimum(a, b), np.full(a.shape, thickness),
                         np.abs(b - a))
            if count == 1 and picked:
                for state in (False, True):
                    chosen = np.array([(position in picked) == state for position in np.flatnonzero(shown)], bool)
                    if chosen.any():
                        x, y, w, h = (part[chosen] for part in rects)
                        marks += bars(x, y, w, h, 0 if state else 1, {0}, self.colors, radius)
            else:
                marks += bars(*rects, index, picked or None, self.colors, radius, edge=self.stacked, start=start)
        zero = float(value_scale.map(0.0 if not self._log else value_scale.low))  # type: ignore[attr-defined]
        if self._horizontal:
            marks.append(themed_role(LineShape(area.left + zero, area.top, area.left + zero, area.top + area.height),
                              "chart.axis"))
        else:
            marks.append(themed_role(LineShape(area.left, area.top + zero, area.left + area.width, area.top + zero),
                              "chart.axis"))
        if self.values:
            marks += self._value_labels(table, area, value_scale, centers, starts, ends, slot, count)
        return marks

    def _value_labels(self, table: Table, area: PlotArea, scale: Scale, centers: np.ndarray, starts: np.ndarray,
                      ends: np.ndarray, slot: float, count: int) -> list[Element]:
        size = font_size("chart.value")
        if self.stacked:
            totals = np.nansum(table.values, axis=0)
            spots = [(float(centers[i]), float(max(ends[:, i].max(), 0) if totals[i] >= 0 else ends[:, i].min()),
                      float(totals[i])) for i in range(len(centers))]
        else:
            spots = [(float(centers[i] - (count * slot) / 2 + slot * (s + 0.5)), float(ends[s, i]),
                      float(table.values[s, i])) for s in range(count) for i in range(len(centers))
                     if np.isfinite(table.values[s, i])]
        labels: list[Element] = []
        for across, end, value in spots:
            words = value_text(value, self.format)
            at = float(scale.map(end))
            if self._horizontal:
                x = area.left + at + (4 if value >= 0 else -4)
                labels.append(text(words, x, area.top + across, "chart.value", "start" if value >= 0 else "end",
                                   middle=True))
            else:
                y = area.top + at + (-4 if value >= 0 else size + 2)
                labels.append(text(words, area.left + across, y, "chart.value", "middle"))
        return labels


@component("charts.line")
class Line(Chart):
    """A line chart: one line per series over categories or numbers, with optional point markers.

    Parameters
    ----------
    data : list, dict, numpy array or pandas Series or DataFrame
        The series, as for :class:`Bar`. Missing values (NaN) break a line.
    x : list of float, optional
        Numeric positions of the points, shared by every series; with None the points sit on categories.
        Defaults to None.
    labels : list of str, optional
        Category names. Defaults to None.
    width, height : float, optional
        Size of the whole chart. Defaults to 360 by 220.
    markers : bool, optional
        Draw a dot on each point. Defaults to False.
    curve : {"linear", "smooth"}, optional
        Straight lines between the points, or a smooth curve through them (:func:`svgwriter.ops.smooth`).
        Defaults to "linear".
    highlight : int, str or list, optional
        Series to draw in the accent color, the rest grayed. Defaults to None.
    values : bool, optional
        Write each point's value above it. Defaults to False.
    value_scale : {"linear", "log"}, optional
        The scale of the value axis. Defaults to ``"linear"``.
    format : str, optional
        Format of value ticks and labels. Defaults to None.
    x_label, y_label : str, optional
        Axis titles. Defaults to None.
    ticks : int, optional
        About how many value ticks to show. Defaults to 5.
    label_every : int, optional
        Label every n-th category only (``2`` labels every other one). Defaults to None (as often as the labels
        fit without overlapping, slanted or not).
    colors : list of color, optional
        Explicit series colors instead of the theme's. Defaults to None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> chart = svg.charts.Line({"north": [3, 5, 4], "south": [2, 4, 6]}, labels=["Jan", "Feb", "Mar"], markers=True)
    >>> len(chart.find_all("path"))
    2
    >>> smooth = svg.charts.Line([3, 5, 4, 6], curve="smooth")
    >>> "C" in str(smooth.find_all("path")[0].d)
    True
    """

    data: Any
    x: Any = None
    labels: Any = None
    width: float = CHART_WIDTH
    height: float = CHART_HEIGHT
    markers: bool = False
    curve: Literal["linear", "smooth"] = "linear"
    highlight: Any = None
    values: bool = False
    value_scale: Literal["linear", "log"] = "linear"
    format: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    ticks: int = TICKS
    label_every: int | None = None
    colors: Any = None

    legend_swatch: ClassVar[str] = "line"
    _area: ClassVar[bool] = False

    @property
    def _log(self) -> bool:
        return _choice(self.value_scale, ("linear", "log"), "value_scale") == "log"

    def _table(self) -> Table:
        return series_table(self.data, self.labels, type(self).__name__)

    def series_names(self) -> list[str]:
        """The series names, in order.

        Returns
        -------
        list of str
            The names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.charts.Line([[1, 2], [3, 4]])
        >>> line.series_names()
        ['Series 1', 'Series 2']
        """
        return self._table().names

    def _positions(self, table: Table) -> np.ndarray | None:
        """The numeric x of each point (seconds for datetimes), or None for points on categories."""
        if self.x is None:
            return None
        times = times_of(self.x)
        xs = seconds(times) if times is not None else values_of(self.x, type(self).__name__, "x")
        if len(xs) != table.values.shape[1]:
            raise ValueError(f"{type(self).__name__} has {table.values.shape[1]} values per series but "
                             f"{count(len(xs), 'x position')}")
        return xs

    def _levels(self, table: Table) -> tuple[np.ndarray, np.ndarray, tuple[float, float]]:
        """Each series' baseline and top, and the value range to show."""
        values = table.values
        return np.zeros_like(values), values, nan_range(values)

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        table = self._table()
        xs = self._positions(table)
        x = (Axes("category", table.categories, self.x_label, every=label_step(self.label_every)) if xs is None
             else Axes("time" if times_of(self.x) is not None else "linear", (float(np.nanmin(xs)),
                       float(np.nanmax(xs))), self.x_label, nice=False))
        _, _, (low, high) = self._levels(table)
        if self._log:
            check_log(table.values, type(self).__name__, "value_scale")
        return x, value_axes(self._log, low, high, self.y_label, self.format, self.ticks, labeled=self.values)

    def _room(self) -> tuple[float, float]:
        return (font_size("chart.value") * VALUE_ROOM if self.values else 0.0), 0.0

    def _marks(self, area: PlotArea, start: int) -> list[Element]:
        table = self._table()
        bases, tops, _ = self._levels(table)
        given = self._positions(table)
        xs = area.left + (locate(area.x, table.categories) if given is None else area.x.map(given))
        picked = highlighted(self.highlight, table.names, type(self).__name__)
        smooth = _choice(self.curve, ("linear", "smooth"), "curve") == "smooth"
        order = sorted(range(len(table.names)), key=lambda index: index in picked)
        layers: list[list[Element]] = [[], [], []]
        for index in order:
            ys = area.top + area.y.map(tops[index])
            shown = np.isfinite(tops[index])
            if self._area:
                floor = area.top + area.y.map(bases[index])
                outline = [(float(a), float(b)) for a, b in
                           (*zip(xs, ys, strict=True), *reversed(list(zip(xs, floor, strict=True))))]
                shape = Path(_smooth_area(outline)) if smooth else Polygon(outline)
                fill = paint(shape, index, "series", picked or None, self.colors, start=start)
                fill.set("fill-opacity", STACKED_AREA_OPACITY if getattr(self, "stacked", False) else AREA_OPACITY)
                layers[0].append(fill)
            layers[1].append(paint(Path(_polyline(xs, ys, shown, smooth=smooth)), index, "line", picked or None, self.colors,
                                   start=start))
            if self.markers:
                layers[2] += _dots(xs[shown], ys[shown], index, picked or None, self.colors, start)
            if self.values:
                marker = dimension("line.marker")
                layers[2] += [text(value_text(float(v), self.format), float(a), float(b) - marker - 4,
                                   "chart.value", "middle")
                              for a, b, v, ok in zip(xs, ys, table.values[index], shown, strict=True) if ok]
        return layers[0] + layers[1] + layers[2]


def _polyline(xs: np.ndarray, ys: np.ndarray, shown: np.ndarray, *, smooth: bool = False) -> str:
    """Path data through the shown points, starting a new run after each gap; curved through them when *smooth*."""
    parts, pen = [], False
    for x, y, ok in zip(xs, ys, shown, strict=True):
        if not ok:
            pen = False
            continue
        parts.append(f"{'L' if pen else 'M'}{x:.2f} {y:.2f}")
        pen = True
    data = " ".join(parts)
    if not smooth or not data:
        return data
    from ...ops.smooth import smooth as smoothed

    return str(smoothed(data))


def _smooth_area(outline: list[tuple[float, float]]) -> str:
    """Path data of an area outline (top run, then the floor back) curved along both runs, square at the ends."""
    from ...ops.smooth import smooth as smoothed

    half = len(outline) // 2
    ends = {0, half - 1, half, len(outline) - 1}
    return str(smoothed(Polygon(outline), keep=lambda corner: corner.index in ends))


def _dots(xs: np.ndarray, ys: np.ndarray, index: int, highlight: set[int] | None, colors: Any,
          start: int) -> list[Element]:
    marker = dimension("line.marker")
    if len(xs) >= BATCH_FROM:
        return [paint(batch.circles(xs, ys, marker), index, "series", highlight, colors, edge=True,
                      start=start)]
    return [paint(Circle(float(x), float(y), marker), index, "series", highlight, colors, edge=True,
                  start=start) for x, y in zip(xs, ys, strict=True)]


@component("charts.area")
class Area(Line):
    """An area chart: lines with the space under them filled, overlapping or stacked.

    Parameters
    ----------
    data : list, dict, numpy array or pandas Series or DataFrame
        The series, as for :class:`Bar`.
    x, labels, width, height, markers, highlight, values, value_scale, format, x_label, y_label, ticks, colors
        As for :class:`Line`.
    stacked : bool, optional
        Stack each series on the ones before it. Defaults to False.

    Examples
    --------
    >>> import svgwriter as svg
    >>> chart = svg.charts.Area({"web": [3, 5, 4], "app": [2, 3, 5]}, stacked=True)
    >>> len(chart.find_all("polygon"))
    2
    """

    stacked: bool = False

    legend_swatch: ClassVar[str] = "square"
    _area: ClassVar[bool] = True

    def _levels(self, table: Table) -> tuple[np.ndarray, np.ndarray, tuple[float, float]]:
        values = np.where(np.isfinite(table.values), table.values, 0.0)
        if self.stacked:
            tops = np.cumsum(values, axis=0)
            bases = tops - values
        else:
            tops, bases = values, np.zeros_like(values)
        low, high = nan_range(np.concatenate([tops.ravel(), bases.ravel()]), include_zero=not self._log)
        if self._log:
            bases = np.full_like(bases, max(low, 1e-12))
        return bases, tops, (low, high)
