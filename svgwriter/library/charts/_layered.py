"""
``Plot``: layers (charts with axes and annotations) on shared axes with an optional right axis; ``share``.
"""

from __future__ import annotations

import inspect
import weakref
from typing import TYPE_CHECKING, Any, Literal

from ..._internal._component import component
from ..._internal._messages import count
from ...model.elements.core import Element
from ...model.elements.structure import Group
from ._constants import CHART_HEIGHT, CHART_WIDTH, HELD, PLOT
from ._parts import Legend, label_step
from ._plot import Chart, PlotLayer
from ._plot_area import Axes, PlotArea, merge_axes
from ._style import highlighted

__all__ = ["Plot", "share"]


@component("charts.plot")
class Plot(Chart):
    """Several layers on shared axes: lines over bars, dots over a fitted line, reference lines and notes.

    Each layer is a chart with axes (:class:`Bar`, :class:`Line`, :class:`Area`, :class:`Scatter`,
    :class:`Histogram`) or an annotation (:class:`Rule`, :class:`Band`, :class:`Note`). The plot takes the
    union of their values on each axis, draws one pair of axes and every layer on it in order, and gives the
    series of later layers the next theme colors. A layer's own size is not used; its axis titles and formats
    are, unless the plot sets them.

    Parameters
    ----------
    *layers : PlotLayer
        The layers, bottom first. Also accepted as ``layers=[...]``.
    width, height : float, optional
        Size of the whole plot, labels included. Defaults to 360 by 220.
    right : PlotLayer, int or list of them, optional
        Layers (or their positions) drawn against a second value axis on the right. Defaults to None.
    x_label, y_label, right_label : str, optional
        Axis titles. Defaults to None (the first title among the layers).
    x_range, y_range, right_range : tuple of float or list of str, optional
        ``(low, high)`` of a value axis, or the categories of a category axis in order, kept as given.
        Defaults to None (every layer's values, rounded out, or their categories in first-seen order).
    x_scale, y_scale : {"linear", "log"}, optional
        Axis scales; a layer with ``value_scale="log"`` also makes its axis log. Defaults to ``"linear"``.
    x_format, y_format, right_format : str, optional
        Tick label formats. Defaults to None (the first format among the layers).
    ticks : int, optional
        About how many ticks each value axis shows. Defaults to None (the first layer's).
    label_every : int, optional
        Label every n-th category of the category axis only. Defaults to None (the first layer's, else as often
        as the labels fit without overlapping).

    Examples
    --------
    >>> import svgwriter as svg
    >>> months = ["Jan", "Feb", "Mar", "Apr"]
    >>> plot = svg.charts.Plot(svg.charts.Bar({"orders": [4, 7, 5, 8]}, labels=months),
    ...                        svg.charts.Line({"target": [5, 6, 6, 7]}, labels=months, markers=True))
    >>> plot.series_names()
    ['orders', 'target']
    >>> sorted(plot.parts)
    ['series', 'x_axis', 'y_axis']
    >>> plot.parts.series[1] is plot.layers[1]   # the layers are its children
    True
    """

    layers: Any = ()
    width: float = CHART_WIDTH
    height: float = CHART_HEIGHT
    right: Any = None
    x_label: str | None = None
    y_label: str | None = None
    right_label: str | None = None
    x_range: Any = None
    y_range: Any = None
    right_range: Any = None
    x_scale: Literal["linear", "log"] = "linear"
    y_scale: Literal["linear", "log"] = "linear"
    x_format: str | None = None
    y_format: str | None = None
    right_format: str | None = None
    ticks: int | None = None
    label_every: int | None = None

    if TYPE_CHECKING:
        def __init__(self, *layers: PlotLayer, width: float = CHART_WIDTH, height: float = CHART_HEIGHT,
                     right: Any = None, x_label: str | None = None, y_label: str | None = None,
                     right_label: str | None = None, x_range: Any = None, y_range: Any = None,
                     right_range: Any = None, x_scale: Literal["linear", "log"] = "linear",
                     y_scale: Literal["linear", "log"] = "linear", x_format: str | None = None,
                     y_format: str | None = None, right_format: str | None = None, ticks: int | None = None,
                     label_every: int | None = None, **kwargs: Any) -> None: ...

    def _layers(self) -> list[PlotLayer]:
        layers = list(self.layers)
        if not layers:
            raise ValueError("Plot has no layers to draw: pass charts such as svg.charts.Line(...)")
        for layer in layers:
            if not isinstance(layer, PlotLayer) or isinstance(layer, Plot) or not getattr(layer, "plotted", True):
                raise TypeError(f"Plot layers are charts with axes or annotations, got {type(layer).__name__}")
        return layers

    def _on_right(self) -> set[int]:
        """Positions of the layers drawn against the right axis."""
        layers = list(self.layers)
        picks = self.right if isinstance(self.right, (list, tuple)) else [] if self.right is None else [self.right]
        found = set()
        for pick in picks:
            if isinstance(pick, int) and not isinstance(pick, bool):
                if not -len(layers) <= pick < len(layers):
                    raise ValueError(f"Plot right={pick} is out of range for {count(len(layers), 'layer')}")
                found.add(pick % len(layers))
            else:
                index = next((i for i, layer in enumerate(layers) if layer is pick), None)
                if index is None:
                    raise ValueError("Plot right= names a layer that is not one of its layers")
                found.add(index)
        return found

    def _merged(self) -> tuple[Axes, Axes, Axes | None]:
        layers = self._layers()
        right = self._on_right()
        wanted = [layer._axes() for layer in layers]
        x = merge_axes([w[0] for w in wanted], "x", label=self.x_label, log=self.x_scale == "log", format=self.x_format,
                       ticks=self.ticks, domain=self.x_range, every=label_step(self.label_every))
        y = merge_axes([w[1] for i, w in enumerate(wanted) if i not in right], "y", label=self.y_label,
                       log=self.y_scale == "log", format=self.y_format, ticks=self.ticks, domain=self.y_range,
                       every=label_step(self.label_every))
        side = merge_axes([w[1] for i, w in enumerate(wanted) if i in right], "right", label=self.right_label,
                          format=self.right_format, ticks=self.ticks, domain=self.right_range)
        if x is None or y is None:
            raise ValueError("Plot needs at least one layer with values on each axis, such as a Line or Bar")
        return x, y, side

    def series_names(self) -> list[str]:
        """Every layer's series names, in drawing order.

        Returns
        -------
        list of str
            The names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> plot = svg.charts.Plot(svg.charts.Scatter([1, 2], [3, 4], name="trials"),
        ...                        svg.charts.Line({"fit": [3, 4]}, x=[1, 2]))
        >>> plot.series_names()
        ['trials', 'fit']
        """
        return [name for layer in self._layers() for name in layer.series_names()]

    def legend(self, *, direction: str = "vertical", swatch: str | None = None) -> Legend:
        """A legend of every named series, each with its layer's swatch, color and highlight.

        Parameters
        ----------
        direction : {"vertical", "horizontal"}, optional
            Entries in a column or a row. Defaults to "vertical".
        swatch : {"square", "line", "dot"}, optional
            One swatch shape for every entry. Defaults to None (each layer's own).

        Returns
        -------
        Legend
            The legend, a separate component to place with a layout.

        Raises
        ------
        ValueError
            If no series has a name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> plot = svg.charts.Plot(svg.charts.Scatter([1, 2], [3, 4], name="trials"),
        ...                        svg.charts.Line({"fit": [3, 4]}, x=[1, 2]))
        >>> legend = plot.legend()
        >>> legend.swatch, legend.series
        (['dot', 'line'], [0, 1])
        """
        names: list[str] = []
        shapes: list[str] = []
        slots: list[int] = []
        picked: list[int] = []
        among: list[int] = []
        start = 0
        for layer in self._layers():
            own = layer.series_names()
            chosen = highlighted(getattr(layer, "highlight", None), own, type(layer).__name__) \
                if layer._series_highlight() else set()
            for offset, name in enumerate(own):
                if name:
                    if chosen:
                        among.append(len(names))
                        if offset in chosen:
                            picked.append(len(names))
                    names.append(name)
                    shapes.append(swatch or layer.legend_swatch)
                    slots.append(start + offset)
            start += len(own)
        if not names:
            raise ValueError("Plot has no named series; name them ({'name': values} or name=...) for a legend")
        return Legend(names, swatch=shapes, direction=direction, series=slots, highlight=picked or None,
                      highlight_among=among if picked and len(among) < len(names) else None)

    def draw(self) -> list[Element]:
        """Both axes (and the right one), then every layer holding its marks on them.

        Returns
        -------
        list of Element
            The axes and the layers.

        Examples
        --------
        >>> import svgwriter as svg
        >>> plot = svg.charts.Plot(svg.charts.Line([1, 3, 2]), svg.charts.Line([2, 2, 1]))
        >>> len(plot.draw())   # 3 axes slots, 2 layers
        5
        """
        layers = self._layers()
        right = self._on_right()
        x, y, side = self._merged()
        rooms = [layer._room() for layer in layers]
        area = PlotArea.fit(float(self.width), float(self.height), x, y, right=side,
                          top=max(room[0] for room in rooms), room=max(room[1] for room in rooms))
        drawn = area.axes(x, y, side)
        if side is None:
            drawn.append(Group())
        start = 0
        for index, layer in enumerate(layers):
            layer._place(self, area.on_right() if index in right else area, start)
            drawn.append(layer)
            start += len(layer.series_names())
        fields = vars(self)
        for old in fields.get(HELD, ()):
            if not any(old is layer for layer in layers) and old.__dict__.get(PLOT, lambda: None)() is self:
                old._release()
        fields[HELD] = layers
        return drawn

    def _duplicate(self) -> Element:
        """A copy whose layers are the copied children, held by the copy."""
        copy = super()._duplicate()
        placed = {id(old): new for old, new in zip(self.iter(), copy.iter(), strict=True)}
        layers = [placed.get(id(layer)) or layer.clone() for layer in self.layers]
        for layer in layers:
            layer.__dict__[PLOT] = weakref.ref(copy)
        copy.__dict__.update(layers=layers, **{HELD: layers})
        return copy

    def _name_parts(self, drawn: list[Element]) -> dict[str, Element]:
        """``x_axis``, ``y_axis``, ``right_axis`` (with a right axis) and ``series``, holding the layers."""
        x_axis, y_axis, right_axis, *layers = drawn
        parts = {"x_axis": x_axis, "y_axis": y_axis, "series": Group(*layers)}
        if len(right_axis):
            parts["right_axis"] = right_axis
        return parts


