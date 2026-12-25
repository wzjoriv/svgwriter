"""
``skia.Path`` and its helpers, kept as Python command lists; CanvasKit is called only to compute.
"""

from __future__ import annotations

import enum
import math
from array import array
from collections.abc import Iterator
from typing import Any, Final

from ._adapter import CLOSE, CONIC, CUBIC, LINE, MOVE, QUAD, VERB_SIZES, Commands, Shape
from ._support import Partial, PartialType, adapter, unsupported
from ._values import Matrix, Point, Rect

__all__ = ["AsWinding", "Op", "Path", "PathDirection", "PathFillType", "PathOp", "Simplify", "commands_of"]

POINT_COUNTS: Final = {MOVE: 1, LINE: 1, QUAD: 2, CONIC: 2, CUBIC: 3, CLOSE: 0}
SEGMENT_MASKS: Final = {LINE: 1, QUAD: 2, CONIC: 4, CUBIC: 8}
MAX_CONIC_POW2: Final = 5
SINGLE: Final = "f"


def _single(*values: float) -> tuple[float, ...]:
    """*values* rounded to single precision, as skia and CanvasKit keep points."""
    return tuple(array(SINGLE, values))


class PathFillType(enum.IntEnum):
    """How a path fills, as ``skia.PathFillType``; CanvasKit has no inverse fills."""

    kWinding = 0
    kEvenOdd = 1
    kInverseWinding = 2
    kInverseEvenOdd = 3


class PathDirection(enum.IntEnum):
    """Which way a contour turns, as ``skia.PathDirection``."""

    kCW = 0
    kCCW = 1


class PathOp(enum.IntEnum):
    """A boolean operation, as ``skia.PathOp``, in CanvasKit's order."""

    kDifference_PathOp = 0
    kIntersect_PathOp = 1
    kUnion_PathOp = 2
    kXOR_PathOp = 3
    kReverseDifference_PathOp = 4


class _Verb(enum.IntEnum):
    kMove_Verb = MOVE
    kLine_Verb = LINE
    kQuad_Verb = QUAD
    kConic_Verb = CONIC
    kCubic_Verb = CUBIC
    kClose_Verb = CLOSE
    kDone_Verb = 6


class _ArcSize(enum.IntEnum):
    kSmall_ArcSize = 0
    kLarge_ArcSize = 1


class _SegmentMask(enum.IntEnum):
    kLine_SegmentMask = 1
    kQuad_SegmentMask = 2
    kConic_SegmentMask = 4
    kCubic_SegmentMask = 8


class _AddPathMode(enum.IntEnum):
    kAppend_AddPathMode = 0
    kExtend_AddPathMode = 1


