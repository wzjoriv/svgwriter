"""
Chart building blocks: ``Axis``, ``Legend``, ``ColorBar`` and ``Title``, each a component that redraws when a parameter is set.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from ..._internal._component import component
from ..._internal._messages import one_of
from ..._internal._roles import themed_role
from ...model.color.colormap import as_colormap
from ...model.elements import Group
from ...model.elements.core import Element
from ...model.elements.shapes import Circle, Line, Rect
from ...model.pathdata import BBox
from ._constants import (
    COLORBAR_SIZE,
    LEGEND_LINE,
    TICK_CLEARANCE,
    TICKS,
    TITLE_ALIGNS,
)
from ._scale import BandScale, Scale, ScaleName, check_format, make_scale
from ._style import box, dimension, font_size, highlighted, series_role, text, text_width

__all__ = ["Axis", "ColorBar", "Legend", "Title", "axis_scale", "axis_space", "domain_scale", "draw_axis", "label_step",
           "rotated_reach"]


def axis_scale(scale: ScaleName, domain: Any, length: float, side: str, *, ticks: int = TICKS, nice: bool = True,
               format: str | None = None) -> Scale:  # noqa: A002
    """The scale an axis on *side* draws: left and right value axes run upward, category axes run down."""
    if side not in ("bottom", "top", "left", "right"):
        raise ValueError(f"unknown axis side {side!r}: use 'bottom', 'left', 'top' or 'right'")
    upward = side in ("left", "right") and scale != "category"
    return make_scale(scale, domain, length if upward else 0.0, 0.0 if upward else length, count=ticks, nice=nice,
                      format=format)


def _rotated(scale: Scale, side: str) -> bool:
    if side not in ("bottom", "top") or not isinstance(scale, BandScale) or not scale.labels:
        return False
    return max(text_width(label, "chart.tick") for label in scale.labels) > abs(scale.step) * 0.92


def rotated_reach(scale: Scale) -> float:
    """How far left of the axis start the first slanted category label reaches (0 when labels are level)."""
    if not _rotated(scale, "bottom"):
        return 0.0
    first = text_width(scale.labels[0], "chart.tick") * math.cos(math.radians(dimension("axis.tick_rotation")))
    return first - float(scale.map([0.0])[0]) + 2


def label_step(every: int | None) -> int | None:
    """*every* checked as a label step: None, or a whole number of 1 or more.

    Examples
    --------
    >>> label_step(3)
    3
    >>> label_step(0)
    Traceback (most recent call last):
    ...
    ValueError: label_every=0 must be a whole number of 1 or more, or None to thin labels automatically
    """
    if every is not None and (isinstance(every, bool) or not isinstance(every, int) or every < 1):
        raise ValueError(f"label_every={every!r} must be a whole number of 1 or more, or None to thin labels "
                         "automatically")
    return every


def _every(scale: Scale, side: str, rotated: bool, every: int | None = None) -> int:
    """Label every n-th tick so labels never overlap, or every *every*-th when given."""
    if label_step(every) is not None:
        return every  # type: ignore[return-value]
    if len(scale.ticks) < 2:
        return 1
    positions = scale.map(scale.ticks)
    spacing = abs(float(positions[1] - positions[0])) or 1.0
    size = font_size("chart.tick")
    if side in ("left", "right"):
        need = size * TICK_CLEARANCE
    elif rotated:
        need = size * TICK_CLEARANCE / math.sin(math.radians(abs(dimension("axis.tick_rotation"))))
    else:
        need = max(text_width(label, "chart.tick") for label in scale.labels) + size
    return max(1, math.ceil(need / spacing))


def axis_space(scale: Scale, side: str, label: str | None = None) -> float:
    """Room the tick labels and title of an axis on *side* take beyond the axis line."""
    size, gap = font_size("chart.tick"), dimension("axis.gap")
    if side in ("left", "right"):
        widest = max((text_width(text_, "chart.tick") for text_ in scale.labels), default=0.0)
        space = gap + widest
    elif _rotated(scale, side):
        widest = max(text_width(text_, "chart.tick") for text_ in scale.labels)
        angle = math.radians(abs(dimension("axis.tick_rotation")))
        space = gap + widest * math.sin(angle) + size * math.cos(angle)
    else:
        space = gap + size
    if label:
        space += dimension("axis.label_gap") + font_size("chart.label")
    return space


def draw_axis(scale: Scale, side: str, length: float, *, grid: float = 0.0, label: str | None = None,
              line: bool = True, every: int | None = None) -> list[Element]:
    """The marks of an axis along ``0 .. length`` from the origin: grid lines, the line, tick labels and title.

    Tick labels are thinned to every n-th so they never overlap, or to every *every*-th when given.

    A title beside a vertical axis, left or right, reads bottom to top, so a reader turns the same way for both.
    """
    horizontal = side in ("bottom", "top")
    outward = 1.0 if side in ("bottom", "right") else -1.0
    positions = [float(p) for p in scale.map(scale.ticks)]
    marks: list[Element] = []
    if grid and not isinstance(scale, BandScale):
        reach = -outward * grid
        for p in positions:
            mark = Line(p, 0, p, reach) if horizontal else Line(0, p, reach, p)
            marks.append(themed_role(mark, "chart.grid"))
    if line:
        marks.append(themed_role(Line(0, 0, length, 0) if horizontal else Line(0, 0, 0, length), "chart.axis"))
    size, gap, rotation = font_size("chart.tick"), dimension("axis.gap"), dimension("axis.tick_rotation")
    rotated = _rotated(scale, side)
    every = _every(scale, side, rotated, every)
    for index, (p, words) in enumerate(zip(positions, scale.labels, strict=True)):
        if index % every:
            continue
        if horizontal and rotated:
            y = outward * gap + (size * 0.7 if outward > 0 else 0)
            marks.append(text(words, p, y, "chart.tick", "end", rotate=rotation))
        elif horizontal:
            y = gap + size * 0.8 if outward > 0 else -gap
            marks.append(text(words, p, y, "chart.tick", "middle"))
        else:
            marks.append(text(words, outward * gap, p, "chart.tick", "start" if outward > 0 else "end",
                              middle=True))
    if label:
        offset = axis_space(scale, side, label) - font_size("chart.label") * 0.2
        if horizontal:
            y = offset if outward > 0 else -offset + font_size("chart.label") * 0.8
            marks.append(text(label, length / 2, y, "chart.label", "middle"))
        else:
            x = offset if outward > 0 else -offset + font_size("chart.label") * 0.7
            marks.append(text(label, x, length / 2, "chart.label", "middle", rotate=-90))
    return marks


def domain_scale(domain: Any, log: bool) -> ScaleName:
    """``"category"`` for labels (a domain with text), else ``"log"`` or ``"linear"``."""
    if any(isinstance(value, str) for value in domain):
        return "category"
    return "log" if log else "linear"


@component("charts.axis")
class Axis(Group):
    """A chart axis: tick labels on nice numbers, optional grid lines and a title.

    The axis line runs from the origin along *size*: rightward for ``"bottom"`` and ``"top"``, downward for
    ``"left"`` and ``"right"`` (where values grow upward and categories run down). Labels sit outside the
    line; grid lines reach *grid* units across the plot.

    Parameters
    ----------
    domain : tuple of float or list of str, optional
        ``(low, high)`` for a value axis, or the category labels (strings) for a category axis.
        Defaults to ``(0, 1)``.
    size : float, optional
        Length of the axis in user units. Defaults to 200.
    side : {"bottom", "left", "top", "right"}, optional
        Where the axis sits on its plot. Defaults to "bottom".
    scale : {"linear", "log"}, optional
        ``"log"`` is a log-10 value axis, with ticks at powers of ten. Defaults to ``"linear"``.
    ticks : int, optional
        About how many ticks a value axis shows; it picks steps of 1, 2, 2.5 or 5 times a power of ten.
        Defaults to 5.
    grid : float, optional
        Length of the grid lines across the plot; 0 draws none. Defaults to 0.
    label : str, optional
        Axis title. Defaults to None.
    format : str, optional
        Tick label format: a format spec (``",.0f"``) or a template (``"{:.0%}"``). Defaults to None (short
        numbers such as ``25k``).
    baseline : bool, optional
        Draw the axis line. Defaults to True.
    nice : bool, optional
        Round the ends of a value axis out to ticks. Defaults to True.
    label_every : int, optional
        Label every n-th tick only (``2`` labels every other one). Defaults to None (as often as the labels
        fit without overlapping, slanted or not).

    Raises
    ------
    ValueError
        If `label_every` is not a whole number of 1 or more.

    Examples
    --------
    >>> import svgwriter as svg
    >>> axis = svg.charts.Axis((0, 87), size=240)
    >>> [label.text_content for label in axis.find_all("text")]
    ['0', '20', '40', '60', '80', '100']
    >>> [label.text_content for label in svg.charts.Axis((1, 5000), scale="log", side="left").find_all("text")]
    ['1', '10', '100', '1,000', '10k']
    >>> hours = [f"{hour}:00" for hour in range(12)]
    >>> [label.text_content for label in svg.charts.Axis(hours, size=400, label_every=3).find_all("text")]
    ['0:00', '3:00', '6:00', '9:00']
    """

    domain: Any = (0.0, 1.0)
    size: float = 200.0
    side: str = "bottom"
    scale: Literal["linear", "log"] = "linear"
    ticks: int = TICKS
    grid: float = 0.0
    label: str | None = None
    format: str | None = None
    baseline: bool = True
    nice: bool = True
    label_every: int | None = None

    def draw(self) -> list[Element]:
        """The grid lines, axis line, tick labels and title.

        Returns
        -------
        list of Element
            The marks.

        Examples
        --------
        >>> import svgwriter as svg
        >>> axis = svg.charts.Axis(["a", "b", "c"])
        >>> len(axis.draw())
        4
        """
        check_format("Axis", "format", self.format)
        scale = axis_scale(domain_scale(self.domain, self.scale == "log"), self.domain, self.size, self.side, ticks=self.ticks,
                           nice=self.nice, format=self.format)
        return draw_axis(scale, self.side, self.size, grid=self.grid, label=self.label, line=self.baseline,
                         every=self.label_every)


def _swatch(shape: str, index: int, x: float, y: float, highlight: set[int]) -> Element:
    swatch = dimension("legend.swatch")
    half = swatch / 2
    if shape == "line":
        return themed_role(Line(x, y, x + swatch * LEGEND_LINE, y), series_role(index, "line", highlight))
    if shape == "dot":
        return themed_role(Circle(x + half, y, half), series_role(index, "series", highlight))
    if shape != "square":
        raise ValueError(f"unknown legend swatch {shape!r}: use 'square', 'line' or 'dot'")
    return themed_role(Rect(x, y - half, swatch, swatch, rx=dimension("legend.swatch_radius")), series_role(index, "series", highlight))


@component("charts.legend")
class Legend(Group):
    """Swatches and names of chart series, in the same theme colors as the chart.

    Parameters
    ----------
    names : list of str
        The series names, in series order (``chart.legend()`` fills them in).
    swatch : {"square", "line", "dot"} or list of them, optional
        Swatch shape, or one per entry. Defaults to "square".
    direction : {"vertical", "horizontal"}, optional
        Entries in a column or a row. Defaults to "vertical".
    highlight : int, str or list, optional
        Series to show in the accent color, the rest grayed, as the chart's own ``highlight``.
        Defaults to None.
    series : list of int, optional
        Color slot of each entry (0 is ``chart.series.1``). Defaults to None (entry order).
    highlight_among : list of int, optional
        Positions of the entries `highlight` acts on: those it does not pick are grayed, the others keep their
        color (a plot's legend, where one layer highlights). Defaults to None (every entry).

    Examples
    --------
    >>> import svgwriter as svg
    >>> legend = svg.charts.Legend(["North", "South"], direction="horizontal")
    >>> [label.text_content for label in legend.find_all("text")]
    ['North', 'South']
    """

    names: Any
    swatch: Any = "square"
    direction: str = "vertical"
    highlight: Any = None
    series: Any = None
    highlight_among: Any = None

    def _shapes(self, count: int) -> list[str]:
        shapes = [self.swatch] * count if isinstance(self.swatch, str) else [str(shape) for shape in self.swatch]
        if len(shapes) != count:
            raise ValueError(f"Legend has {count} names but {len(shapes)} swatches")
        return shapes

    def _slots(self, count: int) -> list[int]:
        slots = list(range(count)) if self.series is None else [int(slot) for slot in self.series]
        if len(slots) != count:
            raise ValueError(f"Legend has {count} names but {len(slots)} series slots")
        return slots

    def _room(self, shape: str) -> float:
        return dimension("legend.swatch") * (LEGEND_LINE if shape == "line" else 1.0) + dimension("legend.swatch_gap")

    def _entries(self) -> list[tuple[str, float, float]]:
        names = [str(name) for name in self.names]
        if not names:
            raise ValueError("Legend has no names to show: pass the series names, or use chart.legend()")
        step = font_size("chart.legend") * 1.7
        if self.direction == "vertical":
            return [(name, 0.0, index * step) for index, name in enumerate(names)]
        if self.direction != "horizontal":
            raise ValueError(f"unknown legend direction {self.direction!r}: use 'vertical' or 'horizontal'")
        entries, x, gap = [], 0.0, dimension("legend.gap")
        for name, shape in zip(names, self._shapes(len(names)), strict=True):
            entries.append((name, x, 0.0))
            x += self._room(shape) + text_width(name, "chart.legend") + gap
        return entries

    def draw(self) -> list[Element]:
        """A swatch and a name per series.

        Returns
        -------
        list of Element
            The marks.

        Examples
        --------
        >>> import svgwriter as svg
        >>> legend = svg.charts.Legend(["a", "b"])
        >>> len(legend.draw())
        4
        """
        names = [str(name) for name in self.names]
        chosen = highlighted(self.highlight, names, "Legend")
        among = set(range(len(names))) if self.highlight_among is None else {int(i) for i in self.highlight_among}
        marks: list[Element] = []
        entries = zip(self._entries(), self._shapes(len(names)), self._slots(len(names)), strict=True)
        for index, ((name, x, y), shape, slot) in enumerate(entries):
            middle = y + dimension("legend.swatch") / 2
            state = ({slot} if index in chosen else {-1}) if chosen and index in among else set()
            marks.append(_swatch(shape, slot, x, middle, state))
            marks.append(text(name, x + self._room(shape), middle, "chart.legend", middle=True))
        return marks

    def _layout_bbox(self) -> BBox:
        entries = self._entries()
        shapes = self._shapes(len(entries))
        width = max(x + self._room(shape) + text_width(name, "chart.legend")
                    for (name, x, _), shape in zip(entries, shapes, strict=True))
        height = entries[-1][2] + max(dimension("legend.swatch"), font_size("chart.legend") * 1.2)
        return box(self, width, height)


@component("charts.colorbar")
class ColorBar(Group):
    """The key of a colormap: a bar of its colors with tick labels at the values they stand for.

    Parameters
    ----------
    colormap : Colormap or str or sequence of color, optional
        The colormap shown: a :class:`~svgwriter.colors.Colormap`, a registered one by name or two or more colors.
        Defaults to "viridis".
    domain : tuple of float, optional
        The values at the ends of the bar. Defaults to None, the colormap's own first and last stop.
    size : float, optional
        Length of the bar. Defaults to 200.
    thickness : float, optional
        Width of the bar across. Defaults to 10.
    direction : {"horizontal", "vertical"}, optional
        A bar running left to right with labels under it, or bottom to top with labels to its right.
        Defaults to "horizontal".
    ticks : int, optional
        About how many tick labels it shows. Defaults to 5.
    format : str, optional
        Tick label format: a format spec (``".0f"``) or a template (``"{:.0f}°"``). Defaults to None (short
        numbers).
    label : str, optional
        A title beside the labels. Defaults to None.

    Raises
    ------
    ValueError
        If `direction` is unknown or `colormap` names no registered colormap.

    See Also
    --------
    svgwriter.colors.Colormap : The colors at values the bar shows.
    Scatter.colorbar : The bar of a scatter chart colored by values.

    Examples
    --------
    >>> import svgwriter as svg
    >>> heat = svg.colors.Colormap(["#3b4cc0", "#f6e27a", "#d9483b"], stops=[-10, 10, 30])
    >>> bar = svg.charts.ColorBar(heat, format="{:.0f}°")
    >>> [label.text_content for label in bar.find_all("text")]
    ['-10°', '0°', '10°', '20°', '30°']
    """

    colormap: Any = "viridis"
    domain: Any = None
    size: float = COLORBAR_SIZE
    thickness: float | None = None
    direction: Literal["horizontal", "vertical"] = "horizontal"
    ticks: int = TICKS
    format: str | None = None
    label: str | None = None

    def _thickness(self) -> float:
        return dimension("colorbar.thickness") if self.thickness is None else float(self.thickness)

    def _scale(self) -> tuple[Scale, str]:
        if self.direction not in ("horizontal", "vertical"):
            raise ValueError(f"unknown color bar direction {self.direction!r}: use 'horizontal' or 'vertical'")
        side = "bottom" if self.direction == "horizontal" else "right"
        check_format("ColorBar", "format", self.format)
        low, high = as_colormap(self.colormap).domain if self.domain is None else (float(v) for v in self.domain)
        return axis_scale("linear", (low, high), float(self.size), side, ticks=self.ticks, nice=False,
                          format=self.format), side

    def draw(self) -> list[Element]:
        """The bar filled with the colormap, and the tick labels along it.

        Returns
        -------
        list of Element
            The bar and the labels.

        Examples
        --------
        >>> import svgwriter as svg
        >>> color_bar = svg.charts.ColorBar("viridis", domain=(0, 1), ticks=2)
        >>> len(color_bar.draw())
        2
        """
        scale, side = self._scale()
        size, thickness, radius = float(self.size), self._thickness(), dimension("legend.swatch_radius")
        horizontal = side == "bottom"
        paint = as_colormap(self.colormap).gradient(angle=0.0 if horizontal else -90.0)
        bar = Rect(0, 0, size, thickness, rx=radius, fill=paint) if horizontal else Rect(0, 0, thickness, size,
                                                                                         rx=radius, fill=paint)
        labels = Group(*draw_axis(scale, side, size, label=self.label, line=False))
        labels.translate(0, thickness) if horizontal else labels.translate(thickness, 0)
        return [bar, labels]

    def _layout_bbox(self) -> BBox:
        scale, side = self._scale()
        across = self._thickness() + axis_space(scale, side, self.label)
        if side == "bottom":
            return box(self, float(self.size), across)
        return box(self, across, float(self.size))


@component("charts.title")
class Title(Group):
    """A chart title with an optional subtitle, as real text in the theme's chart title roles.

    Parameters
    ----------
    title : str
        The title line.
    subtitle : str, optional
        A muted line under the title. Defaults to None.
    width : float, optional
        Width to align the lines in; with None the title is as wide as its text. Defaults to None.
    text_align : {"start", "center", "end"}, optional
        Placement of the lines across `width`. Defaults to "start".

    Examples
    --------
    >>> import svgwriter as svg
    >>> heading = svg.charts.Title("Revenue", subtitle="2026, by quarter")
    >>> [line.text_content for line in heading.find_all("text")]
    ['Revenue', '2026, by quarter']
    """

    title: str
    subtitle: str | None = None
    width: float | None = None
    text_align: str = "start"

    def _lines(self) -> list[tuple[str, str, float]]:
        size = font_size("chart.title")
        lines = [(str(self.title), "chart.title", size * 0.85)]
        if self.subtitle:
            lines.append((str(self.subtitle), "chart.subtitle", size + dimension("title.gap") + font_size("chart.subtitle") * 0.8))
        return lines

    def _width(self) -> float:
        if self.width is not None:
            return float(self.width)
        return max(text_width(words, name) for words, name, _ in self._lines())

    def draw(self) -> list[Element]:
        """The title line and the subtitle line.

        Returns
        -------
        list of Element
            The text elements.

        Examples
        --------
        >>> import svgwriter as svg
        >>> title = svg.charts.Title("Sales")
        >>> len(title.draw())
        1
        """
        if self.text_align not in TITLE_ALIGNS:
            raise ValueError(f"unknown title text_align {self.text_align!r}: use {one_of(TITLE_ALIGNS)}")
        x = {"start": 0.0, "center": self._width() / 2, "end": self._width()}[self.text_align]
        anchor = "middle" if self.text_align == "center" else self.text_align
        return [text(words, x, y, name, anchor) for words, name, y in self._lines()]

    def _layout_bbox(self) -> BBox:
        lines = self._lines()
        height = lines[-1][2] + font_size(lines[-1][1]) * 0.25
        return box(self, self._width(), height)