_generated = Plot.__init__


def _plot_init(self: Plot, *layers: PlotLayer, **kwargs: Any) -> None:
    if layers:
        if "layers" in kwargs:
            raise TypeError("Plot got layers both by position and as layers=")
        kwargs["layers"] = list(layers)
    elif "layers" in kwargs:
        kwargs["layers"] = list(kwargs["layers"])
    given = kwargs.get("layers", [])
    if kwargs.get("right") is not None:
        picks = kwargs["right"] if isinstance(kwargs["right"], (list, tuple)) else [kwargs["right"]]
        kwargs["right"] = [next((i for i, layer in enumerate(given) if layer is pick), pick)
                           if isinstance(pick, Element) else pick for pick in picks]
    _generated(self, **kwargs)


_plot_init.__signature__ = inspect.Signature([  # type: ignore[attr-defined]
    inspect.Parameter("layers", inspect.Parameter.VAR_POSITIONAL),
    *(parameter.replace(kind=inspect.Parameter.KEYWORD_ONLY)
      for name, parameter in inspect.signature(Plot).parameters.items() if name not in ("layers", "kwargs")),
    inspect.Parameter("kwargs", inspect.Parameter.VAR_KEYWORD)])
_plot_init.__qualname__ = "Plot.__init__"
_plot_init.__doc__ = _generated.__doc__
type.__setattr__(Plot, "__init__", _plot_init)
type.__setattr__(Plot, "__signature__", _plot_init.__signature__)


