"""
The base classes of charts: ``PlotLayer`` (what a plot draws from: axes wanted and marks) and ``Chart``.
"""

from __future__ import annotations

import weakref
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, ClassVar, cast

import numpy as np

from ..._internal._component_behavior import redraw
from ..._internal._roles import themed_role
from ...model.elements.core import Element
from ...model.elements.structure import Group
from ...model.pathdata import BBox
from ._constants import PLACED, PLOT
from ._data import is_pandas, plain, times_of, values_of
from ._parts import Legend
from ._plot_area import Axes, PlotArea
from ._scale import check_format
from ._style import box, series_role

if TYPE_CHECKING:
    from ...model.color import Color

__all__ = ["Chart", "PlotLayer", "check_log", "nan_range", "paint", "value_text"]

TIMED = ("x", "y")
"""Parameters that may hold datetimes, kept as numpy ``datetime64`` arrays so files save them."""


def value_text(value: float, format: str | None = None) -> str:  # noqa: A002
    """A value label: *format* when given, else the number with at most two decimals (``12.5k`` for big ones).

    Examples
    --------
    >>> value_text(12500), value_text(3.14159), value_text(0.5, "{:.0%}")
    ('12.5k', '3.14', '50%')
    """
    if format is not None:
        return format.format(value) if "{" in format else builtin_format(value, format)
    for limit, unit, suffix in ((1e9, 1e9, "B"), (1e6, 1e6, "M"), (1e4, 1e3, "k")):
        if abs(value) >= limit:
            return f"{value / unit:,.1f}".rstrip("0").rstrip(".") + suffix
    return f"{value:,.2f}".rstrip("0").rstrip(".")


builtin_format = format


def paint(element: Element, index: int, kind: str, highlight: set[int] | None, colors: Sequence[Any] | None,
          *, edge: bool = False, start: int = 0) -> Element:
    """Give series *index* its theme role (color slot ``start + index``), or its color from *colors* when given."""
    themed_role(element, series_role(index, kind, highlight) if highlight else series_role(start + index, kind))
    if edge:
        themed_role(element, "chart.edge")
    if colors:
        color: Color | Any = colors[index % len(colors)]
        element.set("stroke" if kind == "line" else "fill", color)
    return element


class PlotLayer(Group):
    """What a plot draws from: the axes a layer wants and its marks on a fitted area.

    Charts with axes and annotations are layers; :class:`~svgwriter.charts.Plot` merges the axes of its
    layers and draws each on the shared area.

    Examples
    --------
    >>> import svgwriter as svg
    >>> line = svg.charts.Line([1, 2])
    >>> isinstance(line, svg.charts.PlotLayer)
    True
    """

    parameters: ClassVar[tuple[str, ...]] = ()
    """The parameter names, in constructor order."""
    defaults: ClassVar[dict[str, Any]] = {}
    """The default value of each optional parameter."""

    legend_swatch: ClassVar[str] = "square"
    """The legend swatch matching the layer's marks."""

    def redraw(self) -> None:
        """Draw again from the parameters, keeping pandas values as plain lists and datetimes as numpy times first.

        Examples
        --------
        >>> import svgwriter as svg
        >>> chart = svg.charts.Bar([3, 1, 2])
        >>> chart.clear()
        >>> chart.redraw()
        >>> len(chart) > 0
        True
        """
        fields = cast("dict[str, Any]", self.__dict__)
        for name in type(self).parameters:
            value = fields.get(name)
            if name.endswith("format"):
                check_format(type(self).__name__, name, value)
            times = times_of(value) if name in TIMED else None
            if times is not None and not (isinstance(value, np.ndarray) and value.dtype == times.dtype):
                fields[name] = times
            elif is_pandas(value) or (name == "data" and isinstance(value, dict)
                                      and any(is_pandas(item) for item in value.values())):
                fields[name] = self._absorb(name, value)
        plot = None if PLACED in fields else self.plot
        if plot is not None:
            plot.redraw()
            return
        redraw(self)

    @property
    def plot(self) -> PlotLayer | None:
        """The :class:`~svgwriter.charts.Plot` drawing this layer, or None for a layer on its own.

        A layer in a plot is a child of it and holds only its marks on the plot's axes; changing it
        (``line.data = new``) draws the whole plot again.

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.charts.Line([1, 3, 2])
        >>> plot = svg.charts.Plot(line, svg.charts.Rule(y=2))
        >>> line.plot is plot, svg.charts.Line([1]).plot
        (True, None)
        """
        ref = cast("dict[str, Any]", self.__dict__).get(PLOT)
        plot = ref() if ref is not None else None
        if plot is None or not any(layer is self for layer in plot.layers):
            return None
        return cast("PlotLayer", plot)

    def _place(self, plot: PlotLayer, area: PlotArea, start: int) -> None:
        """Join *plot* and draw only the marks on its *area*, the first series in color slot *start*."""
        fields = cast("dict[str, Any]", self.__dict__)
        fields[PLOT] = weakref.ref(plot)
        fields[PLACED] = (area, start)
        try:
            self.redraw()
        finally:
            del fields[PLACED]

    def _release(self) -> None:
        """Leave the plot that held the layer and draw it on its own again."""
        cast("dict[str, Any]", self.__dict__).pop(PLOT, None)
        if self.parent is not None:
            self.parent.remove(self)
        self.redraw()

    def _placed(self) -> list[Element] | None:
        """The marks on the plot's area while a plot draws the layer, else None."""
        placed = cast("dict[str, Any]", self.__dict__).get(PLACED)
        return None if placed is None else self._marks(*placed)

    def _absorb(self, name: str, value: Any) -> Any:
        """A pandas value as plain data; the data's index becomes the labels."""
        if name == "data":
            data, index = plain(value)
            if index is not None and "labels" in type(self).parameters:
                cast("dict[str, Any]", self.__dict__)["labels"] = index
            return data
        return values_of(value, type(self).__name__, name).tolist()

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        """The x and y axes the layer's values want (None for an axis it leaves to others)."""
        raise NotImplementedError

    def _room(self) -> tuple[float, float]:
        """Space the marks need above and right of the plot area (value labels)."""
        return 0.0, 0.0

    def _marks(self, area: PlotArea, start: int) -> list[Element]:
        """The marks on *area*, the first series in color slot *start*."""
        raise NotImplementedError

    def series_names(self) -> list[str]:
        """The names a legend shows for this layer, in series order.

        Returns
        -------
        list of str
            The names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.charts.Line({"north": [1, 2], "south": [2, 1]})
        >>> line.series_names()
        ['north', 'south']
        """
        raise NotImplementedError

    def _series_highlight(self) -> bool:
        """Whether ``highlight`` picks series (rather than categories of one series)."""
        return True


