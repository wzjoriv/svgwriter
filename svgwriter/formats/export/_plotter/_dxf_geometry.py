"""
DXF geometry: polyline vertices and bulges, ellipses, splines and hatch boundaries as points (mm, y up).
"""

from __future__ import annotations

import math

from ._cnc_read import _arc, _bulge
from ._constants import SPLINE_STEPS

__all__ = ["bulged", "ellipse_points", "hatch_loops", "spline_points", "vertices"]

Point = tuple[float, float]
Pairs = list[tuple[int, str]]


def vertices(fields: Pairs, x_code: int) -> list[tuple[float, float, float]]:
    """The ``(x, y, bulge)`` of each vertex of a polyline's fields."""
    found: list[list[float]] = []
    for code, value in fields:
        if code == x_code:
            found.append([float(value), 0.0, 0.0])
        elif code == x_code + 10 and found:
            found[-1][1] = float(value)
        elif code == 42 and found:
            found[-1][2] = float(value)
    return [(x, y, bulge) for x, y, bulge in found]


def bulged(corners: list[tuple[float, float, float]], closed: bool) -> list[Point]:
    """Points along a polyline whose ``(x, y, bulge)`` corners may start arcs (a bulge is the tangent of a
    quarter of the arc's angle, positive counter-clockwise).

    Examples
    --------
    A bulge of 1 is a half circle; counter-clockwise from (0, 0) to (2, 0) it dips to y = -1:

    >>> points = bulged([(0, 0, 1.0), (2, 0, 0.0)], False)
    >>> points[0], tuple(round(v, 3) for v in points[-1]), round(min(y for _, y in points), 3)
    ((0, 0), (2.0, 0.0), -1.0)
    """
    points = [(corners[0][0], corners[0][1])] if corners else []
    ring = corners + corners[:1] if closed else corners
    for (x, y, bulge), (nx, ny, _) in zip(ring, ring[1:], strict=False):
        points += _bulge((x, y), (nx, ny), bulge)
    return points


def ellipse_points(cx: float, cy: float, mx: float, my: float, ratio: float, start: float,
                   end: float) -> tuple[list[Point], bool]:
    """Points along a DXF ellipse (center, major axis end, minor-to-major ratio, start and end parameters in
    radians) and whether it is whole."""
    while end <= start:
        end += math.tau
    steps = max(8, math.ceil(math.degrees(end - start) / 5))
    points = [(cx + mx * math.cos(t) - my * ratio * math.sin(t), cy + my * math.cos(t) + mx * ratio * math.sin(t))
              for t in (start + (end - start) * i / steps for i in range(steps + 1))]
    return points, math.isclose(end - start, math.tau)


def spline_points(values: dict[int, list[str]], fields: Pairs) -> tuple[list[Point], bool]:
    """Points along a DXF ``SPLINE`` (a rational B-spline), or through its fit points when it has no controls."""
    degree = int(float(values.get(71, ["3"])[0]))
    knots = [float(v) for v in values.get(40, [])]
    controls = [(x, y) for x, y, _ in vertices(fields, 10)]
    weights = [float(v) for v in values.get(41, [])] or [1.0] * len(controls)
    closed = int(float(values.get(70, ["0"])[0])) & 1 == 1
    if len(controls) < 2 or len(knots) != len(controls) + degree + 1:
        fit = [(x, y) for x, y, _ in vertices(fields, 11)]
        return (_through(fit) if len(fit) > 2 else fit or controls), closed
    points = []
    low, high = knots[degree], knots[len(controls)]
    spans = max(1, len(controls) - degree) * SPLINE_STEPS
    for i in range(spans + 1):
        points.append(_de_boor(low + (high - low) * i / spans, degree, knots, controls, weights))
    return points, closed


def hatch_loops(fields: Pairs) -> list[list[Point]]:
    """The boundary loops of a ``HATCH`` made of polylines or of line and arc edges."""
    loops: list[list[Point]] = []
    index = 0
    while index < len(fields):
        code, value = fields[index]
        if code != 92:
            index += 1
            continue
        flags = int(float(value))
        index += 1
        points: list[Point] = []
        if flags & 2:
            corners: list[tuple[float, float, float]] = []
            while index < len(fields) and fields[index][0] != 97:
                code, value = fields[index]
                if code == 10:
                    corners.append((float(value), 0.0, 0.0))
                elif code == 20 and corners:
                    corners[-1] = (corners[-1][0], float(value), 0.0)
                elif code == 42 and corners:
                    corners[-1] = (corners[-1][0], corners[-1][1], float(value))
                index += 1
            points = bulged(corners, True)
        else:
            edges: dict[int, float] = {}
            while index < len(fields) and fields[index][0] not in (97, 92):
                code, value = fields[index]
                if code == 72 and edges:
                    points += _edge(edges)
                    edges = {}
                if code in (72, 10, 20, 11, 21, 40, 50, 51, 73):
                    edges[code] = float(value)
                index += 1
            if edges:
                points += _edge(edges)
        if len(points) >= 3:
            loops.append(points)
    return loops


def _through(points: list[Point]) -> list[Point]:
    """Points along a smooth curve through *points* (a Catmull-Rom spline), for a spline given by fit points."""
    found = points[:1]
    for index in range(len(points) - 1):
        p0, p1 = points[max(index - 1, 0)], points[index]
        p2, p3 = points[index + 1], points[min(index + 2, len(points) - 1)]
        for step in range(1, SPLINE_STEPS + 1):
            t = step / SPLINE_STEPS
            found.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                                      + (3 * b - a - 3 * c + d) * t ** 3)
                               for a, b, c, d in zip(p0, p1, p2, p3, strict=True)))  # type: ignore[arg-type]
    return found


def _de_boor(t: float, degree: int, knots: list[float], controls: list[Point], weights: list[float]) -> Point:
    span = degree
    while span < len(controls) - 1 and t >= knots[span + 1]:
        span += 1
    d = [(controls[j][0] * weights[j], controls[j][1] * weights[j], weights[j])
         for j in range(span - degree, span + 1)]
    for r in range(1, degree + 1):
        for j in range(degree, r - 1, -1):
            left, right = knots[j + span - degree], knots[j + 1 + span - r]
            alpha = 0.0 if right == left else (t - left) / (right - left)
            d[j] = tuple((1 - alpha) * a + alpha * b for a, b in zip(d[j - 1], d[j], strict=True))  # type: ignore[assignment]
    x, y, w = d[degree]
    return (x / w, y / w) if w else (x, y)


def _edge(edge: dict[int, float]) -> list[Point]:
    """The points of one hatch boundary edge: a line or a circular arc (others by their ends)."""
    if edge.get(72) == 2 and 40 in edge:
        start, end = edge.get(50, 0.0), edge.get(51, 360.0)
        if not edge.get(73, 1):
            start, end = -end, -start
        return _arc(edge.get(10, 0.0), edge.get(20, 0.0), edge[40], start, end)
    return [(edge.get(10, 0.0), edge.get(20, 0.0)), (edge.get(11, 0.0), edge.get(21, 0.0))]
