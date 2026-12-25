"""
Charts without axes: ``Pie`` and ``Donut``.
"""

from __future__ import annotations

import math
from typing import Any, ClassVar

import numpy as np

from ..._internal._component import component
from ...model.elements.core import Element
from ...model.elements.shapes import Path
from ._constants import CHART_HEIGHT, CHART_WIDTH
from ._data import Table, series_table
from ._plot import Chart, paint, value_text
from ._style import dimension, font_size, highlighted, text, text_width

__all__ = ["Donut", "Pie"]


def _wedge(cx: float, cy: float, outer: float, inner: float, start: float, end: float) -> str:
    """Path data of a pie slice (or a ring segment with *inner*) between two angles, clockwise from the top."""
    if end - start >= 2 * math.pi - 1e-9:
        ring = (f"M{cx:.2f} {cy - outer:.2f} A{outer:.2f} {outer:.2f} 0 1 1 {cx:.2f} {cy + outer:.2f} "
                f"A{outer:.2f} {outer:.2f} 0 1 1 {cx:.2f} {cy - outer:.2f} Z")
        if inner > 0:
            ring += (f" M{cx:.2f} {cy - inner:.2f} A{inner:.2f} {inner:.2f} 0 1 0 {cx:.2f} {cy + inner:.2f} "
                     f"A{inner:.2f} {inner:.2f} 0 1 0 {cx:.2f} {cy - inner:.2f} Z")
        return ring

    def at(radius: float, angle: float) -> str:
        return f"{cx + radius * math.sin(angle):.2f} {cy - radius * math.cos(angle):.2f}"

    large = 1 if end - start > math.pi else 0
    outline = f"M{at(outer, start)} A{outer:.2f} {outer:.2f} 0 {large} 1 {at(outer, end)} "
    if inner > 0:
        return outline + f"L{at(inner, end)} A{inner:.2f} {inner:.2f} 0 {large} 0 {at(inner, start)} Z"
    return outline + f"L{cx:.2f} {cy:.2f} Z"


@component("charts.pie")
class Pie(Chart):
    """A pie chart of one series: slices clockwise from the top, named around the outside.

    Parameters
    ----------
    data : list, dict, numpy array or pandas Series
        One series of values zero or above.
    labels : list of str, optional
        Slice names. Defaults to None (the dict keys or pandas index).
    width, height : float, optional
        Size of the whole chart. Defaults to 360 by 220.
    hole : float, optional
        Radius of the hole as a share of the radius; above 0 draws a donut. Defaults to 0.
    highlight : int, str or list, optional
        Slices to show in the accent color, the rest grayed. Defaults to None.
    values : bool, optional
        Write each slice's share inside it. Defaults to False.
    names : bool, optional
        Write the slice names around the outside. Defaults to True.
    start : float, optional
        Angle of the first slice's edge in degrees, clockwise from the top. Defaults to 0.
    format : str, optional
        Format of the slice values (shares from 0 to 1). Defaults to ``"{:.0%}"``.
    caption : str, optional
        Text in the middle of a donut. Defaults to None.
    colors : list of color, optional
        Explicit slice colors instead of the theme's. Defaults to None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> chart = svg.charts.Pie({"Rent": 1200, "Food": 450, "Travel": 300}, values=True)
    >>> [t.text_content for t in chart.find_all("text")]
    ['Rent', 'Food', 'Travel', '62%', '23%', '15%']
    """

    plotted: ClassVar[bool] = False

    data: Any
    labels: Any = None
    width: float = CHART_WIDTH
    height: float = CHART_HEIGHT
    hole: float = 0.0
    highlight: Any = None
    values: bool = False
    names: bool = True
    start: float = 0.0
    format: str | None = None
    caption: str | None = None
    colors: Any = None

    def _table(self) -> Table:
        table = series_table(self.data, self.labels, type(self).__name__)
        if len(table.names) != 1:
            raise ValueError(f"{type(self).__name__} draws one series, got {len(table.names)}")
        values = table.values[0]
        if (values[np.isfinite(values)] < 0).any():
            raise ValueError(f"{type(self).__name__} values must be zero or above")
        if not np.nansum(values) > 0:
            raise ValueError(f"{type(self).__name__} values add up to zero: there is nothing to divide")
        return table

    def series_names(self) -> list[str]:
        """The slice names, in order (a pie's legend names its slices).

        Returns
        -------
        list of str
            The names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> pie = svg.charts.Pie({"a": 1, "b": 2})
        >>> pie.series_names()
        ['a', 'b']
        """
        return self._table().categories

    def draw(self) -> list[Element]:
        """The slices and their labels.

        Returns
        -------
        list of Element
            The marks.

        Examples
        --------
        >>> import svgwriter as svg
        >>> pie = svg.charts.Pie([1, 1, 2], names=False)
        >>> len(pie.draw())
        3
        """
        table = self._table()
        values = np.where(np.isfinite(table.values[0]), table.values[0], 0.0)
        shares = values / values.sum()
        size = font_size("chart.tick")
        cx, cy = self.width / 2, self.height / 2
        room_x, room_y = cx - 2, cy - 2
        label_gap = dimension("pie.label_gap")
        if self.names:
            widest = max(text_width(name, "chart.tick") for name in table.categories)
            room_x -= widest + label_gap
            room_y -= size + label_gap
        outer = max(min(room_x, room_y), 8.0)
        hole = dimension("donut.hole") if self.hole is None else float(self.hole)
        inner = outer * min(max(hole, 0.0), 0.95)
        picked = highlighted(self.highlight, table.categories, type(self).__name__)
        angle = math.radians(self.start)
        slices: list[Element] = []
        labels: list[Element] = []
        inside = []
        for index, (name, share) in enumerate(zip(table.categories, shares, strict=True)):
            sweep = share * 2 * math.pi
            if sweep <= 0:
                continue
            path = Path(_wedge(cx, cy, outer, inner, angle, angle + sweep))
            slices.append(paint(path, index, "series", picked or None, self.colors, edge=True))
            middle = angle + sweep / 2
            dx, dy = math.sin(middle), -math.cos(middle)
            if self.names:
                reach = outer + label_gap
                anchor = "middle" if abs(dx) < 0.25 else ("start" if dx > 0 else "end")
                labels.append(text(name, cx + reach * dx, cy + reach * dy + size * 0.35 * (1 - abs(dy))
                                   + (size * 0.7 if dy > 0.75 else 0), "chart.tick", anchor))
            if self.values and sweep > 0.45:
                reach = (outer + inner) / 2 if inner else outer * 0.62
                inside.append(text(value_text(float(share), self.format or "{:.0%}"), cx + reach * dx,
                                   cy + reach * dy, "chart.inside", "middle", middle=True))
            angle += sweep
        if self.caption and inner:
            inside.append(text(str(self.caption), cx, cy, "chart.title", "middle", middle=True))
        return slices + labels + inside


@component("charts.donut")
class Donut(Pie):
    """A pie chart with a hole, and room for a caption in the middle.

    Parameters
    ----------
    data, labels, width, height, highlight, values, names, start, format, caption, colors
        As for :class:`Pie`.
    hole : float, optional
        Radius of the hole as a share of the radius. Defaults to None, the theme's ``chart.donut.hole``
        dimension (0.6 in ``default``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> chart = svg.charts.Donut({"Done": 7, "Open": 3}, caption="70%")
    >>> chart.find_all("text")[-1].text_content
    '70%'
    """

    hole: float | None = None
