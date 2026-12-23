"""
The plot area of charts with axes: what each axis shows (``Axes``), the fitted area (``PlotArea``), and merging axes.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from ...model.elements.core import Element
from ...model.elements.structure import Group
from ._constants import MIN_PLOT, TICKS
from ._parts import axis_space, draw_axis, rotated_reach
from ._scale import BandScale, Scale, ScaleName, make_scale
from ._style import dimension, font_size, text_width

__all__ = ["Axes", "PlotArea", "locate", "merge_axes"]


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
    index: bool = False
    """Numbers that may also stand for category positions (an annotation at ``x=1``)."""
    every: int | None = None
    """Label every n-th tick only; None thins them so they never overlap."""

    def build(self, start: float, end: float) -> Scale:
        return make_scale(self.scale, self.domain, start, end, count=self.ticks, nice=self.nice, format=self.format,
                          gap=self.gap)


def merge_axes(items: Sequence[Axes | None], what: str, *, label: str | None = None, log: bool = False,
               format: str | None = None, ticks: int | None = None, domain: Any = None,  # noqa: A002
               every: int | None = None) -> Axes | None:
    """One axis showing every layer's values: categories in first-seen order, or the widest value range.

    The first title, format and label step among *items* are used unless *label*, *format* or *every* is
    given (a label step only on a category axis); *domain* sets the range outright.

    Examples
    --------
    >>> merge_axes([Axes("linear", (0, 5)), Axes("linear", (-2, 3))], "y").domain
    (-2.0, 5.0)
    >>> merge_axes([Axes("category", ["a", "b"]), Axes("category", ["b", "c"])], "x").domain
    ['a', 'b', 'c']
    """
    given = [item for item in items if item is not None]
    if any(item.scale == "category" for item in given):
        given = [item for item in given if not item.index]
    if not given:
        return None
    if len({item.scale == "category" for item in given}) > 1:
        raise ValueError(f"Plot layers mix category and numeric {what} values; give every layer the same kind")
    first = given[0]
    if first.scale == "category":
        merged: Any = list(dict.fromkeys(str(value) for item in given for value in item.domain))
        scale: ScaleName = "category"
    else:
        merged = (min(float(item.domain[0]) for item in given), max(float(item.domain[1]) for item in given))
        scales = {item.scale for item in given}
        scale = "time" if "time" in scales else "log" if log or "log" in scales else "linear"
    if domain is not None:
        merged = tuple(float(value) for value in domain) if scale != "category" else list(domain)
    return Axes(scale, merged, label if label is not None else next((i.label for i in given if i.label), None),
                nice=domain is None and any(item.nice for item in given),
                format=format if format is not None else next((i.format for i in given if i.format), None),
                ticks=ticks if ticks is not None else first.ticks, gap=max(item.gap for item in given),
                grid=any(item.grid for item in given),
                every=None if scale != "category" else every if every is not None else next(
                    (i.every for i in given if i.every is not None), None))


def locate(scale: Scale, values: Any) -> np.ndarray:
    """Positions of *values* on *scale*; on a category scale, labels (strings) or indexes pick their band.

    Examples
    --------
    >>> from svgwriter.library.charts._scale import BandScale
    >>> locate(BandScale(["a", "b"], 0, 100), ["b", 0]).tolist()
    [75.0, 25.0]
    """
    if isinstance(scale, BandScale):
        listed = values if isinstance(values, (list, tuple, np.ndarray)) else [values]
        slots = []
        for value in listed:
            if isinstance(value, str):
                if value not in scale.categories:
                    raise ValueError(f"{value!r} is not a category of the axis: {', '.join(scale.categories)}")
                slots.append(scale.categories.index(value))
            else:
                slots.append(float(value))
        return scale.map(slots)
    return scale.map(np.ravel(np.asarray(values)))


@dataclass(frozen=True)
class PlotArea:
    """A plot area inside a chart of a given size, with the scales of its axes in drawing units."""

    left: float
    top: float
    width: float
    height: float
    x: Scale
    y: Scale
    right_y: Scale | None = None

    @classmethod
    def fit(cls, width: float, height: float, x: Axes, y: Axes, *, right: Axes | None = None, top: float = 0.0,
            room: float = 0.0) -> PlotArea:
        """The largest area whose tick labels and axis titles fit *width* by *height*; *room* is kept at the right."""
        size = font_size("chart.tick")
        left = axis_space(y.build(1.0, 0.0), "left", y.label)
        top = max(top, size * 0.7)
        room = max(room, dimension("axis.gap") + 4)
        if right is not None:
            room = max(room, axis_space(right.build(1.0, 0.0), "right", right.label))
        plot_width = max(width - left - room, MIN_PLOT)
        x_scale = x.build(0.0, plot_width)
        if not isinstance(x_scale, BandScale) and x_scale.labels and right is None:
            room = max(room, text_width(x_scale.labels[-1], "chart.tick") / 2 + 2)
            plot_width = max(width - left - room, MIN_PLOT)
            x_scale = x.build(0.0, plot_width)
        reach = rotated_reach(x_scale)
        if reach > left:
            left = reach
            plot_width = max(width - left - room, MIN_PLOT)
            x_scale = x.build(0.0, plot_width)
        plot_height = max(height - top - axis_space(x_scale, "bottom", x.label), MIN_PLOT)
        y_scale = y.build(0.0, plot_height) if y.scale == "category" else y.build(plot_height, 0.0)
        right_scale = right.build(plot_height, 0.0) if right is not None else None
        return cls(left, top, plot_width, plot_height, x_scale, y_scale, right_scale)

    def on_right(self) -> PlotArea:
        """The same area with the right axis as its y scale, for layers drawn against it."""
        if self.right_y is None:
            raise ValueError("the plot has no right axis")
        return dataclasses.replace(self, y=self.right_y)

    def axes(self, x: Axes, y: Axes, right: Axes | None = None) -> list[Element]:
        """The axes, placed on the area: grid lines first, then tick labels and titles."""
        bottom = Group(*draw_axis(self.x, "bottom", self.width, grid=self.height if x.grid else 0.0, label=x.label,
                                  line=x.scale != "category", every=x.every))
        left = Group(*draw_axis(self.y, "left", self.height, grid=self.width if y.grid else 0.0, label=y.label,
                                line=False, every=y.every))
        drawn: list[Element] = [bottom.translate(self.left, self.top + self.height),
                                left.translate(self.left, self.top)]
        if right is not None and self.right_y is not None:
            side = Group(*draw_axis(self.right_y, "right", self.height, label=right.label, line=False))
            drawn.append(side.translate(self.left + self.width, self.top))
        return drawn
