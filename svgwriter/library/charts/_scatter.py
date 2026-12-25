"""
Point and bin charts: ``Scatter`` and ``Histogram``, each also a plot layer.
"""

from __future__ import annotations

from typing import Any, ClassVar, Literal

import numpy as np

from ..._internal._component import component
from ..._internal._messages import count
from ..._internal._roles import themed_role
from ...model import batch
from ...model.elements.core import Element
from ...model.elements.shapes import Line as LineShape
from ._charts import bars, value_axes
from ._constants import (
    CHART_HEIGHT,
    CHART_WIDTH,
    SCATTER_OPACITY,
    SCATTER_SIZES,
    TICKS,
    VALUE_ROOM,
)
from ._data import plain, times_of, values_of
from ._parts import ColorBar, label_step
from ._plot import Chart, check_log, nan_range, value_text
from ._plot_area import Axes, PlotArea, locate
from ._scale import seconds
from ._style import dimension, font_size, series_role, text

__all__ = ["Histogram", "Scatter"]


@component("charts.scatter")
class Scatter(Chart):
    """A scatter chart of points, optionally sized and colored by values; many points are one numpy batch.

    Parameters
    ----------
    x, y : list, numpy array or pandas Series
        Point positions.
    size : float or list of float, optional
        Dot diameter, or one value per point scaled to diameters from 4 to 22 by area. Defaults to None (6).
    color : color or list of float, optional
        One color for every dot, or one value per point colored with `colormap`. Defaults to None (the
        theme's first series color).
    width, height : float, optional
        Size of the whole chart. Defaults to 360 by 220.
    colormap : Colormap or str or sequence of color, optional
        The colormap for `color` values: a :class:`~svgwriter.colors.Colormap`, a registered one by name
        (``svg.colors.colormaps.list()`` lists them) or two or more colors. Defaults to "viridis".
    x_scale, y_scale : {"linear", "log"}, optional
        Axis scales. Defaults to ``"linear"``.
    x_label, y_label : str, optional
        Axis titles. Defaults to None.
    x_format, y_format : str, optional
        Tick label formats. Defaults to None.
    ticks : int, optional
        About how many ticks each axis shows. Defaults to 5.
    label_every : int, optional
        Label every n-th category of a category x axis only. Defaults to None (as often as the labels fit).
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
    colormap: Any = "viridis"
    x_scale: Literal["linear", "log"] = "linear"
    y_scale: Literal["linear", "log"] = "linear"
    x_label: str | None = None
    y_label: str | None = None
    x_format: str | None = None
    y_format: str | None = None
    ticks: int = TICKS
    label_every: int | None = None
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
        >>> scatter = svg.charts.Scatter([1, 2], [3, 4], name="trials")
        >>> scatter.series_names()
        ['trials']
        """
        return [self.name or ""]

    def colorbar(self, **options: Any) -> ColorBar:
        """The key of the dot colors: a :class:`ColorBar` of `colormap` over the range of the `color` values.

        Parameters
        ----------
        **options
            Forwarded to :class:`ColorBar` (``direction=``, ``size=``, ``label=``, ``format=``).

        Returns
        -------
        ColorBar
            The bar, a separate component to place with a layout.

        Raises
        ------
        ValueError
            If the dots are not colored by values.

        Examples
        --------
        >>> import svgwriter as svg
        >>> chart = svg.charts.Scatter([1, 2, 3], [3, 1, 2], color=[10, 20, 40], colormap="plasma")
        >>> chart.colorbar().domain
        (10.0, 40.0)
        """
        if self.color is None or isinstance(self.color, str) or np.isscalar(self.color):
            raise ValueError("Scatter has no color values for a color bar; pass one value per point as color=")
        _, _, shown = self._points()
        amounts = values_of(self.color, "Scatter", "color")[shown]
        return ColorBar(self.colormap, domain=(float(np.min(amounts)), float(np.max(amounts))), **options)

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
            raise ValueError(f"Scatter has {count(len(xs), 'x value')} but {count(len(ys), 'y value')}")
        return xs, ys, shown

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        xs, ys, shown = self._points()
        if isinstance(xs, list):
            x = Axes("category", list(dict.fromkeys(xs)), self.x_label, every=label_step(self.label_every))
        elif times_of(self.x) is not None:
            x = Axes("time", nan_range(xs[shown]), self.x_label, nice=False, format=self.x_format, grid=True)
        else:
            if self.x_scale == "log":
                check_log(xs[shown], "Scatter", "x_scale")
            x = value_axes(self.x_scale == "log", *nan_range(xs[shown]), self.x_label, self.x_format, self.ticks, grid=True)
        if self.y_scale == "log":
            check_log(ys[shown], "Scatter", "y_scale")
        return x, value_axes(self.y_scale == "log", *nan_range(ys[shown]), self.y_label, self.y_format, self.ticks)

    def _marks(self, area: PlotArea, start: int) -> list[Element]:
        xs, ys, shown = self._points()
        across = locate(area.x, [x for x, ok in zip(xs, shown, strict=True) if ok]) if isinstance(xs, list) \
            else area.x.map(xs[shown])
        px = area.left + across
        py = area.top + area.y.map(ys[shown])
        diameters: Any = dimension("scatter.size") if self.size is None else self.size
        if not np.isscalar(diameters):
            amounts = values_of(diameters, "Scatter", "size")
            if len(amounts) != len(xs):
                raise ValueError(f"Scatter has {count(len(xs), 'point')} but {count(len(amounts), 'size')}")
            sizes = np.sqrt(np.clip(amounts[shown], 0, None))
            spread = float(sizes.max() - sizes.min()) or 1.0
            low, high = SCATTER_SIZES
            diameters = low + (sizes - sizes.min()) / spread * (high - low)
        fill: Any = None
        if self.color is not None and not isinstance(self.color, str) and not np.isscalar(self.color):
            amounts = values_of(self.color, "Scatter", "color")
            if len(amounts) != len(xs):
                raise ValueError(f"Scatter has {count(len(xs), 'point')} but {count(len(amounts), 'color value')}")
            fill = batch.colormap(self.colormap, amounts[shown])
        elif self.color is not None:
            fill = self.color
        dots = batch.points(px, py, diameters, opacity=SCATTER_OPACITY)
        themed_role(dots, series_role(start))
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
    colors : list of color, optional
        Explicit series colors instead of the theme's. Defaults to None.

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
        >>> histogram = svg.charts.Histogram({"before": [1, 2, 2], "after": [2, 3, 3]})
        >>> histogram.series_names()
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

    def _marks(self, area: PlotArea, start: int) -> list[Element]:
        edges, counts = self._counts()

        marks: list[Element] = []
        left = area.left + area.x.map(edges[:-1]) + 0.5
        right = area.left + area.x.map(edges[1:]) - 0.5
        baseline = area.top + float(area.y.map(0.0))
        for index, found in enumerate(counts):
            tops = area.top + area.y.map(found)
            for mark in bars(left, tops, np.maximum(right - left, 0.5), baseline - tops, index, None, self.colors, 0,
                              start=start):
                if len(counts) > 1:
                    mark.set("fill-opacity", 0.6)
                marks.append(mark)
            if self.values:
                marks += [text(value_text(float(c), self.format), float((a + b) / 2), float(t) - 4, "chart.value",
                               "middle") for a, b, t, c in zip(left, right, tops, found, strict=True) if c]
        marks.append(themed_role(LineShape(area.left, baseline, area.left + area.width, baseline), "chart.axis"))
        return marks
