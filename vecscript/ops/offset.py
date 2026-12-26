"""
Parallel curves: an outline moved sideways by a fixed distance, with corners joined and overlaps trimmed.
"""

from __future__ import annotations

import math
from functools import cache
from typing import TYPE_CHECKING, Any

import numpy as np

from .._internal._backend import lazy_backend
from .._internal._constants import DEFAULT_MITER_LIMIT
from ..model.pathdata.commands import ClosePath, CurveTo, LineTo, MoveTo, QuadTo
from ..model.pathdata.data import PathData
from ._constants import (
    JOINS,
    OFFSET_AREA_SAMPLES,
    OFFSET_END_TOLERANCE,
    OFFSET_INSIDE_STEP,
    OFFSET_RESOLUTION,
    OFFSET_STEPS_PER_DISTANCE,
)
from ._skia import filled_path, from_skia, geometry_data, to_skia

if TYPE_CHECKING:
    import skia as sk

    from ..types import Geometry, Join
else:
    sk = lazy_backend(globals(), "path geometry")

__all__ = ["offset"]

Segment = tuple[tuple[float, float], ...]
"""One drawn piece as its points: two for a line, three for a quadratic, four for a cubic."""


def _contours(data: PathData) -> list[tuple[list[Segment], bool]]:
    """Each contour of M/L/Q/C/Z data as its segments and whether it is closed."""
    contours: list[tuple[list[Segment], bool]] = []
    segments: list[Segment] = []
    start = current = (0.0, 0.0)
    closed = False

    def finish() -> None:
        if segments:
            contours.append((list(segments), closed))
        segments.clear()

    for command in data:
        if isinstance(command, MoveTo):
            finish()
            closed = False
            start = current = (command.x, command.y)
        elif isinstance(command, ClosePath):
            if current != start:
                segments.append((current, start))
            closed = True
            finish()
            current = start
        else:
            if closed:
                closed = False
            if isinstance(command, LineTo):
                end = (command.x, command.y)
                segments.append((current, end))
            elif isinstance(command, QuadTo):
                end = (command.x, command.y)
                segments.append((current, (command.x1, command.y1), end))
            elif isinstance(command, CurveTo):
                end = (command.x, command.y)
                segments.append((current, (command.x1, command.y1), (command.x2, command.y2), end))
            current = end
    finish()
    return contours


def _bezier(segment: Segment, t: np.ndarray) -> np.ndarray:
    """Points of the Bézier *segment* at parameters *t*, shape ``(len(t), 2)``."""
    points = np.broadcast_to(np.asarray(segment, dtype=float), (len(t), len(segment), 2))
    t = t[:, None, None]
    while points.shape[1] > 1:
        points = points[:, :-1] + (points[:, 1:] - points[:, :-1]) * t
    return points[:, 0]


def _polyline(segments: list[Segment], step: float) -> np.ndarray:
    """The contour as a polyline with points at most about *step* apart, keeping every vertex."""
    parts = [np.asarray([segments[0][0]], dtype=float)]
    for segment in segments:
        points = np.asarray(segment, dtype=float)
        reach = float(np.sum(np.hypot(*np.diff(points, axis=0).T)))
        count = 1 if len(segment) == 2 else max(2, math.ceil(reach / step))
        parts.append(_bezier(segment, np.linspace(0.0, 1.0, count + 1)[1:]))
    return np.concatenate(parts)


def _area(segments: list[Segment]) -> float:
    """Signed area of a closed contour: positive when it turns clockwise on screen (y pointing down)."""
    steps = _area_steps()
    points = np.concatenate([_bezier(segment, steps) for segment in segments])
    x, y = points[:, 0], points[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y)) / 2


@cache
def _area_steps() -> np.ndarray:
    """The Bézier parameters :func:`_area` samples each segment at, made once and read-only."""
    steps = np.linspace(0.0, 1.0, OFFSET_AREA_SAMPLES)
    steps.flags.writeable = False
    return steps


def _reversed(segments: list[Segment]) -> list[Segment]:
    return [tuple(reversed(segment)) for segment in reversed(segments)]


def _to_data(segments: list[Segment], closed: bool) -> PathData:
    """Path data drawing *segments* in order, closed with ``Z`` when *closed*."""
    if closed and len(segments) > 1 and len(segments[-1]) == 2:
        segments = segments[:-1]
    commands: list[Any] = [MoveTo(*segments[0][0])]
    for segment in segments:
        if len(segment) == 2:
            commands.append(LineTo(*segment[1]))
        elif len(segment) == 3:
            commands.append(QuadTo(*segment[1], *segment[2]))
        else:
            commands.append(CurveTo(*segment[1], *segment[2], *segment[3]))
    if closed:
        commands.append(ClosePath())
    return PathData(commands)


