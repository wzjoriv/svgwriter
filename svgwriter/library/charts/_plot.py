"""
The plot area shared by charts with axes, and the base class every chart builds on.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, cast

import numpy as np

from ..._internal._component_behavior import redraw
from ...model.elements.core import Element
from ...model.elements.structure import Group
from ...model.pathdata import BBox
from ._constants import AXIS_GAP, TICKS
from ._data import is_pandas, plain, values_of
from ._parts import Legend, axis_space, draw_axis, rotated_reach
from ._scale import BandScale, Scale, ScaleName, make_scale
from ._style import box, font_size, role, series_role, text_width

if TYPE_CHECKING:
    from ...model.color import Color

__all__ = ["Axes", "Chart", "Plot", "paint", "value_text"]


@dataclass(frozen=True)
class Axes:
    """What one axis of a plot shows: its scale name, domain and options."""

    scale: ScaleName
    domain: Any
    label: str | None = None
    nice: bool = True
    format: str | None = None
    ticks: int = TICKS
    gap: float = 0.0
    grid: bool = False

    def build(self, start: float, end: float) -> Scale:
        return make_scale(self.scale, self.domain, start, end, count=self.ticks, nice=self.nice, format=self.format,
                          gap=self.gap)


@dataclass(frozen=True)
class Plot:
    """A plot area inside a chart of a given size, with the scales of its two axes in drawing units."""

    left: float
    top: float
    width: float
    height: float
    x: Scale
    y: Scale

    @classmethod
    def fit(cls, width: float, height: float, x: Axes, y: Axes, *, top: float = 0.0, right: float = 0.0) -> Plot:
        """The largest plot whose tick labels and axis titles fit *width* by *height*."""
        size = font_size("chart.tick")
        left = axis_space(y.build(1.0, 0.0), "left", y.label)
        top = max(top, size * 0.7)
        right = max(right, AXIS_GAP + 4)
        plot_width = max(width - left - right, 10.0)
        x_scale = x.build(0.0, plot_width)
        if not isinstance(x_scale, BandScale) and x_scale.labels:
            right = max(right, text_width(x_scale.labels[-1], "chart.tick") / 2 + 2)
            plot_width = max(width - left - right, 10.0)
            x_scale = x.build(0.0, plot_width)
        reach = rotated_reach(x_scale)
        if reach > left:
            left = reach
            plot_width = max(width - left - right, 10.0)
            x_scale = x.build(0.0, plot_width)
        plot_height = max(height - top - axis_space(x_scale, "bottom", x.label), 10.0)
        y_scale = y.build(0.0, plot_height) if y.scale == "category" else y.build(plot_height, 0.0)
        return cls(left, top, plot_width, plot_height, x_scale, y_scale)

    def axes(self, x: Axes, y: Axes) -> list[Element]:
        """Both axes, placed on the plot: grid lines first, then tick labels and titles."""
        bottom = Group(*draw_axis(self.x, "bottom", self.width, grid=self.height if x.grid else 0.0, label=x.label,
                                  line=x.scale != "category"))
        left = Group(*draw_axis(self.y, "left", self.height, grid=self.width if y.grid else 0.0, label=y.label,
                                line=False))
        return [bottom.translate(self.left, self.top + self.height), left.translate(self.left, self.top)]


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
          *, edge: bool = False) -> Element:
    """Give a series mark its theme role, or the explicit colour from *colors* when given."""
    role(element, series_role(index, kind, highlight))
    if edge:
        role(element, "chart.edge")
    if colors:
        color: Color | Any = colors[index % len(colors)]
        element.set("stroke" if kind == "line" else "fill", color)
    return element


class Chart(Group):
    """What every chart shares: a plain size for layouts, pandas input and a matching legend.

    Each chart is a component (:func:`~svgwriter.component`): assigning a parameter (``chart.data = new``)
    draws it again, and a saved file opens as the chart. pandas values are kept as lists (a DataFrame as a dict
    of columns, its index as the ``labels``), so files save without pandas.

    Examples
    --------
    >>> import svgwriter as svg
    >>> isinstance(svg.charts.Bar([3, 1, 2]), svg.charts.Chart)
    True
    """

    parameters: ClassVar[tuple[str, ...]] = ()
    """The parameter names, in constructor order."""
    defaults: ClassVar[dict[str, Any]] = {}
    """The default value of each optional parameter."""
    width: ClassVar[float]
    height: ClassVar[float]
    plotted: ClassVar[bool] = True
    """Whether the chart draws axes (its first two pieces): its parts are then ``x_axis``, ``y_axis`` and ``series``."""

    def _name_parts(self, drawn: list[Element]) -> dict[str, Element]:
        """The chart's named parts (see :attr:`parts`): the axes, then every mark in one ``series`` group."""
        if self.plotted:
            x_axis, y_axis, *marks = drawn
            return {"x_axis": x_axis, "y_axis": y_axis, "series": Group(*marks)}
        return {"series": Group(*drawn)}

    def redraw(self) -> None:
        """Draw the chart again from its parameters, keeping pandas values as plain lists first.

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
            if is_pandas(value) or (name == "data" and isinstance(value, dict)
                                    and any(is_pandas(item) for item in value.values())):
                fields[name] = self._absorb(name, value)
        redraw(self)

    def _absorb(self, name: str, value: Any) -> Any:
        """A pandas value as plain data; the data's index becomes the labels."""
        if name == "data":
            data, index = plain(value)
            if index is not None and "labels" in type(self).parameters:
                cast("dict[str, Any]", self.__dict__)["labels"] = index
            return data
        return values_of(value, type(self).__name__, name).tolist()

    def _layout_box(self) -> BBox:
        """The box a layout gives the chart: its plain size."""
        return box(self, float(self.width), float(self.height))

    def series_names(self) -> list[str]:
        """The names a legend shows for this chart, in series order.

        Returns
        -------
        list of str
            The names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.charts.Line({"north": [1, 2], "south": [2, 1]}).series_names()
        ['north', 'south']
        """
        raise NotImplementedError

    legend_swatch: ClassVar[str] = "square"
    """The legend swatch matching the chart's marks."""

    def legend(self, *, direction: str = "vertical", swatch: str | None = None) -> Legend:
        """A legend matching this chart: its series names in its series colours and highlight.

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

    def _series_highlight(self) -> bool:
        """Whether ``highlight`` picks series (rather than categories of one series)."""
        return True


def nan_range(values: np.ndarray, *, include_zero: bool = False) -> tuple[float, float]:
    """The finite range of *values*, widened to take in zero when asked."""
    finite = values[np.isfinite(values)]
    if not finite.size:
        raise ValueError("the data has no finite values to draw")
    low, high = float(finite.min()), float(finite.max())
    if include_zero:
        low, high = min(low, 0.0), max(high, 0.0)
    return low, high