def share(*charts: Chart, x: bool = True, y: bool = True) -> list[Plot]:
    """Plots of *charts* on the same axes, for small multiples laid out with a grid or stack.

    Each chart becomes a :class:`Plot` (a plot stays one, with its options) of copies of its layers. A shared
    value axis spans every chart's values, rounded out to ticks; a shared category axis shows every chart's
    categories, in first-seen order, so the same category sits in the same place on every panel.

    Parameters
    ----------
    *charts : Chart
        Charts with axes, or plots.
    x, y : bool, optional
        Share the x axis, the y axis (and the right axis). Defaults to True.

    Returns
    -------
    list of Plot
        New plots, in the same order; the charts are left as they are.

    Examples
    --------
    >>> import svgwriter as svg
    >>> panels = svg.charts.share(svg.charts.Line([1, 2, 3]), svg.charts.Line([10, 40, 20]), x=False)
    >>> [panel.y_range for panel in panels]
    [(0.0, 40.0), (0.0, 40.0)]
    >>> bars = svg.charts.share(svg.charts.Bar([1, 2], labels=["a", "b"]), svg.charts.Bar([3], labels=["c"]))
    >>> bars[1].x_range
    ['a', 'b', 'c']
    >>> grid = svg.Grid(*panels, columns=2, gap=12)
    """
    plots = [_copied(chart) for chart in charts]
    if not plots:
        return []
    merged = [plot._merged() for plot in plots]
    ranges: dict[str, Any] = {}
    for name, position, wanted in (("x_range", 0, x), ("y_range", 1, y), ("right_range", 2, y)):
        axes = [axes[position] for axes in merged]
        if not wanted or any(item is None for item in axes):
            continue
        joined = merge_axes(axes, name)
        assert joined is not None
        if joined.scale == "category":
            ranges[name] = list(joined.domain)
            continue
        scale = joined.build(0.0, 1.0)
        ranges[name] = (float(scale.low), float(scale.high))  # type: ignore[attr-defined]
    return [Plot(**{**plot.to_params(), **ranges}) if ranges else plot for plot in plots]


def _copied(chart: Chart) -> Plot:
    """A new plot of copies of *chart*'s layers (*chart* itself when it is one), with its options."""
    if not isinstance(chart, Plot):
        return Plot(_rebuilt(chart), width=chart.width, height=chart.height)
    params = chart.to_params()
    return Plot(**{**params, "layers": [_rebuilt(layer) for layer in chart.layers]})


def _rebuilt(layer: PlotLayer) -> PlotLayer:
    """A layer made again from its parameters, on its own."""
    return type(layer)(**layer.to_params())
