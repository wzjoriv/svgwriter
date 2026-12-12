"""
The charts with axes: ``Bar``, ``Line``, ``Area``, ``Scatter`` and ``Histogram``, each also a plot layer.
"""

from __future__ import annotations

from typing import Any, ClassVar

import numpy as np

from ..._internal._component import component
from ...model import batch
from ...model.elements.core import Element
from ...model.elements.shapes import Circle, Path, Polygon, Rect
from ...model.elements.shapes import Line as LineShape
from ._constants import (
    AREA_OPACITY,
    BAR_GAP,
    BAR_RADIUS,
    BATCH_FROM,
    CHART_HEIGHT,
    CHART_WIDTH,
    GROUP_GAP,
    LINE_MARKER,
    SCATTER_OPACITY,
    SCATTER_SIZE,
    SCATTER_SIZES,
    STACKED_AREA_OPACITY,
    TICKS,
    VALUE_ROOM,
)
from ._data import Table, plain, series_table, times_of, values_of
from ._frame import Axes, Frame, locate
from ._plot import Chart, nan_range, paint, value_text
from ._scale import BandScale, Scale, seconds
from ._style import font_size, highlighted, role, series_role, text, text_width

__all__ = ["Area", "Bar", "Histogram", "Line", "Scatter"]


def _bars(x: np.ndarray, y: np.ndarray, w: np.ndarray, h: np.ndarray, index: int, highlight: set[int] | None,
          colors: Any, radius: float, *, edge: bool = False, start: int = 0) -> list[Element]:
    """Bars of one series as rects, or as one numpy batch when there are many."""
    if len(x) >= BATCH_FROM:
        marks = batch.rects(x, y, w, h, rx=radius)
        return [paint(marks, index, "series", highlight, colors, edge=edge, start=start)]
    return [paint(Rect(float(a), float(b), float(c), float(d), rx=radius), index, "series", highlight, colors,
                  edge=edge, start=start) for a, b, c, d in zip(x, y, w, h, strict=True)]