class Chart(PlotLayer):
    """What every chart shares: a plain size for layouts, pandas input and a matching legend.

    Each chart is a component (:func:`~svgwriter.component`): assigning a parameter (``chart.data = new``)
    draws it again, and a saved file opens as the chart. pandas values are kept as lists (a DataFrame as a dict
    of columns, its index as the ``labels``), so files save without pandas.

    Examples
    --------
    >>> import svgwriter as svg
    >>> bar = svg.charts.Bar([3, 1, 2])
    >>> isinstance(bar, svg.charts.Chart)
    True
    """

    width: ClassVar[float]
    height: ClassVar[float]
    plotted: ClassVar[bool] = True
    """Whether the chart draws axes (its first two pieces): its parts are then ``x_axis``, ``y_axis`` and ``series``."""

    def _name_parts(self, drawn: list[Element]) -> dict[str, Element]:
        """The chart's named parts (see :attr:`parts`): the axes, then every mark in one ``series`` group."""
        if self.plotted and PLACED not in self.__dict__:
            x_axis, y_axis, *marks = drawn
            return {"x_axis": x_axis, "y_axis": y_axis, "series": Group(*marks)}
        return {"series": Group(*drawn)}

    def _layout_bbox(self) -> BBox:
        """The box a layout gives the chart: its plain size."""
        return box(self, float(self.width), float(self.height))

    def legend(self, *, direction: str = "vertical", swatch: str | None = None) -> Legend:
        """A legend matching this chart: its series names in its series colors and highlight.

        Parameters
        ----------
        direction : {"vertical", "horizontal"}, optional
            Entries in a column or a row. Defaults to "vertical".
        swatch : {"square", "line", "dot"}, optional
            Swatch shape. Defaults to the chart's own (a line for line charts).

        Returns
        -------
        Legend
            The legend, a separate component to place with a layout.

        Raises
        ------
        ValueError
            If the chart has one series without a name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> chart = svg.charts.Line({"north": [1, 3, 2], "south": [2, 2, 3]})
        >>> chart.legend().names
        ['north', 'south']
        """
        names = self.series_names()
        if names == [""]:
            raise ValueError(f"{type(self).__name__} has one series without a name; pass a dict "
                             "({'name': values}) to name it")
        highlight = getattr(self, "highlight", None)
        return Legend(names, swatch=swatch or self.legend_swatch, direction=direction,
                      highlight=highlight if self._series_highlight() else None)

    def draw(self) -> list[Element]:
        """The axes, then the marks, on a plot area fitted to the chart's size (only the marks in a plot).

        Returns
        -------
        list of Element
            The axes and marks.

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.charts.Line([1, 3, 2])
        >>> len(line.draw()) > 2
        True
        """
        placed = self._placed()
        if placed is not None:
            return placed
        x, y = self._axes()
        assert x is not None and y is not None
        top, room = self._room()
        area = PlotArea.fit(float(self.width), float(self.height), x, y, top=top, room=room)
        return area.axes(x, y) + self._marks(area, 0)


def check_log(values: Any, owner: str, name: str) -> None:
    """Raise a ValueError when *owner*'s *name* is ``"log"`` and *values* hold numbers at or below zero.

    Examples
    --------
    >>> check_log([1, 10], "Bar", "value_scale")
    >>> try:
    ...     check_log([1, -2, 0], "Bar", "value_scale")
    ... except ValueError as error:
    ...     print(error)
    Bar value_scale='log' shows only values above zero, got -2; leave out the values at or below zero, or use \
value_scale='linear'
    """
    data = np.asarray(values, dtype=float)
    low = data[np.isfinite(data) & (data <= 0)]
    if low.size:
        raise ValueError(f"{owner} {name}='log' shows only values above zero, got {low.min():g}; leave out the values "
                         f"at or below zero, or use {name}='linear'")


def nan_range(values: np.ndarray, *, include_zero: bool = False) -> tuple[float, float]:
    """The finite range of *values*, widened to take in zero when asked."""
    finite = values[np.isfinite(values)]
    if not finite.size:
        raise ValueError("the data has no finite values to draw")
    low, high = float(finite.min()), float(finite.max())
    if include_zero:
        low, high = min(low, 0.0), max(high, 0.0)
    return low, high
