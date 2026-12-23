"""
Annotation layers for a :class:`Plot`: ``Rule`` (a reference line), ``Band`` (a shaded range) and ``Note``.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from ..._internal._component import component
from ..._internal._roles import themed_role
from ...model.elements.core import Element
from ...model.elements.shapes import Line as LineShape
from ...model.elements.shapes import Path, Rect
from ._constants import NOTE_CLEAR, NOTE_HEAD_ANGLE, NOTE_OFFSET
from ._data import times_of
from ._plot import PlotLayer
from ._plot_area import Axes, PlotArea, locate
from ._scale import seconds
from ._style import dimension, font_size, text

__all__ = ["Annotation", "Band", "Note", "Rule"]


def _wants(value: Any) -> Axes | None:
    """The axis a position (a number, a category label, or a ``(low, high)`` pair) asks for."""
    if value is None:
        return None
    times = times_of(value)
    if times is not None:
        stamps = seconds(times)
        return Axes("time", (float(np.nanmin(stamps)), float(np.nanmax(stamps))))
    values = list(value) if isinstance(value, (list, tuple, np.ndarray)) else [value]
    if any(isinstance(item, str) for item in values):
        return Axes("category", [str(item) for item in values])
    return Axes("linear", (min(float(v) for v in values), max(float(v) for v in values)), index=True)


def _one(x: Any, y: Any, owner: str) -> None:
    if (x is None) == (y is None):
        raise ValueError(f"{owner} takes x= or y=, not both or neither")


class Annotation(PlotLayer):
    """What annotation layers share: no series, nothing drawn outside a :class:`Plot`.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.charts.Rule(y=10).series_names()
    []
    """

    def series_names(self) -> list[str]:
        """No names: annotations add no legend entries.

        Returns
        -------
        list of str
            An empty list.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.charts.Note("peak", x=3, y=9).series_names()
        []
        """
        return []

    def draw(self) -> list[Element]:
        """Its marks in the plot holding it; nothing on its own.

        Returns
        -------
        list of Element
            The marks, or an empty list outside a plot.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.charts.Rule(y=10).draw()
        []
        """
        return self._placed() or []


@component("charts.rule")
class Rule(Annotation):
    """A reference line across a plot: horizontal at a ``y`` value or vertical at an ``x`` value.

    Parameters
    ----------
    x, y : float or str, optional
        Where the line crosses its axis: a value, or a category label on a category axis. Give one.
    label : str, optional
        Text at the end of the line. Defaults to None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> plot = svg.charts.Plot(svg.charts.Line([3, 5, 4]), svg.charts.Rule(y=4.5, label="target"))
    >>> [t.text_content for t in plot.parts.series[1].find_all("text")]
    ['target']
    """

    x: Any = None
    y: Any = None
    label: str | None = None

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        _one(self.x, self.y, "Rule")
        return _wants(self.x), _wants(self.y)

    def _marks(self, area: PlotArea, start: int) -> list[Element]:
        _one(self.x, self.y, "Rule")
        size = font_size("chart.note")
        if self.y is not None:
            at = area.top + float(locate(area.y, [self.y])[0])
            marks: list[Element] = [themed_role(LineShape(area.left, at, area.left + area.width, at), "chart.rule")]
            if self.label:
                marks.append(text(self.label, area.left + area.width - dimension("axis.gap") / 2,
                                  at - dimension("axis.gap") / 2,
                                  "chart.note", "end"))
            return marks
        at = area.left + float(locate(area.x, [self.x])[0])
        marks = [themed_role(LineShape(at, area.top, at, area.top + area.height), "chart.rule")]
        if self.label:
            marks.append(text(self.label, at + dimension("axis.gap") / 2, area.top + size, "chart.note"))
        return marks


@component("charts.band")
class Band(Annotation):
    """A shaded range across a plot: between two ``y`` values, or two ``x`` values.

    Parameters
    ----------
    x, y : tuple, optional
        ``(low, high)`` along the axis (values, or category labels on a category axis). Give one.
    label : str, optional
        Text in the band's top-left corner. Defaults to None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> plot = svg.charts.Plot(svg.charts.Line([3, 5, 4]), svg.charts.Band(y=(3.5, 4.5), label="normal"))
    >>> len(plot.parts.series[1].find_all("rect"))
    1
    """

    x: Any = None
    y: Any = None
    label: str | None = None

    def _span(self) -> tuple[Any, Any]:
        _one(self.x, self.y, "Band")
        span = self.x if self.x is not None else self.y
        if not isinstance(span, (list, tuple, np.ndarray)) or len(span) != 2:
            raise ValueError(f"Band takes a (low, high) pair, got {span!r}")
        return span[0], span[1]

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        span = self._span()
        return (_wants(span), None) if self.x is not None else (None, _wants(span))

    def _marks(self, area: PlotArea, start: int) -> list[Element]:
        low, high = self._span()
        if self.y is not None:
            a, b = (area.top + float(p) for p in locate(area.y, [low, high]))
            left, top = area.left, min(a, b)
            box = Rect(left, top, area.width, abs(b - a))
        else:
            scale = area.x
            a, b = (area.left + float(p) for p in locate(scale, [low, high]))
            half = getattr(scale, "step", 0.0) / 2
            left, top = min(a, b) - half, area.top
            box = Rect(left, top, abs(b - a) + 2 * half, area.height)
        marks: list[Element] = [themed_role(box, "chart.band")]
        if self.label:
            marks.append(text(self.label, left + dimension("axis.gap") / 2, top + font_size("chart.note"),
                              "chart.note"))
        return marks


@component("charts.note")
class Note(Annotation):
    """Text pointing at a data point, with an arrow from the text to the point.

    Parameters
    ----------
    text : str
        The note.
    x, y : float or str
        The data point (a category label on a category axis).
    offset : tuple of float, optional
        Where the text sits relative to the point, in drawing units. Defaults to ``(0, -28)``, above it.
    arrow : bool, optional
        Draw the arrow. Defaults to True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> plot = svg.charts.Plot(svg.charts.Line([3, 9, 4]), svg.charts.Note("peak", x="2", y=9))
    >>> [t.text_content for t in plot.parts.series[1].find_all("text")]
    ['peak']
    """

    text: str
    x: Any
    y: Any
    offset: Any = NOTE_OFFSET
    arrow: bool = True

    def _axes(self) -> tuple[Axes | None, Axes | None]:
        return _wants(self.x), _wants(self.y)

    def _marks(self, area: PlotArea, start: int) -> list[Element]:
        px = area.left + float(locate(area.x, [self.x])[0])
        py = area.top + float(locate(area.y, [self.y])[0])
        dx, dy = (float(value) for value in self.offset)
        size = font_size("chart.note")
        tx, ty = px + dx, py + dy
        anchor = "middle" if abs(dx) < abs(dy) else "start" if dx > 0 else "end"
        marks: list[Element] = [text(str(self.text), tx, ty, "chart.note", anchor, middle=True)]
        length = math.hypot(dx, dy)
        gap, head_length = dimension("note.gap"), dimension("note.head")
        if self.arrow and length > 2 * gap + size:
            ux, uy = -dx / length, -dy / length
            sx, sy = tx + ux * (size * NOTE_CLEAR + gap), ty + uy * (size * NOTE_CLEAR + gap)
            ex, ey = px - ux * gap, py - uy * gap
            turn = math.radians(NOTE_HEAD_ANGLE)
            head = [(ex - head_length * (ux * math.cos(a) - uy * math.sin(a)),
                     ey - head_length * (uy * math.cos(a) + ux * math.sin(a))) for a in (turn, -turn)]
            data = (f"M{sx:.2f} {sy:.2f} L{ex:.2f} {ey:.2f} M{head[0][0]:.2f} {head[0][1]:.2f} "
                    f"L{ex:.2f} {ey:.2f} L{head[1][0]:.2f} {head[1][1]:.2f}")
            marks.insert(0, themed_role(Path(data), "chart.arrow"))
        return marks
