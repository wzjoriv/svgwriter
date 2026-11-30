"""
Outlines of PowerPoint preset shapes with curves or several parts: clouds, callouts and flowchart shapes.

The geometry follows the DrawingML preset shape definitions (ECMA-376, ``presetShapeDefinitions``): arcs are
given by radii and start and sweep angles, paths live in their own reference box and are scaled onto the shape.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

__all__ = ["preset_data"]

Adjust = dict[str, float]

_CLOUD_START = (3900, 14370)
_CLOUD_ARCS = (
    (6753, 9190, -11429249, 7426832), (5333, 7267, -8646143, 5396714), (4365, 5945, -8748475, 5983381),
    (4857, 6595, -7859164, 7034504), (5333, 7273, -4722533, 6541615), (6775, 9220, -2776035, 7816140),
    (5785, 7867, 37501, 6842000), (6752, 9215, 1347096, 6910353), (7720, 10543, 3974558, 4542661),
    (4360, 5918, -16496525, 8804134), (4345, 5945, -14809710, 9151131),
)
_CLOUD_BOX = 43200
_ANGLE_UNIT = 60000.0
_BUBBLES = ((0.09, 0.45), (0.05, 1.0))


class _Pen:
    """Draws on a shape's box in a reference grid (``ref``) that is scaled onto it."""

    def __init__(self, box: tuple[float, float, float, float]) -> None:
        from ...._internal._pathbuilder import PathBuilder

        self.builder = PathBuilder()
        self.parts: list[Any] = []
        self.left, self.top, self.width, self.height = box
        self.sx = self.sy = 1.0
        self.at = (0.0, 0.0)

    def ref(self, width: float, height: float) -> _Pen:
        """Switch to a reference grid of *width* by *height* units spanning the box."""
        self.sx, self.sy = self.width / width, self.height / height
        return self

    def _map(self, x: float, y: float) -> tuple[float, float]:
        return self.left + x * self.sx, self.top + y * self.sy

    def move(self, x: float, y: float) -> _Pen:
        self.builder.move_to(*self._map(x, y))
        self.at = (x, y)
        return self

    def line(self, x: float, y: float) -> _Pen:
        self.builder.line_to(*self._map(x, y))
        self.at = (x, y)
        return self

    def polygon(self, points: list[tuple[float, float]]) -> _Pen:
        self.move(*points[0])
        for point in points[1:]:
            self.line(*point)
        return self.close()

    def cubic(self, x1: float, y1: float, x2: float, y2: float, x: float, y: float) -> _Pen:
        self.builder.curve_to(*self._map(x1, y1), *self._map(x2, y2), *self._map(x, y))
        self.at = (x, y)
        return self

    def arc(self, rx: float, ry: float, start: float, sweep: float) -> _Pen:
        """DrawingML ``arcTo``: from the current point, an ellipse arc of *sweep* degrees clockwise from *start*."""
        t0 = _parametric(rx, ry, math.radians(start))
        centre_x, centre_y = self.at[0] - rx * math.cos(t0), self.at[1] - ry * math.sin(t0)
        t1 = _parametric(rx, ry, math.radians(start + sweep))
        end = (centre_x + rx * math.cos(t1), centre_y + ry * math.sin(t1))
        self.builder.arc_to(rx * self.sx, ry * self.sy, 0, abs(sweep) > 180, sweep > 0, *self._map(*end))
        self.at = end
        return self

    def ellipse(self, cx: float, cy: float, rx: float, ry: float) -> _Pen:
        self.move(cx - rx, cy)
        return self.arc(rx, ry, 180, 180).arc(rx, ry, 0, 180).close()

    def close(self) -> _Pen:
        self.builder.close()
        return self

    def separate(self) -> _Pen:
        """Finish the current outline as its own part and start the next, drawn on top of it."""
        from ...._internal._pathbuilder import PathBuilder

        self.parts.append(self.builder)
        self.builder = PathBuilder()
        return self


def _parametric(rx: float, ry: float, angle: float) -> float:
    """The ellipse parameter of the point seen at *angle* from the centre."""
    return math.atan2(rx * math.sin(angle), ry * math.cos(angle))


def _cloud(pen: _Pen) -> _Pen:
    pen.ref(_CLOUD_BOX, _CLOUD_BOX).move(*_CLOUD_START)
    for rx, ry, start, sweep in _CLOUD_ARCS:
        pen.arc(rx, ry, start / _ANGLE_UNIT, sweep / _ANGLE_UNIT)
    return pen.close()


def _tip(pen: _Pen, a: Adjust) -> tuple[float, float]:
    return pen.width / 2 + pen.width * a.get("adj1", -0.20833), pen.height / 2 + pen.height * a.get("adj2", 0.625)