class Path(Partial):
    """A path as ``skia.Path``: built and read in Python, measured and combined by CanvasKit."""

    __slots__ = ("__weakref__", "_changes", "_coords", "_fill", "_verbs")

    Verb = _Verb
    ArcSize = _ArcSize
    SegmentMask = _SegmentMask
    AddPathMode = _AddPathMode
    kConic_SegmentMask = _SegmentMask.kConic_SegmentMask
    kAppend_AddPathMode = _AddPathMode.kAppend_AddPathMode

    def __init__(self, other: Path | None = None) -> None:
        self._verbs: list[int] = [] if other is None else list(other._verbs)
        self._coords: list[tuple[float, ...]] = [] if other is None else list(other._coords)
        self._fill = PathFillType.kWinding if other is None else other._fill
        self._changes = 0

    @classmethod
    def _of(cls, shape: Shape) -> Path:
        path = cls()
        path._append_commands(shape[0])
        path._fill = PathFillType(shape[1])
        path._changes += 1
        return path

    def _shape(self) -> Shape:
        return commands_of(self), int(self._fill)

    def _append_commands(self, commands: Commands, *, skip_move: bool = False) -> None:
        index = 0
        while index < len(commands):
            verb = int(commands[index])
            size = VERB_SIZES[verb]
            values = tuple(commands[index + 1:index + 1 + size])
            index += 1 + size
            if verb == MOVE and skip_move and index == 1 + size:
                continue
            self._add(verb, values)

    def _add(self, verb: int, values: tuple[float, ...]) -> None:
        if verb == MOVE:
            self.moveTo(*values)
        elif verb == CLOSE:
            self.close()
        else:
            self._segment(verb, values)

    def _inject_move(self) -> None:
        self._changes += 1
        if not self._verbs:
            self._verbs.append(MOVE)
            self._coords.append((0.0, 0.0))
        elif self._verbs[-1] == CLOSE:
            start = self._last_move()
            self._verbs.append(MOVE)
            self._coords.append(start)

    def _segment(self, verb: int, values: tuple[float, ...]) -> None:
        self._inject_move()
        self._verbs.append(verb)
        self._coords.append(values)

    def _last_move(self) -> tuple[float, ...]:
        for verb, values in zip(reversed(self._verbs), reversed(self._coords), strict=True):
            if verb == MOVE:
                return values
        return (0.0, 0.0)

    def _last_point(self) -> tuple[float, float]:
        for verb, values in zip(reversed(self._verbs), reversed(self._coords), strict=True):
            if verb == CLOSE:
                return tuple(self._last_move())  # type: ignore[return-value]
            if verb == CONIC:
                return values[2], values[3]
            return values[-2], values[-1]
        return 0.0, 0.0

    def moveTo(self, x: float, y: float) -> Path:
        """Start a contour at ``(x, y)``; a move right after a move replaces it."""
        self._changes += 1
        if self._verbs and self._verbs[-1] == MOVE:
            self._coords[-1] = _single(x, y)
        else:
            self._verbs.append(MOVE)
            self._coords.append(_single(x, y))
        return self

    def lineTo(self, x: float, y: float) -> Path:
        """Add a line to ``(x, y)``."""
        self._segment(LINE, _single(x, y))
        return self

    def quadTo(self, x1: float, y1: float, x2: float, y2: float) -> Path:
        """Add a quadratic curve."""
        self._segment(QUAD, _single(x1, y1, x2, y2))
        return self

    def conicTo(self, x1: float, y1: float, x2: float, y2: float, w: float) -> Path:
        """Add a conic of weight *w*: a line for no weight, a quadratic for weight 1."""
        if not w > 0:
            return self.lineTo(x2, y2)
        if not math.isfinite(w):
            return self.lineTo(x1, y1).lineTo(x2, y2)
        if w == 1:
            return self.quadTo(x1, y1, x2, y2)
        self._segment(CONIC, _single(x1, y1, x2, y2, w))
        return self

    def cubicTo(self, x1: float, y1: float, x2: float, y2: float, x3: float, y3: float) -> Path:
        """Add a cubic curve."""
        self._segment(CUBIC, _single(x1, y1, x2, y2, x3, y3))
        return self

    def arcTo(self, *args: Any) -> Path:
        """Add an SVG arc: ``arcTo(rx, ry, rotation, ArcSize, PathDirection, x, y)``."""
        if len(args) != 7:
            raise unsupported("Path.arcTo with an oval or tangent")
        rx, ry, rotation, size, direction, x, y = args
        self._inject_move()
        start = self._last_point()
        added = adapter().arc(start, float(rx), float(ry), float(rotation), int(size) == _ArcSize.kLarge_ArcSize,
                              int(direction) == PathDirection.kCW, (float(x), float(y)))
        self._append_commands(added)
        return self

    def close(self) -> Path:
        """Close the current contour."""
        self._changes += 1
        if self._verbs and self._verbs[-1] != CLOSE:
            self._verbs.append(CLOSE)
            self._coords.append(())
        return self

    def reset(self) -> Path:
        """Remove every contour and fill as winding."""
        self._verbs, self._coords, self._fill = [], [], PathFillType.kWinding
        self._changes += 1
        return self

    rewind = reset

    def setFillType(self, fill: PathFillType) -> None:
        """Fill with *fill* from now on."""
        if int(fill) > PathFillType.kEvenOdd:
            raise unsupported("an inverse PathFillType")
        self._fill = PathFillType(int(fill))
        self._changes += 1

    def getFillType(self) -> PathFillType:
        """The fill type."""
        return self._fill

    def isEmpty(self) -> bool:
        """Whether the path has no verbs."""
        return not self._verbs

    def countVerbs(self) -> int:
        """How many verbs the path has."""
        return len(self._verbs)

    def countPoints(self) -> int:
        """How many points the path has, control points included."""
        return sum(POINT_COUNTS[verb] for verb in self._verbs)

    def _points(self) -> Iterator[tuple[float, float]]:
        for verb, values in zip(self._verbs, self._coords, strict=True):
            for index in range(POINT_COUNTS[verb]):
                yield values[2 * index], values[2 * index + 1]

    def getPoint(self, index: int) -> Point:
        """Point *index*, or the origin when there is none."""
        for position, point in enumerate(self._points()):
            if position == index:
                return Point(*point)
        return Point()

    def getPoints(self, count: int | None = None) -> list[Point]:
        """The first *count* points, or all of them."""
        points = [Point(*point) for point in self._points()]
        return points if count is None else points[:count]

    def getSegmentMasks(self) -> int:
        """The kinds of segment the path has, as ``SegmentMask`` bits."""
        mask = 0
        for verb in self._verbs:
            mask |= SEGMENT_MASKS.get(verb, 0)
        return mask

    def getBounds(self) -> Rect:
        """The bounds of every point, control points included."""
        points = list(self._points())
        if not points:
            return Rect()
        xs, ys = [x for x, _ in points], [y for _, y in points]
        return Rect(min(xs), min(ys), max(xs), max(ys))

    def computeTightBounds(self) -> Rect:
        """The bounds of the curves themselves."""
        if not self._verbs:
            return Rect()
        return Rect(*adapter().tight_bounds(self._shape()))

    def contains(self, x: float, y: float) -> bool:
        """Whether ``(x, y)`` is filled."""
        return bool(self._verbs) and adapter().contains(self._shape(), float(x), float(y))

    def addPath(self, source: Path, *args: Any) -> Path:
        """Append *source*, optionally moved by ``(dx, dy)`` or mapped by a matrix."""
        mode = _AddPathMode.kAppend_AddPathMode
        if args and isinstance(args[-1], _AddPathMode):
            mode, args = args[-1], args[:-1]
        if mode != _AddPathMode.kAppend_AddPathMode:
            raise unsupported("Path.addPath extending the last contour")
        added = Path(source)
        if len(args) == 2:
            added.offset(*args)
        elif len(args) == 1:
            added.transform(args[0])
        for verb, values in zip(added._verbs, added._coords, strict=True):
            self._add(verb, values)
        return self

    def offset(self, dx: float, dy: float) -> None:
        """Move every point by ``(dx, dy)``."""
        self.transform(Matrix.Translate(dx, dy))

    def transform(self, matrix: Matrix, destination: Path | None = None) -> None:
        """Map every point through *matrix*, into *destination* when given."""
        if matrix.hasPerspective():
            raise unsupported("Path.transform with perspective")
        a, b, c, d, e, f = (matrix.get(index) for index in range(6))
        coords = []
        for verb, values in zip(self._verbs, self._coords, strict=True):
            mapped: list[float] = []
            for index in range(POINT_COUNTS[verb]):
                x, y = values[2 * index], values[2 * index + 1]
                mapped += (a * x + b * y + c, d * x + e * y + f)
            coords.append(_single(*mapped, values[4]) if verb == CONIC else _single(*mapped))
        target = self if destination is None else destination
        target._verbs, target._coords, target._fill = list(self._verbs), coords, self._fill
        target._changes += 1

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Path) and (self._verbs, self._coords, self._fill) == (other._verbs,
                                                                                       other._coords, other._fill)

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"Path({len(self._verbs)} verbs)"

    @staticmethod
    def ConvertConicToQuads(p0: Point, p1: Point, p2: Point, w: float, pow2: int) -> list[Point]:
        """The ``1 + 2 * 2**pow2`` points of quadratics that follow the conic, as skia splits it."""
        points = [(p0.fX, p0.fY)]
        _subdivide(((p0.fX, p0.fY), (p1.fX, p1.fY), (p2.fX, p2.fY)), w, min(pow2, MAX_CONIC_POW2), points)
        return [Point(x, y) for x, y in points]

    class RawIter(metaclass=PartialType):
        """Each verb of a path with its points, the previous point first, as ``skia.Path.RawIter``."""

        def __init__(self, path: Path) -> None:
            self._items = list(zip(path._verbs, path._coords, strict=True))
            self._index, self._weight, self._previous = 0, 1.0, (0.0, 0.0)
            self._start = (0.0, 0.0)

        def next(self) -> tuple[_Verb, list[Point]]:
            """The next verb and its points; ``kDone_Verb`` at the end."""
            if self._index >= len(self._items):
                return _Verb.kDone_Verb, []
            verb, values = self._items[self._index]
            self._index += 1
            if verb == MOVE:
                self._previous = self._start = (values[0], values[1])
                return _Verb.kMove_Verb, [Point(*values)]
            if verb == CLOSE:
                self._previous = self._start
                return _Verb.kClose_Verb, [Point()]
            if verb == CONIC:
                self._weight, values = values[4], values[:4]
            points = [Point(*self._previous)] + [Point(values[i], values[i + 1]) for i in range(0, len(values), 2)]
            self._previous = (values[-2], values[-1])
            return _Verb(verb), points

        def conicWeight(self) -> float:
            """The weight of the conic last returned."""
            return self._weight