def _stroke(segments: list[Segment], closed: bool, distance: float, join: Join, miter_limit: float) -> Any:
    """The skia region within *distance* of the contour: round ends, *join* at corners, curves fitted closely."""
    paint = sk.Paint(
        Style=sk.Paint.kStroke_Style,
        StrokeWidth=2 * abs(distance),
        StrokeCap=sk.Paint.kRound_Cap,
        StrokeJoin=getattr(sk.Paint, JOINS[join]),
        StrokeMiter=miter_limit,
    )
    result = sk.Path()
    paint.getFillPath(to_skia(_to_data(segments, closed)), result, None, OFFSET_RESOLUTION)
    return result


def _start_near(segments: list[Segment], target: np.ndarray) -> list[Segment]:
    """A closed contour's segments rotated to start at the vertex nearest *target*."""
    starts = np.asarray([segment[0] for segment in segments], dtype=float)
    first = int(np.argmin(np.hypot(*(starts - target).T)))
    return segments[first:] + segments[:first]


def _start_offset(segments: list[Segment], distance: float) -> np.ndarray:
    """Where the contour's start lands when moved *distance* along its normal there."""
    first = segments[0]
    points = np.asarray(first, dtype=float)
    direction = next((points[index] - points[0] for index in range(1, len(points))
                      if np.any(points[index] != points[0])), np.array([1.0, 0.0]))
    tx, ty = direction / np.hypot(*direction)
    return points[0] + distance * np.array([ty, -tx])


def _closed(segments: list[Segment], distance: float, join: Join, miter_limit: float,
            evenodd: bool) -> list[tuple[list[Segment], bool]]:
    """The parallel curves of one closed contour: the boundary of its area grown or shrunk by *distance*."""
    area = _area(segments)
    grow = (distance > 0) == (area >= 0)
    stroke = _stroke(segments, True, distance, join, miter_limit)
    operation = sk.PathOp.kUnion_PathOp if grow else sk.PathOp.kDifference_PathOp
    region = sk.Op(filled_path(_to_data(segments, True), evenodd), stroke, operation)
    pieces = [contour for contour in _contours(from_skia(region)) if contour[1]] if region is not None else []
    if not pieces:
        return []
    if grow and len(pieces) > 1:
        pieces = _without_false_holes(pieces, segments, abs(distance))
    areas = [_area(contour) for contour, _ in pieces]
    outer = areas[int(np.argmax(np.abs(areas)))]
    flip = (outer >= 0) != (area >= 0)
    target = _start_offset(segments, distance)
    return [(_start_near(_reversed(contour) if flip else contour, target), True) for contour, _ in pieces]


def _without_false_holes(pieces: list[tuple[list[Segment], bool]], segments: list[Segment],
                         reach: float) -> list[tuple[list[Segment], bool]]:
    """*pieces* of a grown area without the holes that lie within *reach* of the contour *segments*.

    The stroke of a contour smaller than twice its width leaves its middle unpainted, so the grown area
    comes back with a hole there; a true hole (inside a C closed by the growth) lies farther than *reach*
    from the contour everywhere.
    """
    contours = [contour for contour, _ in pieces]
    paths = [to_skia(_to_data(contour, True)) for contour in contours]
    polyline = _polyline(segments, reach / OFFSET_STEPS_PER_DISTANCE)
    outer = int(np.argmax(np.abs([_area(contour) for contour in contours])))
    turn = _area(contours[outer]) >= 0
    false = [index for index, contour in enumerate(contours) if (_area(contour) >= 0) != turn
             and _nearest(polyline, np.asarray([_inner_point(contour, paths[index])]))[0][0]
             < reach * (1 - OFFSET_INSIDE_STEP)]
    if not false:
        return pieces
    summed = sk.Path()
    for index, path in enumerate(paths):
        if index not in false:
            summed.addPath(path)
    summed.setFillType(sk.PathFillType.kWinding)
    simple = sk.Simplify(summed)
    return [contour for contour in _contours(from_skia(simple)) if contour[1]] if simple is not None else pieces