def _wedge_box(pen: _Pen, a: Adjust, radius: float) -> _Pen:
    """A rectangle, its corners rounded by *radius*, with a pointer from the nearest side to the tip."""
    w, h = pen.width, pen.height
    x_tip, y_tip = _tip(pen, a)
    dx, dy = x_tip - w / 2, y_tip - h / 2
    vertical = abs(dy) - abs(dx * h / w) > 0
    x1, x2 = w * (7 if dx > 0 else 2) / 12, w * (10 if dx > 0 else 5) / 12
    y1, y2 = h * (7 if dy > 0 else 2) / 12, h * (10 if dy > 0 else 5) / 12
    tip = (x_tip, y_tip)
    u = radius
    pen.move(0, u)
    if u:
        pen.arc(u, u, 180, 90)
    for point in ([(x1, 0), tip, (x2, 0)] if vertical and dy < 0 else []):
        pen.line(*point)
    pen.line(w - u, 0)
    if u:
        pen.arc(u, u, 270, 90)
    for point in ([(w, y1), tip, (w, y2)] if not vertical and dx > 0 else []):
        pen.line(*point)
    pen.line(w, h - u)
    if u:
        pen.arc(u, u, 0, 90)
    for point in ([(x2, h), tip, (x1, h)] if vertical and dy > 0 else []):
        pen.line(*point)
    pen.line(u, h)
    if u:
        pen.arc(u, u, 90, 90)
    for point in ([(0, y2), tip, (0, y1)] if not vertical and dx < 0 else []):
        pen.line(*point)
    return pen.close()


def _wedge_ellipse(pen: _Pen, a: Adjust) -> _Pen:
    """An ellipse with a gap of 22 degrees towards the tip, closed through it."""
    w, h = pen.width, pen.height
    x_tip, y_tip = _tip(pen, a)
    direction = math.atan2((y_tip - h / 2) * w, (x_tip - w / 2) * h)
    ends = [(w / 2 + w / 2 * math.cos(direction + gap), h / 2 + h / 2 * math.sin(direction + gap))
            for gap in (math.radians(11), math.radians(-11))]
    start, finish = (math.degrees(math.atan2(y - h / 2, x - w / 2)) for x, y in ends)
    pen.move(*ends[0]).arc(w / 2, h / 2, start, (finish - start) % 360)
    return pen.line(x_tip, y_tip).close()


def _cloud_callout(pen: _Pen, a: Adjust) -> _Pen:
    """The cloud with two bubbles trailing from it to the tip (the bubble sizes are approximate)."""
    w, h = pen.width, pen.height
    x_tip, y_tip = _tip(pen, a)
    _cloud(pen).ref(w, h)
    dx, dy = x_tip - w / 2, y_tip - h / 2
    reach = math.hypot(dx / (w / 2), dy / (h / 2)) or 1.0
    edge = (w / 2 + dx / reach, h / 2 + dy / reach)
    size = min(w, h)
    for radius, share in _BUBBLES:
        pen.ellipse(edge[0] + (x_tip - edge[0]) * share, edge[1] + (y_tip - edge[1]) * share, size * radius, size * radius)
    return pen


def _document(pen: _Pen, a: Adjust) -> _Pen:
    return pen.ref(21600, 21600).move(0, 0).line(21600, 0).line(21600, 17322).cubic(
        10800, 17322, 10800, 23922, 0, 20172).close()


def _multidocument(pen: _Pen, a: Adjust) -> _Pen:
    """Three pages, back (top right) to front (bottom left), each its own part so a page hides the outlines behind it."""
    pen.ref(21600, 21600)
    pen.move(2972, 1815).line(2972, 0).line(21600, 0).line(21600, 14392).cubic(
        20800, 14392, 20000, 14467, 20000, 14467).close()
    pen.separate()
    pen.move(1532, 3675).line(1532, 1815).line(20000, 1815).line(20000, 16252).cubic(
        19298, 16252, 18595, 16352, 18595, 16352).close()
    pen.separate()
    return pen.move(0, 3675).line(18595, 3675).line(18595, 18022).cubic(10800, 17322, 10800, 23922, 0, 20172).close()


def _terminator(pen: _Pen, a: Adjust) -> _Pen:
    pen.ref(21600, 21600).move(3475, 0).line(18125, 0).arc(3475, 10800, 270, 180)
    return pen.line(3475, 21600).arc(3475, 10800, 90, 180).close()


def _delay(pen: _Pen, a: Adjust) -> _Pen:
    return pen.ref(21600, 21600).move(0, 0).line(10800, 0).arc(10800, 10800, 270, 180).line(0, 21600).close()


