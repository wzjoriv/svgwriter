"""
Where a ray from a point leaves an outline: the point of path data at an angle.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Final

from ..._internal._lazy import lazy_numpy
from ..transform.matrix import Point
from .arc import CenterArc, endpoint_to_center
from .commands import ArcTo, ClosePath, CurveTo, LineTo, MoveTo, QuadTo

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    import numpy as np

    from .data import PathData
else:
    np = lazy_numpy(globals())

__all__ = ["farthest_hit", "ray_direction"]

PARAMETER_SLACK: Final = 1e-9
"""Curve parameters this far outside 0..1 still count, so a ray through a segment's end is not missed."""
IMAGINARY: Final = 1e-9
"""Roots with an imaginary part below this are real."""


def ray_direction(degrees: float) -> Point:
    """The unit vector at *degrees* (0 along +x, 90 along +y), exact on quarter turns."""
    from ..units.angles import Angle

    return Point(1.0, 0.0).rotate(Angle(degrees, "deg"))


def farthest_hit(data: PathData, origin: Point, direction: Point) -> Point | None:
    """The point of *data* farthest along the ray from *origin* in the unit *direction*, or None if it misses.

    Every segment is cut exactly: lines, quadratic and cubic curves by their polynomial roots, arcs on their
    ellipse. The farthest hit is where the ray leaves the outline for good; it is given on the ray itself, so
    a ray along an axis stays on that axis.
    """
    normal = Point(-direction.y, direction.x)
    best: float | None = None
    for point in _crossings(data, origin, normal):
        reach = (point.x - origin.x) * direction.x + (point.y - origin.y) * direction.y
        if reach >= -PARAMETER_SLACK and (best is None or reach > best):
            best = reach
    if best is None:
        return None
    reach = max(best, 0.0)
    return Point(origin.x + direction.x * reach, origin.y + direction.y * reach)


def _crossings(data: PathData, origin: Point, normal: Point) -> Iterator[Point]:
    """Every point of *data* on the line through *origin* across *normal*."""

    def side(p: Point) -> float:
        return (p.x - origin.x) * normal.x + (p.y - origin.y) * normal.y

    current = start = Point(0.0, 0.0)
    for command in data.normalize():
        if isinstance(command, MoveTo):
            current = start = Point(command.x, command.y)
            continue
        end = start if isinstance(command, ClosePath) else Point(command.x, command.y)  # type: ignore[attr-defined]
        if isinstance(command, (LineTo, ClosePath)):
            yield from _line(current, end, side)
        elif isinstance(command, CurveTo):
            controls = (current, Point(command.x1, command.y1), Point(command.x2, command.y2), end)
            yield from _bezier(controls, side)
        elif isinstance(command, QuadTo):
            yield from _bezier((current, Point(command.x1, command.y1), end), side)
        elif isinstance(command, ArcTo):
            arc = endpoint_to_center(current, end, command.rx, command.ry, command.rotation, command.large_arc,
                                     command.sweep)
            yield from (_line(current, end, side) if arc is None else _arc(arc, origin, normal))
        current = end


def _line(a: Point, b: Point, side: Callable[[Point], float]) -> Iterator[Point]:
    sa, sb = side(a), side(b)
    if sa == sb:
        if sa == 0:
            yield from (a, b)
        return
    t = sa / (sa - sb)
    if -PARAMETER_SLACK <= t <= 1 + PARAMETER_SLACK:
        yield Point(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t)


def _bezier(controls: tuple[Point, ...], side: Callable[[Point], float]) -> Iterator[Point]:
    """Crossings of a quadratic or cubic Bezier, from the roots of its signed distance to the line."""
    degree = len(controls) - 1
    values = [side(p) for p in controls]
    weights = [math.comb(degree, i) for i in range(degree + 1)]
    coefficients = [0.0] * (degree + 1)
    for i, (weight, value) in enumerate(zip(weights, values, strict=True)):
        for k in range(degree - i + 1):
            coefficients[i + k] += weight * value * math.comb(degree - i, k) * (-1) ** k
    if not any(coefficients[1:]):
        if coefficients[0] == 0:
            yield from (controls[0], controls[-1])
        return
    for root in np.roots(coefficients[::-1]):
        if abs(root.imag) > IMAGINARY or not -PARAMETER_SLACK <= root.real <= 1 + PARAMETER_SLACK:
            continue
        t = min(max(float(root.real), 0.0), 1.0)
        u = 1.0 - t
        blend = [weight * u ** (degree - i) * t**i for i, weight in enumerate(weights)]
        yield Point(sum(b * p.x for b, p in zip(blend, controls, strict=True)),
                    sum(b * p.y for b, p in zip(blend, controls, strict=True)))


def _arc(arc: CenterArc, origin: Point, normal: Point) -> Iterator[Point]:
    """Crossings of an arc: the angles where its ellipse meets the line, kept when they lie in its sweep."""
    phi = math.radians(arc.rotation)
    cos_phi, sin_phi = math.cos(phi), math.sin(phi)
    across_x = arc.rx * (cos_phi * normal.x + sin_phi * normal.y)
    across_y = arc.ry * (-sin_phi * normal.x + cos_phi * normal.y)
    offset = (arc.cx - origin.x) * normal.x + (arc.cy - origin.y) * normal.y
    reach = math.hypot(across_x, across_y)
    if reach == 0 or abs(offset) > reach * (1 + PARAMETER_SLACK):
        return
    turn, spread = math.atan2(across_y, across_x), math.acos(max(-1.0, min(1.0, -offset / reach)))
    for angle in {turn + spread, turn - spread}:
        t = ((angle - arc.start_angle) / arc.sweep) % (2 * math.pi / abs(arc.sweep)) if arc.sweep else -1.0
        if -PARAMETER_SLACK <= t <= 1 + PARAMETER_SLACK:
            yield arc.at(min(max(t, 0.0), 1.0))
