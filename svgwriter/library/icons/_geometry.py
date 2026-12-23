"""
Outline geometry for the built-in icons: arcs and lines that can be trimmed where a front shape hides them.

An outline is a list of segments. :func:`trim` drops the parts a front shape covers (a point test), so a
sun behind a cloud keeps a clean gap, and :func:`path_data` writes what is left as path data.
"""

from __future__ import annotations

import itertools
import math
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from ._constants import GAP, SAMPLES

__all__ = ["Arc", "Cloud", "Cubic", "Segment", "Straight", "arrowhead", "box", "circle", "circle_points", "crescent", "crossings",
           "inside_polygon", "near_polygon", "near_polyline", "number", "path_data", "polygon", "polyline", "reverse", "rotated",
           "subtract", "transformed", "trim"]

Hidden = Callable[[float, float], bool]
"""Whether a front shape covers the point ``(x, y)``."""

_BISECTIONS = 24
_CLOSE = 1e-6


def number(value: float) -> str:
    """*value* written with at most two decimals and no trailing zeros."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


@dataclass(frozen=True)
class Straight:
    """A line from ``(x0, y0)`` to ``(x1, y1)``."""

    x0: float
    y0: float
    x1: float
    y1: float

    def at(self, t: float) -> tuple[float, float]:
        return self.x0 + (self.x1 - self.x0) * t, self.y0 + (self.y1 - self.y0) * t

    def part(self, t0: float, t1: float) -> Straight:
        return Straight(*self.at(t0), *self.at(t1))

    def command(self) -> str:
        return f"L{number(self.x1)} {number(self.y1)}"


@dataclass(frozen=True)
class Arc:
    """Part of the circle around ``(cx, cy)``, from angle *start* to *end* in radians (y down, so a growing angle turns clockwise)."""

    cx: float
    cy: float
    r: float
    start: float
    end: float

    def at(self, t: float) -> tuple[float, float]:
        angle = self.start + (self.end - self.start) * t
        return self.cx + self.r * math.cos(angle), self.cy + self.r * math.sin(angle)

    def part(self, t0: float, t1: float) -> Arc:
        span = self.end - self.start
        return Arc(self.cx, self.cy, self.r, self.start + span * t0, self.start + span * t1)

    def command(self) -> str:
        span = self.end - self.start
        if abs(span) >= math.tau - _CLOSE:
            return self.part(0, 0.5).command() + self.part(0.5, 1).command()
        x, y = self.at(1)
        large = int(abs(span) > math.pi)
        sweep = int(span > 0)
        return f"A{number(self.r)} {number(self.r)} 0 {large} {sweep} {number(x)} {number(y)}"


@dataclass(frozen=True)
class Cubic:
    """A cubic Bézier curve from ``(x0, y0)`` to ``(x3, y3)`` with control points ``(x1, y1)`` and ``(x2, y2)``."""

    x0: float
    y0: float
    x1: float
    y1: float
    x2: float
    y2: float
    x3: float
    y3: float

    def at(self, t: float) -> tuple[float, float]:
        u = 1 - t
        a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
        return (a * self.x0 + b * self.x1 + c * self.x2 + d * self.x3,
                a * self.y0 + b * self.y1 + c * self.y2 + d * self.y3)

    def part(self, t0: float, t1: float) -> Cubic:
        head = self._split(t1)[0] if t1 < 1 else self
        if t0 <= 0:
            return head
        return head._split(t0 / t1)[1] if t1 > 0 else head

    def _split(self, t: float) -> tuple[Cubic, Cubic]:
        """The curve cut in two at *t* (de Casteljau)."""
        def mix(p: tuple[float, float], q: tuple[float, float]) -> tuple[float, float]:
            return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t

        p0, p1, p2, p3 = (self.x0, self.y0), (self.x1, self.y1), (self.x2, self.y2), (self.x3, self.y3)
        a, b, c = mix(p0, p1), mix(p1, p2), mix(p2, p3)
        d, e = mix(a, b), mix(b, c)
        f = mix(d, e)
        return Cubic(*p0, *a, *d, *f), Cubic(*f, *e, *c, *p3)

    def command(self) -> str:
        return "C" + " ".join(number(value) for value in (self.x1, self.y1, self.x2, self.y2, self.x3, self.y3))


Segment = Straight | Arc | Cubic


def path_data(segments: Iterable[Segment], *, closed: bool = False) -> str:
    """Path data through *segments*, starting a new subpath wherever one does not meet the last."""
    commands: list[str] = []
    last: tuple[float, float] | None = None
    first: tuple[float, float] | None = None
    for segment in segments:
        x, y = segment.at(0)
        if last is None or math.dist(last, (x, y)) > _CLOSE * 1000:
            commands.append(f"M{number(x)} {number(y)}")
            first = (x, y)
        commands.append(segment.command())
        last = segment.at(1)
    if closed and first is not None:
        commands.append("Z")
    return "".join(commands)


def trim(segments: Iterable[Segment], hidden: Hidden) -> list[Segment]:
    """*segments* without the stretches *hidden* covers, each boundary found by bisection."""
    kept: list[Segment] = []
    for segment in segments:
        steps = [index / SAMPLES for index in range(SAMPLES + 1)]
        shown = [not hidden(*segment.at(t)) for t in steps]
        start: float | None = 0.0 if shown[0] else None
        for index in range(1, len(steps)):
            if shown[index] == shown[index - 1]:
                continue
            edge = _edge(segment, hidden, steps[index - 1], steps[index])
            if shown[index]:
                start = edge
            elif start is not None:
                kept.append(segment.part(start, edge))
                start = None
        if start is not None:
            kept.append(segment.part(start, 1.0))
    return kept


def _edge(segment: Segment, hidden: Hidden, low: float, high: float) -> float:
    """Where *segment* crosses the edge of the hidden region between *low* and *high*."""
    low_hidden = hidden(*segment.at(low))
    for _ in range(_BISECTIONS):
        middle = (low + high) / 2
        if hidden(*segment.at(middle)) == low_hidden:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def circle_points(cx: float, cy: float, radius: float, count: int, *, turn: float = 0.0) -> list[tuple[float, float]]:
    """*count* points evenly around a circle, the first straight up, turned by *turn* radians."""
    return [(cx + radius * math.sin(turn + math.tau * index / count), cy - radius * math.cos(turn + math.tau * index / count))
            for index in range(count)]


def polygon(points: Sequence[tuple[float, float]]) -> str:
    """Closed path data through *points*."""
    head, *rest = points
    return f"M{number(head[0])} {number(head[1])}" + "".join(f"L{number(x)} {number(y)}" for x, y in rest) + "Z"


def _angle(cx: float, cy: float, point: tuple[float, float], after: float) -> float:
    """The angle of *point* around ``(cx, cy)``, the first one greater than *after*."""
    angle = math.atan2(point[1] - cy, point[0] - cx)
    while angle <= after:
        angle += math.tau
    while angle - math.tau > after:
        angle -= math.tau
    return angle


@dataclass(frozen=True)
class Cloud:
    """A cloud of three puffs on a flat base: a small left puff, a tall middle one and a right one.

    The left and right puffs sit on the base line *base*; *left* and *right* are their radii, centered at
    *left_x* and *right_x*. The middle puff is the circle at ``(middle_x, middle_y)`` with radius *middle*.
    """

    left_x: float
    left: float
    middle_x: float
    middle_y: float
    middle: float
    right_x: float
    right: float
    base: float

    @property
    def circles(self) -> tuple[tuple[float, float, float], ...]:
        return ((self.left_x, self.base - self.left, self.left), (self.middle_x, self.middle_y, self.middle),
                (self.right_x, self.base - self.right, self.right))

    def segments(self) -> list[Segment]:
        """The outline, clockwise from the bottom of the left puff."""
        first, middle, last = self.circles
        one, two = crossings(first, middle)[0], crossings(middle, last)[0]
        down = math.pi / 2
        a1 = _angle(first[0], first[1], one, down)
        b0 = _angle(middle[0], middle[1], one, -math.pi)
        b1 = _angle(middle[0], middle[1], two, b0)
        c0 = _angle(last[0], last[1], two, -math.pi)
        c1 = _angle(last[0], last[1], (last[0], self.base), c0)
        return [Arc(*first, down, a1), Arc(*middle, b0, b1), Arc(*last, c0, c1),
                Straight(self.right_x, self.base, self.left_x, self.base)]

    def data(self) -> str:
        """The closed outline as path data."""
        return path_data(self.segments(), closed=True)

    def grown(self, by: float = GAP) -> Cloud:
        """The cloud *by* larger all round: the same centers, every radius and the base pushed out."""
        return Cloud(self.left_x, self.left + by, self.middle_x, self.middle_y, self.middle + by, self.right_x,
                     self.right + by, self.base + by)

    def covers(self, x: float, y: float) -> bool:
        """Whether ``(x, y)`` is inside the cloud."""
        if any(math.dist((x, y), (cx, cy)) <= r for cx, cy, r in self.circles):
            return True
        top = max(self.base - self.left, self.base - self.right)
        return self.left_x <= x <= self.right_x and top <= y <= self.base


def circle(cx: float, cy: float, radius: float) -> list[Segment]:
    """A whole circle, clockwise from its right."""
    return [Arc(cx, cy, radius, 0.0, math.tau)]


def reverse(segments: Sequence[Segment]) -> list[Segment]:
    """*segments* walked the other way."""
    flipped: list[Segment] = []
    for segment in reversed(segments):
        if isinstance(segment, Arc):
            flipped.append(Arc(segment.cx, segment.cy, segment.r, segment.end, segment.start))
        elif isinstance(segment, Cubic):
            flipped.append(Cubic(segment.x3, segment.y3, segment.x2, segment.y2, segment.x1, segment.y1, segment.x0, segment.y0))
        else:
            flipped.append(Straight(segment.x1, segment.y1, segment.x0, segment.y0))
    return flipped


def _chain(pieces: list[Segment]) -> list[Segment]:
    """The pieces of a trimmed closed outline as one run, starting after the gap."""
    for index, piece in enumerate(pieces):
        if math.dist(pieces[index - 1].at(1), piece.at(0)) > _CLOSE * 1000:
            return pieces[index:] + pieces[:index]
    return pieces


def subtract(loop: Sequence[Segment], inside: Hidden, front: Sequence[Segment], covers: Hidden) -> list[Segment]:
    """The closed outline *loop* with the region *covers* taken out, as one closed run.

    *inside* tells the points of *loop*'s region and *front* is the outline of the region taken out; the
    result follows *loop* outside it, then *front* back inside *loop*. Both are expected to cross twice.
    """
    kept = _chain(trim(loop, covers))
    if not kept:
        return []
    edge = _chain(trim(front, lambda x, y: not inside(x, y)))
    if not edge:
        return kept
    end = kept[-1].at(1)
    if math.dist(edge[-1].at(1), end) < math.dist(edge[0].at(0), end):
        edge = reverse(edge)
    return kept + edge


def inside_polygon(points: Sequence[tuple[float, float]], x: float, y: float) -> bool:
    """Whether ``(x, y)`` is inside the polygon through *points* (even-odd rule)."""
    inside = False
    for (ax, ay), (bx, by) in zip(points, [*points[1:], points[0]], strict=True):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            inside = not inside
    return inside


def near_polygon(points: Sequence[tuple[float, float]], x: float, y: float, distance: float) -> bool:
    """Whether ``(x, y)`` is inside the polygon through *points* or within *distance* of its edges."""
    if inside_polygon(points, x, y):
        return True
    for (ax, ay), (bx, by) in zip(points, [*points[1:], points[0]], strict=True):
        length = (bx - ax) ** 2 + (by - ay) ** 2
        t = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / length)) if length else 0.0
        if math.dist((x, y), (ax + t * (bx - ax), ay + t * (by - ay))) <= distance:
            return True
    return False


def rotated(points: Sequence[tuple[float, float]], quarter_turns: int, *, center: float = 12.0) -> list[tuple[float, float]]:
    """*points* turned clockwise about the grid's center by *quarter_turns* right angles."""
    turned = list(points)
    for _ in range(quarter_turns % 4):
        turned = [(2 * center - y, x) for x, y in turned]
    return turned