def _value_axes(log: bool, low: float, high: float, label: str | None, format: str | None,  # noqa: A002
                ticks: int, grid: bool = True) -> Axes:
    if log:
        positive = [value for value in (low, high) if value > 0]
        if not positive:
            raise ValueError("a log axis needs values above zero")
        low = min(positive) if low <= 0 else low
    return Axes("log" if log else "linear", (low, high), label, format=format, ticks=ticks, grid=grid)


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
    horizontal : bool, optional
        Bars grow rightward from categories down the left side. Defaults to False.
    stacked : bool, optional
        Stack the series in one bar per category rather than side by side. Defaults to False.
    highlight : int, str or list, optional
        Bars to show in the theme's accent colour with the rest greyed: categories (by index or label) for one
        series, series (by index or name) for several. Defaults to None.
    values : bool, optional
        Write each bar's value at its end (each stack's total when stacked). Defaults to False.
    log : bool, optional
        A log value axis. Defaults to False.
    format : str, optional
        Format of tick and value labels: a spec (``",.0f"``) or a template (``"{:.0%}"``). Defaults to None.
    x_label, y_label : str, optional
        Axis titles. Defaults to None.
    ticks : int, optional
        About how many value ticks to show. Defaults to 5.
    colors : list of colour, optional
        Explicit series colours instead of the theme's. Defaults to None.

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
    horizontal: bool = False
    stacked: bool = False
    highlight: Any = None
    values: bool = False
    log: bool = False
    format: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    ticks: int = TICKS
    colors: Any = None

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
        >>> svg.charts.Bar({"a": [1, 2], "b": [3, 4]}).series_names()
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
        low, high = nan_range(table.values, include_zero=not self.log)
        return table, np.zeros_like(finite), finite, low, high

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        table, _, _, low, high = self._levels()
        value = _value_axes(self.log, low, high, self.x_label if self.horizontal else self.y_label, self.format,
                            self.ticks)
        category = Axes("category", table.categories, self.y_label if self.horizontal else self.x_label,
                        gap=BAR_GAP)
        return (value, category) if self.horizontal else (category, value)

    def _room(self) -> tuple[float, float]:
        if not self.values:
            return 0.0, 0.0
        if not self.horizontal:
            return font_size("chart.value") * VALUE_ROOM, 0.0
        _, _, ends, _, _ = self._levels()
        return 0.0, max(text_width(value_text(v, self.format), "chart.value") for v in ends.max(axis=0)) + 6

    def _marks(self, frame: Frame, start: int) -> list[Element]:
        table, starts, ends, _, _ = self._levels()
        values = table.values
        count = len(table.names)
        value_scale, band = (frame.x, frame.y) if self.horizontal else (frame.y, frame.x)
        if not isinstance(band, BandScale):
            raise ValueError("Bar needs a category axis; it can't share a plot with numeric x values")
        if self.log:
            starts = np.full_like(starts, value_scale.low)  # type: ignore[attr-defined]
        centres = locate(band, table.categories)
        slot = band.band if self.stacked else band.band / count
        thickness = slot * (1 - (0 if self.stacked or count == 1 else GROUP_GAP))
        radius = min(BAR_RADIUS, thickness / 4)
        picked = highlighted(self.highlight, table.categories if count == 1 else table.names, "Bar")
        marks: list[Element] = []
        for index in range(count):
            offset = 0.0 if self.stacked else -band.band / 2 + slot * (index + 0.5)
            shown = np.isfinite(values[index]) & (values[index] != 0 if self.stacked else True)
            a = value_scale.map(starts[index][shown])
            b = value_scale.map(ends[index][shown])
            across = centres[shown] + offset - thickness / 2
            if self.horizontal:
                rects = (frame.left + np.minimum(a, b), frame.top + across, np.abs(b - a),
                         np.full(a.shape, thickness))
            else:
                rects = (frame.left + across, frame.top + np.minimum(a, b), np.full(a.shape, thickness),
                         np.abs(b - a))
            if count == 1 and picked:
                for state in (False, True):
                    chosen = np.array([(position in picked) == state for position in np.flatnonzero(shown)], bool)
                    if chosen.any():
                        x, y, w, h = (part[chosen] for part in rects)
                        marks += _bars(x, y, w, h, 0 if state else 1, {0}, self.colors, radius)
            else:
                marks += _bars(*rects, index, picked or None, self.colors, radius, edge=self.stacked, start=start)
        zero = float(value_scale.map(0.0 if not self.log else value_scale.low))  # type: ignore[attr-defined]
        if self.horizontal:
            marks.append(role(LineShape(frame.left + zero, frame.top, frame.left + zero, frame.top + frame.height),
                              "chart.axis"))
        else:
            marks.append(role(LineShape(frame.left, frame.top + zero, frame.left + frame.width, frame.top + zero),
                              "chart.axis"))
        if self.values:
            marks += self._value_labels(table, frame, value_scale, centres, starts, ends, slot, count)
        return marks

    def _value_labels(self, table: Table, frame: Frame, scale: Scale, centres: np.ndarray, starts: np.ndarray,
                      ends: np.ndarray, slot: float, count: int) -> list[Element]:
        size = font_size("chart.value")
        if self.stacked:
            totals = np.nansum(table.values, axis=0)
            spots = [(float(centres[i]), float(max(ends[:, i].max(), 0) if totals[i] >= 0 else ends[:, i].min()),
                      float(totals[i])) for i in range(len(centres))]
        else:
            spots = [(float(centres[i] - (count * slot) / 2 + slot * (s + 0.5)), float(ends[s, i]),
                      float(table.values[s, i])) for s in range(count) for i in range(len(centres))
                     if np.isfinite(table.values[s, i])]
        labels: list[Element] = []
        for across, end, value in spots:
            words = value_text(value, self.format)
            at = float(scale.map(end))
            if self.horizontal:
                x = frame.left + at + (4 if value >= 0 else -4)
                labels.append(text(words, x, frame.top + across, "chart.value", "start" if value >= 0 else "end",
                                   middle=True))
            else:
                y = frame.top + at + (-4 if value >= 0 else size + 2)
                labels.append(text(words, frame.left + across, y, "chart.value", "middle"))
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
    highlight : int, str or list, optional
        Series to draw in the accent colour, the rest greyed. Defaults to None.
    values : bool, optional
        Write each point's value above it. Defaults to False.
    log : bool, optional
        A log value axis. Defaults to False.
    format : str, optional
        Format of value ticks and labels. Defaults to None.
    x_label, y_label : str, optional
        Axis titles. Defaults to None.
    ticks : int, optional
        About how many value ticks to show. Defaults to 5.
    colors : list of colour, optional
        Explicit series colours instead of the theme's. Defaults to None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> chart = svg.charts.Line({"north": [3, 5, 4], "south": [2, 4, 6]}, labels=["Jan", "Feb", "Mar"], markers=True)
    >>> len(chart.find_all("path"))
    2
    """

    data: Any
    x: Any = None
    labels: Any = None
    width: float = CHART_WIDTH
    height: float = CHART_HEIGHT
    markers: bool = False
    highlight: Any = None
    values: bool = False
    log: bool = False
    format: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    ticks: int = TICKS
    colors: Any = None

    legend_swatch: ClassVar[str] = "line"
    _area: ClassVar[bool] = False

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
        >>> svg.charts.Line([[1, 2], [3, 4]]).series_names()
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
                             f"{len(xs)} x positions")
        return xs

    def _levels(self, table: Table) -> tuple[np.ndarray, np.ndarray, tuple[float, float]]:
        """Each series' baseline and top, and the value range to show."""
        values = table.values
        return np.zeros_like(values), values, nan_range(values)

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        table = self._table()
        xs = self._positions(table)
        x = (Axes("category", table.categories, self.x_label) if xs is None
             else Axes("time" if times_of(self.x) is not None else "linear", (float(np.nanmin(xs)),
                       float(np.nanmax(xs))), self.x_label, nice=False))
        _, _, (low, high) = self._levels(table)
        return x, _value_axes(self.log, low, high, self.y_label, self.format, self.ticks)

    def _room(self) -> tuple[float, float]:
        return (font_size("chart.value") * VALUE_ROOM if self.values else 0.0), 0.0

    def _marks(self, frame: Frame, start: int) -> list[Element]:
        table = self._table()
        bases, tops, _ = self._levels(table)
        given = self._positions(table)
        xs = frame.left + (locate(frame.x, table.categories) if given is None else frame.x.map(given))
        picked = highlighted(self.highlight, table.names, type(self).__name__)
        order = sorted(range(len(table.names)), key=lambda index: index in picked)
        layers: list[list[Element]] = [[], [], []]
        for index in order:
            ys = frame.top + frame.y.map(tops[index])
            shown = np.isfinite(tops[index])
            if self._area:
                floor = frame.top + frame.y.map(bases[index])
                outline = [*zip(xs, ys, strict=True), *reversed(list(zip(xs, floor, strict=True)))]
                fill = paint(Polygon([(float(a), float(b)) for a, b in outline]), index, "series", picked or None,
                             self.colors, start=start)
                fill.set("fill-opacity", STACKED_AREA_OPACITY if getattr(self, "stacked", False) else AREA_OPACITY)
                layers[0].append(fill)
            layers[1].append(paint(Path(_polyline(xs, ys, shown)), index, "line", picked or None, self.colors,
                                   start=start))
            if self.markers:
                layers[2] += _dots(xs[shown], ys[shown], index, picked or None, self.colors, start)
            if self.values:
                layers[2] += [text(value_text(float(v), self.format), float(a), float(b) - LINE_MARKER - 4,
                                   "chart.value", "middle")
                              for a, b, v, ok in zip(xs, ys, table.values[index], shown, strict=True) if ok]
        return layers[0] + layers[1] + layers[2]