def _nearest(polyline: np.ndarray, queries: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each query point: its distance to *polyline*, the side it lies on, and how far along it the nearest point is."""
    a, b = polyline[:-1], polyline[1:]
    edge = b - a
    lengths = np.hypot(*edge.T)
    squared = np.where(lengths > 0, lengths * lengths, 1.0)
    relative = queries[:, None, :] - a[None]
    t = np.clip(np.einsum("qnk,nk->qn", relative, edge) / squared, 0.0, 1.0)
    gap = relative - t[..., None] * edge[None]
    distances = np.hypot(gap[..., 0], gap[..., 1])
    nearest = np.argmin(distances, axis=1)
    rows = np.arange(len(queries))
    picked = edge[nearest]
    across = picked[:, 0] * relative[rows, nearest, 1] - picked[:, 1] * relative[rows, nearest, 0]
    walked = np.concatenate([[0.0], np.cumsum(lengths)])
    along = walked[nearest] + t[rows, nearest] * lengths[nearest]
    return distances[rows, nearest], -np.sign(across), along


def _open(segments: list[Segment], distance: float, join: Join, miter_limit: float) -> list[tuple[list[Segment], bool]]:
    """The parallel curve of one open contour: the part of its stroke outline on the wanted side, without the end caps."""
    reach = abs(distance)
    boundary = sk.Simplify(_stroke(segments, False, distance, join, miter_limit))
    if boundary is None:
        return []
    polyline = _polyline(segments, reach / OFFSET_STEPS_PER_DISTANCE)
    total = float(np.sum(np.hypot(*np.diff(polyline, axis=0).T)))
    side = 1.0 if distance > 0 else -1.0
    pieces: list[tuple[list[Segment], bool]] = []
    for contour, _ in _contours(from_skia(boundary)):
        middles = np.asarray([_bezier(segment, np.array([0.5]))[0] for segment in contour])
        distances, sides, along = _nearest(polyline, middles)
        beyond = (along <= total * OFFSET_END_TOLERANCE) | (along >= total * (1 - OFFSET_END_TOLERANCE))
        kept = (sides == side) & ~beyond
        if kept.all():
            pieces.append((contour, True))
            continue
        first = int(np.argmin(kept))
        contour, kept = contour[first:] + contour[:first], np.roll(kept, -first)
        run: list[Segment] = []
        for segment, keep in zip(contour, kept, strict=True):
            if keep:
                run.append(segment)
            elif run:
                pieces.append((run, False))
                run = []
        if run:
            pieces.append((run, False))
    result = []
    for run, closed in pieces:
        if not closed:
            ends = np.asarray([run[0][0], run[-1][-1]], dtype=float)
            _, _, along = _nearest(polyline, ends)
            if along[0] > along[1]:
                run = _reversed(run)
        result.append((run, closed))
    order = [float(_nearest(polyline, np.asarray([run[0][0]], dtype=float))[2][0]) for run, _ in result]
    return [piece for _, piece in sorted(zip(order, result, strict=True), key=lambda pair: pair[0])]


def offset(item: Geometry, distance: float, *, join: Join = "miter",
           miter_limit: float = DEFAULT_MITER_LIMIT) -> PathData:
    """The parallel curve *distance* to the left of the outline's direction of travel.

    Every point moves along the normal (see :func:`~vecscript.ops.normal_at_length`): a positive
    *distance* goes to the left as the outline is drawn (on screen, with y pointing down), a negative
    one to the right. Rectangles, circles and ellipses are drawn clockwise on screen, so a positive
    distance grows them and a negative one shrinks them. Each subpath is offset on its own and keeps
    its direction, except that closed subpaths turned as the edges of one area (outer edges one way,
    the edges of holes the other, as :func:`silhouette` turns them) merge where they grow into each
    other, so growing such an area gives the edge of the grown area.

    Where the curve folds over itself, as it does at the inside of a corner or a bend tighter than
    *distance*, the overlap is cut away, so every point of the result lies *distance* from the
    outline. A closed subpath becomes the edge of its area grown or shrunk (a shape shrunk past its
    width vanishes; one with a narrow waist can split in two); an open one becomes the matching side
    of its stroke, which merges where the line comes back within *distance* of itself.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to offset.
    distance : float
        How far, in user units; positive to the left of the direction of travel.
    join : {"miter", "round", "bevel"}, optional
        How the curve goes around the outside of a corner, as ``stroke-linejoin``. Defaults to "miter".
    miter_limit : float, optional
        Longest miter, as a multiple of *distance*, before it is cut to a bevel (``stroke-miterlimit``
        counts the full stroke width the same way). Defaults to 4.0.

    Returns
    -------
    PathData
        The parallel curves as lines, quadratics and cubics; empty when nothing is left.

    Raises
    ------
    ValueError
        If *join* is not a known join.

    See Also
    --------
    stroked : Both sides at once, as an area to fill.
    normal_at_length : The direction each point moves.

    Examples
    --------
    >>> from vecscript.ops import offset
    >>> str(offset("M0 0 H10 V10 H0 Z", 2))
    'M-2 -2 L12 -2 L12 12 L-2 12 Z'
    >>> str(offset("M0 0 H10 V10 H0 Z", -2))
    'M2 2 L8 2 L8 8 L2 8 Z'
    >>> str(offset("M0 0 L10 0", 3))
    'M0 -3 L10 -3'
    >>> str(offset("M0 0 L10 0 L10 10", 2, join="bevel"))
    'M0 -2 L10 -2 L12 0 L12 10'
    """
    if join not in JOINS:
        raise ValueError(f"join must be one of {', '.join(map(repr, JOINS))}, got {join!r}")
    data, evenodd = geometry_data(item)
    if not distance:
        return data
    contours = _contours(from_skia(to_skia(data)))
    shapes = [segments for segments, closed in contours if closed]
    outward = _outward(shapes)
    pieces: list[tuple[list[Segment], bool]] = []
    for segments, closed in contours:
        if closed:
            pieces.extend(_closed(segments, distance, join, miter_limit, evenodd))
        else:
            pieces.extend(_open(segments, distance, join, miter_limit))
    if len(shapes) > 1 and outward is not None and (distance > 0) == outward:
        pieces = _merged(pieces, outward)
    return sum((_to_data(segments, closed) for segments, closed in pieces), PathData())


def _depths(shapes: list[list[Segment]]) -> list[int]:
    """How many of the other closed contours each one lies inside, judged by a point just inside it, so that
    contours sharing a stretch of edge do not count as nested."""
    paths = [to_skia(_to_data(segments, True)) for segments in shapes]
    points = [_inner_point(segments, path) for segments, path in zip(shapes, paths, strict=True)]
    return [sum(path.contains(*points[index]) for other, path in enumerate(paths) if other != index)
            for index in range(len(shapes))]


def _inner_point(segments: list[Segment], path: Any) -> tuple[float, float]:
    """A point just inside a closed contour, beside the middle of one of its segments; its first point when
    none is found."""
    points = np.concatenate([np.asarray(segment, dtype=float) for segment in segments])
    step = OFFSET_INSIDE_STEP * max(float(np.ptp(points[:, 0])), float(np.ptp(points[:, 1])), 1.0)
    for segment in segments:
        middle, ahead = _bezier(segment, np.array([0.5, 0.5 + OFFSET_INSIDE_STEP]))
        tx, ty = ahead - middle
        length = math.hypot(tx, ty)
        if not length:
            continue
        for side in (1.0, -1.0):
            x, y = middle + side * step * np.array([-ty, tx]) / length
            if path.contains(float(x), float(y)):
                return float(x), float(y)
    return segments[0][0]


def _outward(shapes: list[list[Segment]]) -> bool | None:
    """Whether the closed contours bound one area with its outer edges clockwise (True) or counter-clockwise
    (False), each nested edge turned against the one around it; None when they are turned any other way."""
    turns = {(_area(segments) >= 0) == (depth % 2 == 0) for segments, depth in zip(shapes, _depths(shapes),
                                                                                      strict=True)}
    return turns.pop() if len(turns) == 1 else None


def _merged(pieces: list[tuple[list[Segment], bool]], outward: bool) -> list[tuple[list[Segment], bool]]:
    """*pieces* with the closed ones merged into the edges of the area they cover together, turned as the
    area's edges were (*outward*), when that joins any; the open pieces follow."""
    closed = [segments for segments, is_closed in pieces if is_closed]
    summed = sk.Path()
    for segments in closed:
        summed.addPath(to_skia(_to_data(segments, True)))
    simple = sk.Simplify(summed) if len(closed) > 1 else None
    merged = [segments for segments, is_closed in _contours(from_skia(simple)) if is_closed] if simple is not None else closed
    if len(merged) == len(closed):
        return pieces
    turned = [segments if (_area(segments) >= 0) == ((depth % 2 == 0) == outward) else _reversed(segments)
              for segments, depth in zip(merged, _depths(merged), strict=True)]
    return [(segments, True) for segments in turned] + [piece for piece in pieces if not piece[1]]


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