def _display(pen: _Pen, a: Adjust) -> _Pen:
    pen.ref(21600, 21600).move(0, 10800).line(3600, 0).line(17800, 0).arc(3800, 10800, 270, 180)
    return pen.line(3600, 21600).close()


def _predefined(pen: _Pen, a: Adjust) -> _Pen:
    pen.ref(8, 1).polygon([(0, 0), (8, 0), (8, 1), (0, 1)])
    return pen.move(1, 0).line(1, 1).move(7, 0).line(7, 1)


def _sort(pen: _Pen, a: Adjust) -> _Pen:
    return pen.ref(2, 2).polygon([(1, 0), (2, 1), (1, 2), (0, 1)]).move(0, 1).line(2, 1)


def _or(pen: _Pen, a: Adjust) -> _Pen:
    w, h = pen.width, pen.height
    return pen.ellipse(w / 2, h / 2, w / 2, h / 2).move(w / 2, 0).line(w / 2, h).move(0, h / 2).line(w, h / 2)


def _summing(pen: _Pen, a: Adjust) -> _Pen:
    w, h = pen.width, pen.height
    ix, iy = w / 2 * math.cos(math.pi / 4), h / 2 * math.sin(math.pi / 4)
    pen.ellipse(w / 2, h / 2, w / 2, h / 2)
    return pen.move(w / 2 - ix, h / 2 - iy).line(w / 2 + ix, h / 2 + iy).move(w / 2 + ix, h / 2 - iy).line(
        w / 2 - ix, h / 2 + iy)


def _disk(pen: _Pen, a: Adjust) -> _Pen:
    pen.ref(6, 6).move(0, 1).arc(3, 1, 180, 180).line(6, 5).arc(3, 1, 0, 180).close()
    return pen.move(0, 1).arc(3, 1, 180, -180)


def _tape(pen: _Pen, a: Adjust) -> _Pen:
    pen.ref(20, 20).move(0, 2).arc(5, 2, 180, -180).arc(5, 2, 180, 180).line(20, 18)
    return pen.arc(5, 2, 0, -180).arc(5, 2, 0, 180).close()


_CURVED: dict[str, Callable[[_Pen, Adjust], _Pen]] = {
    "cloud": lambda pen, a: _cloud(pen),
    "cloudCallout": _cloud_callout,
    "wedgeRectCallout": lambda pen, a: _wedge_box(pen, a, 0.0),
    "wedgeRoundRectCallout": lambda pen, a: _wedge_box(pen, a, min(pen.width, pen.height) * a.get("adj3", 0.16667)),
    "wedgeEllipseCallout": _wedge_ellipse,
    "flowChartProcess": lambda pen, a: pen.polygon([(0, 0), (pen.width, 0), (pen.width, pen.height), (0, pen.height)]),
    "flowChartAlternateProcess": lambda pen, a: _wedge_box(pen, {"adj1": 0, "adj2": 0}, min(pen.width, pen.height) / 6),
    "flowChartTerminator": _terminator,
    "flowChartDocument": _document,
    "flowChartMultidocument": _multidocument,
    "flowChartPredefinedProcess": _predefined,
    "flowChartConnector": lambda pen, a: pen.ellipse(pen.width / 2, pen.height / 2, pen.width / 2, pen.height / 2),
    "flowChartDelay": _delay,
    "flowChartDisplay": _display,
    "flowChartSort": _sort,
    "flowChartOr": _or,
    "flowChartSummingJunction": _summing,
    "flowChartMagneticDisk": _disk,
    "flowChartPunchedTape": _tape,
}


def preset_data(name: str, left: float, top: float, width: float, height: float, adjust: Adjust | None = None) -> Any:
    """Path data of a cloud, callout or flowchart preset in a box, or None when *name* is not one of them.

    A shape of several overlapping pieces (``flowChartMultidocument``) gives a list of path data, back to
    front, so each piece can be filled and stroked on its own. *adjust* holds the shape's adjust-handle
    values as fractions (the callout tip is ``adj1``, ``adj2``).

    Examples
    --------
    >>> preset_data("cloud", 0, 0, 10, 4) is not None
    True
    >>> preset_data("star7", 0, 0, 10, 4) is None
    True
    >>> len(preset_data("flowChartMultidocument", 0, 0, 10, 4))
    3
    """
    build = _CURVED.get(name)
    if build is None:
        return None
    pen = build(_Pen((left, top, width, height)), adjust or {})
    if not pen.parts:
        return pen.builder.build()
    return [part.build() for part in (*pen.parts, pen.builder)]