def _polyline(xs: np.ndarray, ys: np.ndarray, shown: np.ndarray) -> str:
    """Path data through the shown points, starting a new run after each gap."""
    parts, pen = [], False
    for x, y, ok in zip(xs, ys, shown, strict=True):
        if not ok:
            pen = False
            continue
        parts.append(f"{'L' if pen else 'M'}{x:.2f} {y:.2f}")
        pen = True
    return " ".join(parts)


def _dots(xs: np.ndarray, ys: np.ndarray, index: int, highlight: set[int] | None, colors: Any,
          start: int) -> list[Element]:
    if len(xs) >= BATCH_FROM:
        return [paint(batch.circles(xs, ys, LINE_MARKER), index, "series", highlight, colors, edge=True,
                      start=start)]
    return [paint(Circle(float(x), float(y), LINE_MARKER), index, "series", highlight, colors, edge=True,
                  start=start) for x, y in zip(xs, ys, strict=True)]


@component("charts.area")
class Area(Line):
    """An area chart: lines with the space under them filled, overlapping or stacked.

    Parameters
    ----------
    data : list, dict, numpy array or pandas Series or DataFrame
        The series, as for :class:`Bar`.
    x, labels, width, height, markers, highlight, values, log, format, x_label, y_label, ticks, colors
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
        low, high = nan_range(np.concatenate([tops.ravel(), bases.ravel()]), include_zero=not self.log)
        if self.log:
            bases = np.full_like(bases, max(low, 1e-12))
        return bases, tops, (low, high)


@component("charts.scatter")
class Scatter(Chart):
    """A scatter chart of points, optionally sized and coloured by values; many points are one numpy batch.

    Parameters
    ----------
    x, y : list, numpy array or pandas Series
        Point positions.
    size : float or list of float, optional
        Dot diameter, or one value per point scaled to diameters from 4 to 22 by area. Defaults to None (6).
    color : colour or list of float, optional
        One colour for every dot, or one value per point coloured with `colormap`. Defaults to None (the
        theme's first series colour).
    width, height : float, optional
        Size of the whole chart. Defaults to 360 by 220.
    colormap : str, optional
        Colour map for `color` values (``svg.batch.colormaps()`` lists them). Defaults to "viridis".
    log_x, log_y : bool, optional
        Log axes. Defaults to False.
    x_label, y_label : str, optional
        Axis titles. Defaults to None.
    x_format, y_format : str, optional
        Tick label formats. Defaults to None.
    ticks : int, optional
        About how many ticks each axis shows. Defaults to 5.
    name : str, optional
        Series name for a legend. Defaults to None.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> rng = np.random.default_rng(1)
    >>> chart = svg.charts.Scatter(rng.normal(size=500), rng.normal(size=500), color=rng.random(500))
    >>> len(chart.parts.series[0])   # one batch of dots
    500
    """

    x: Any
    y: Any
    size: Any = None
    color: Any = None
    width: float = CHART_WIDTH
    height: float = CHART_HEIGHT
    colormap: str = "viridis"
    log_x: bool = False
    log_y: bool = False
    x_label: str | None = None
    y_label: str | None = None
    x_format: str | None = None
    y_format: str | None = None
    ticks: int = TICKS
    name: str | None = None

    legend_swatch: ClassVar[str] = "dot"

    def series_names(self) -> list[str]:
        """The series name, as a one-item list.

        Returns
        -------
        list of str
            ``[name]``, or ``[""]`` without one.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.charts.Scatter([1, 2], [3, 4], name="trials").series_names()
        ['trials']
        """
        return [self.name or ""]

    def _points(self) -> tuple[Any, np.ndarray, np.ndarray]:
        """The x values (category labels or numbers), the y values, and which points are drawn."""
        ys = values_of(self.y, "Scatter", "y")
        if isinstance(self.x, (list, tuple)) and any(isinstance(value, str) for value in self.x):
            xs: Any = [str(value) for value in self.x]
            shown = np.isfinite(ys)
        else:
            times = times_of(self.x)
            xs = seconds(times) if times is not None else values_of(self.x, "Scatter", "x")
            shown = np.isfinite(xs) & np.isfinite(ys)
        if len(xs) != len(ys):
            raise ValueError(f"Scatter has {len(xs)} x values but {len(ys)} y values")
        return xs, ys, shown

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        xs, ys, shown = self._points()
        if isinstance(xs, list):
            x = Axes("category", list(dict.fromkeys(xs)), self.x_label)
        elif times_of(self.x) is not None:
            x = Axes("time", nan_range(xs[shown]), self.x_label, nice=False, format=self.x_format, grid=True)
        else:
            x = _value_axes(self.log_x, *nan_range(xs[shown]), self.x_label, self.x_format, self.ticks, grid=True)
        return x, _value_axes(self.log_y, *nan_range(ys[shown]), self.y_label, self.y_format, self.ticks)

    def _marks(self, frame: Frame, start: int) -> list[Element]:
        xs, ys, shown = self._points()
        across = locate(frame.x, [x for x, ok in zip(xs, shown, strict=True) if ok]) if isinstance(xs, list) \
            else frame.x.map(xs[shown])
        px = frame.left + across
        py = frame.top + frame.y.map(ys[shown])
        diameters: Any = SCATTER_SIZE if self.size is None else self.size
        if not np.isscalar(diameters):
            amounts = values_of(diameters, "Scatter", "size")
            if len(amounts) != len(xs):
                raise ValueError(f"Scatter has {len(xs)} points but {len(amounts)} sizes")
            area = np.sqrt(np.clip(amounts[shown], 0, None))
            spread = float(area.max() - area.min()) or 1.0
            low, high = SCATTER_SIZES
            diameters = low + (area - area.min()) / spread * (high - low)
        fill: Any = None
        if self.color is not None and not isinstance(self.color, str) and not np.isscalar(self.color):
            amounts = values_of(self.color, "Scatter", "color")
            if len(amounts) != len(xs):
                raise ValueError(f"Scatter has {len(xs)} points but {len(amounts)} colour values")
            fill = batch.colormap(self.colormap, amounts[shown])
        elif self.color is not None:
            fill = self.color
        dots = batch.points(px, py, diameters, opacity=SCATTER_OPACITY)
        role(dots, series_role(start))
        if fill is not None:
            dots.set(fill=fill)
        return [dots]


@component("charts.histogram")
class Histogram(Chart):
    """A histogram: counts of values in equal bins, as touching bars on a numeric axis.

    Parameters
    ----------
    data : list, numpy array, pandas Series or dict of them
        The values; a dict draws one translucent histogram per series over shared bins.
    bins : int or list of float, optional
        Number of equal bins, or the bin edges. Defaults to 10.
    width, height : float, optional
        Size of the whole chart. Defaults to 360 by 220.
    density : bool, optional
        Show each bin's share of its series rather than counts. Defaults to False.
    values : bool, optional
        Write each bin's count above it. Defaults to False.
    format : str, optional
        Format of the count ticks and labels. Defaults to None.
    x_label, y_label : str, optional
        Axis titles. Defaults to None.
    ticks : int, optional
        About how many ticks each axis shows. Defaults to 5.
    colors : list of colour, optional
        Explicit series colours instead of the theme's. Defaults to None.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> chart = svg.charts.Histogram(np.random.default_rng(2).normal(size=1000), bins=12)
    >>> len(chart.find_all("rect"))
    12
    """

    data: Any
    bins: Any = 10
    width: float = CHART_WIDTH
    height: float = CHART_HEIGHT
    density: bool = False
    values: bool = False
    format: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    ticks: int = TICKS
    colors: Any = None

    def _series(self) -> dict[str, np.ndarray]:
        data, _ = plain(self.data)
        if isinstance(data, dict):
            if not data:
                values_of(None, "Histogram")
            return {str(name): values_of(values, "Histogram") for name, values in data.items()}
        return {"": values_of(data, "Histogram")}

    def series_names(self) -> list[str]:
        """The series names, in order.

        Returns
        -------
        list of str
            The names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.charts.Histogram({"before": [1, 2, 2], "after": [2, 3, 3]}).series_names()
        ['before', 'after']
        """
        return list(self._series())

    def _counts(self) -> tuple[np.ndarray, list[np.ndarray]]:
        """The bin edges and each series' count (or share) per bin."""
        series = self._series()
        everything = np.concatenate(list(series.values()))
        everything = everything[np.isfinite(everything)]
        if not everything.size:
            raise ValueError("Histogram has no finite values to draw")
        edges = np.histogram_bin_edges(everything, bins=self.bins if np.isscalar(self.bins) else
                                       np.asarray(self.bins, dtype=float))
        counts = []
        for values in series.values():
            found, _ = np.histogram(values[np.isfinite(values)], bins=edges)
            counts.append(found / max(found.sum(), 1) if self.density else found.astype(float))
        return edges, counts

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        edges, counts = self._counts()
        top = max(float(c.max()) for c in counts) or 1.0
        return (Axes("linear", (float(edges[0]), float(edges[-1])), self.x_label, nice=False, ticks=self.ticks),
                Axes("linear", (0.0, top), self.y_label, format=self.format, ticks=self.ticks, grid=True))

    def _room(self) -> tuple[float, float]:
        return (font_size("chart.value") * VALUE_ROOM if self.values else 0.0), 0.0

    def _marks(self, frame: Frame, start: int) -> list[Element]:
        edges, counts = self._counts()

        marks: list[Element] = []
        left = frame.left + frame.x.map(edges[:-1]) + 0.5
        right = frame.left + frame.x.map(edges[1:]) - 0.5
        baseline = frame.top + float(frame.y.map(0.0))
        for index, found in enumerate(counts):
            tops = frame.top + frame.y.map(found)
            for mark in _bars(left, tops, np.maximum(right - left, 0.5), baseline - tops, index, None, self.colors, 0,
                              start=start):
                if len(counts) > 1:
                    mark.set("fill-opacity", 0.6)
                marks.append(mark)
            if self.values:
                marks += [text(value_text(float(c), self.format), float((a + b) / 2), float(t) - 4, "chart.value",
                               "middle") for a, b, t, c in zip(left, right, tops, found, strict=True) if c]
        marks.append(role(LineShape(frame.left, baseline, frame.left + frame.width, baseline), "chart.axis"))
        return marks