def commands_of(path: Path) -> Commands:
    """*path* as a flat CanvasKit command list."""
    commands: Commands = []
    for verb, values in zip(path._verbs, path._coords, strict=True):
        commands.append(verb)
        commands.extend(values)
    return commands


def _between(a: float, b: float, c: float) -> bool:
    return (a - b) * (c - b) <= 0


def _subdivide(conic: tuple[tuple[float, float], ...], w: float, level: int, out: list[tuple[float, float]]) -> None:
    """Append the quadratics of *conic* split *level* times (control, end, ...), as skia's ``SkConic`` does."""
    (x0, y0), (x1, y1), (x2, y2) = conic
    if level == 0:
        out += [(x1, y1), (x2, y2)]
        return
    scale = 1 / (1 + w)
    wx, wy = w * x1, w * y1
    middle = [(x0 + 2 * wx + x2) * scale * 0.5, (y0 + 2 * wy + y2) * scale * 0.5]
    first_control = [(x0 + wx) * scale, (y0 + wy) * scale]
    second_control = [(wx + x2) * scale, (wy + y2) * scale]
    if _between(y0, y1, y2):
        if not _between(y0, middle[1], y2):
            middle[1] = y0 if abs(middle[1] - y0) < abs(middle[1] - y2) else y2
        if not _between(y0, first_control[1], middle[1]):
            first_control[1] = y0
        if not _between(middle[1], second_control[1], y2):
            second_control[1] = y2
    half = math.sqrt(0.5 + w * 0.5)
    mid = (middle[0], middle[1])
    _subdivide(((x0, y0), (first_control[0], first_control[1]), mid), half, level - 1, out)
    _subdivide((mid, (second_control[0], second_control[1]), (x2, y2)), half, level - 1, out)


def Op(first: Path, second: Path, operation: PathOp) -> Path | None:
    """The boolean *operation* of two paths, or None when it cannot be computed."""
    result = adapter().combine(first._shape(), second._shape(), int(operation))
    return None if result is None else Path._of(result)


def Simplify(path: Path) -> Path | None:
    """*path* as non-overlapping contours, or None when it cannot be computed."""
    result = adapter().simplify(path._shape())
    return None if result is None else Path._of(result)


def AsWinding(path: Path) -> Path | None:
    """*path* rewritten to fill the same area with the winding rule, or None when it cannot be."""
    if path._fill == PathFillType.kWinding:
        return Path(path)
    result = adapter().as_winding(path._shape())
    return None if result is None else Path._of(result)