def polyline(points: Sequence[tuple[float, float]]) -> str:
    """Open path data through *points*."""
    head, *rest = points
    return f"M{number(head[0])} {number(head[1])}" + "".join(f"L{number(x)} {number(y)}" for x, y in rest)


def crossings(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[tuple[float, float], tuple[float, float]]:
    """Both points where circles *a* and *b* (``(cx, cy, r)``) cross, the upper one first."""
    (ax, ay, ar), (bx, by, br) = a, b
    distance = math.dist((ax, ay), (bx, by))
    along = (ar * ar - br * br + distance * distance) / (2 * distance)
    height = math.sqrt(max(ar * ar - along * along, 0.0))
    mx, my = ax + along * (bx - ax) / distance, ay + along * (by - ay) / distance
    ox, oy = -(by - ay) / distance * height, (bx - ax) / distance * height
    first, second = (mx + ox, my + oy), (mx - ox, my - oy)
    return (first, second) if first[1] <= second[1] else (second, first)


def crescent(outer: tuple[float, float, float], bite: tuple[float, float, float]) -> list[Segment]:
    """The closed outline of the circle *outer* with the circle *bite* taken out of it."""
    return subtract(circle(*outer), lambda x, y: math.dist((x, y), outer[:2]) <= outer[2], circle(*bite),
                    lambda x, y: math.dist((x, y), bite[:2]) <= bite[2])


def arrowhead(x: float, y: float, heading: float, length: float = 4.5) -> str:
    """Open path data for an arrowhead with its tip at ``(x, y)``, pointing along *heading* radians."""
    arms = [(x - length * math.cos(heading + turn), y - length * math.sin(heading + turn)) for turn in (-math.pi / 4, math.pi / 4)]
    return polyline([arms[0], (x, y), arms[1]])


def box(x: float, y: float, width: float, height: float, radius: float = 2.0) -> list[Segment]:
    """A rectangle with round corners of *radius*, clockwise from the end of its top left corner."""
    right, bottom = x + width, y + height
    quarter = math.pi / 2
    return [Straight(x + radius, y, right - radius, y), Arc(right - radius, y + radius, radius, -quarter, 0.0),
            Straight(right, y + radius, right, bottom - radius), Arc(right - radius, bottom - radius, radius, 0.0, quarter),
            Straight(right - radius, bottom, x + radius, bottom), Arc(x + radius, bottom - radius, radius, quarter, math.pi),
            Straight(x, bottom - radius, x, y + radius), Arc(x + radius, y + radius, radius, math.pi, 3 * quarter)]


def near_polyline(points: Sequence[tuple[float, float]], distance: float) -> Hidden:
    """The test of whether a point lies within *distance* of the open line through *points*."""
    def near(x: float, y: float) -> bool:
        for (ax, ay), (bx, by) in itertools.pairwise(points):
            length = (bx - ax) ** 2 + (by - ay) ** 2
            t = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / length)) if length else 0.0
            if math.dist((x, y), (ax + t * (bx - ax), ay + t * (by - ay))) <= distance:
                return True
        return False

    return near


_NUMBER = re.compile(r"-?\d+\.\d+")


def transformed(data: str, transform: str) -> str:
    """Path data *data* moved by the SVG *transform* (``"rotate(45 12 12)"``), written with two decimals at most."""
    from ...model.pathdata.data import PathData

    moved = str(PathData(data).transformed(transform))
    return _NUMBER.sub(lambda found: number(float(found.group())), moved)
