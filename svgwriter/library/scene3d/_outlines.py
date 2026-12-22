"""
Flat outlines with holes and several pieces made solid: contours nested into pieces, each hole joined to its
piece by a zero-width cut so a cap is one polygon, and the solid built from the caps and side walls.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ._constants import CURVE_STEPS, EPSILON

if TYPE_CHECKING:
    from ...types import ArrayLike, Geometry

__all__ = ["caps", "nest", "outline_contours", "solid"]


def _area(points: np.ndarray) -> float:
    x, y = points[:, 0], points[:, 1]
    return float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2)


def _inside(point: np.ndarray, polygon: np.ndarray) -> bool:
    """Whether *point* is inside *polygon* by the even-odd rule."""
    x, y = point
    here, there = polygon, np.roll(polygon, -1, axis=0)
    crosses = (here[:, 1] > y) != (there[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        at = here[:, 0] + (y - here[:, 1]) * (there[:, 0] - here[:, 0]) / (there[:, 1] - here[:, 1])
    return bool(np.count_nonzero(crosses & (x < at)) % 2)


def nest(contours: list[np.ndarray]) -> list[tuple[np.ndarray, list[np.ndarray]]]:
    """Closed contours ``(N, 2)`` grouped into pieces: each outer contour counter-clockwise with its holes clockwise.

    A contour inside an even number of others is an outer one; inside an odd number, a hole of the smallest
    outer contour around it.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d._outlines import nest
    >>> square = np.array([[0.0, 0], [4, 0], [4, 4], [0, 4]])
    >>> [(len(outer), len(holes)) for outer, holes in nest([square, square / 4 + 1])]
    [(4, 1)]
    """
    kept = [contour for contour in contours if len(contour) >= 3 and abs(_area(contour)) > EPSILON]
    areas = [abs(_area(contour)) for contour in kept]
    around = [[other for other in range(len(kept)) if other != index and areas[other] > areas[index]
               and _inside(kept[index][0], kept[other])] for index in range(len(kept))]
    pieces: dict[int, list[np.ndarray]] = {}
    for index in sorted(range(len(kept)), key=lambda number: -areas[number]):
        if len(around[index]) % 2 == 0:
            pieces[index] = []
    for index, outside in enumerate(around):
        if len(outside) % 2:
            parents = [other for other in outside if other in pieces]
            if parents:
                pieces[min(parents, key=lambda number: areas[number])].append(index)  # type: ignore[arg-type]
    result = []
    for index, holes in pieces.items():
        outer = kept[index] if _area(kept[index]) > 0 else kept[index][::-1]
        result.append((outer, [kept[hole] if _area(kept[hole]) < 0 else kept[hole][::-1] for hole in holes]))  # type: ignore[index]
    return result


def _crosses(start: np.ndarray, end: np.ndarray, here: np.ndarray, there: np.ndarray) -> bool:
    """Whether the segment *start*-*end* crosses any edge *here*-*there* away from their ends."""
    def side(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
        return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])

    shared = ((np.abs(here - start).max(axis=1) < EPSILON) | (np.abs(here - end).max(axis=1) < EPSILON)
              | (np.abs(there - start).max(axis=1) < EPSILON) | (np.abs(there - end).max(axis=1) < EPSILON))
    one, two = side(start, end, here), side(start, end, there)
    three, four = side(here, there, start), side(here, there, end)
    if (~shared & (one * two < 0) & (three * four < 0)).any():
        return True
    span = end - start
    along = (here - start) @ span / max(float(span @ span), EPSILON)
    away = np.abs(side(start, end, here)) / max(float(np.hypot(*span)), EPSILON)
    return bool(((along > EPSILON) & (along < 1 - EPSILON) & (away < EPSILON)).any())


def caps(points: np.ndarray, outer: np.ndarray, holes: list[np.ndarray]) -> list[int]:
    """One polygon, as indices into *points*, covering the piece *outer* (indices) less its *holes* (indices).

    Each hole, rightmost first, is joined to the outline by a cut from its rightmost corner to the nearest
    corner to the right of it that it can see, walked there and back, so the polygon fills the piece and leaves the holes open.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d._outlines import caps
    >>> points = np.array([[0.0, 0], [4, 0], [4, 4], [0, 4], [1, 1], [1, 2], [2, 2], [2, 1]])
    >>> caps(points, np.arange(4), [np.arange(4, 8)])
    [0, 1, 6, 7, 4, 5, 6, 1, 2, 3]
    """
    loop = [int(index) for index in outer]
    waiting = sorted(holes, key=lambda hole: -points[hole, 0].max())
    for number, hole in enumerate(waiting):
        start = int(np.argmax(points[hole, 0]))
        corner = points[hole[start]]
        others = [points[np.asarray(loop)], *(points[rest] for rest in waiting[number:])]
        here = np.concatenate(others)
        there = np.concatenate([np.roll(part, -1, axis=0) for part in others])
        ring = np.asarray(loop)
        distance = np.linalg.norm(points[ring] - corner, axis=1)
        distance[points[ring, 0] < corner[0] - EPSILON] = np.inf
        order = np.argsort(distance, kind="stable").tolist()
        place = order[0]
        for choice in order:
            if not _crosses(corner, points[ring[choice]], here, there):
                place = choice
                break
        turned = [int(index) for index in np.roll(hole, -start)]
        loop = loop[:place + 1] + turned + [turned[0]] + loop[place:]
    return loop


def solid(pieces: list[tuple[np.ndarray, list[np.ndarray]]], depth: float) -> tuple[np.ndarray, list[list[int]]]:
    """Vertices and faces of *pieces* pushed along z, ``depth`` thick and centered on ``z = 0``.

    Each piece gives a front cap (facing +z), a back cap and a quad per edge of every contour.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d._outlines import solid
    >>> vertices, faces = solid([(np.array([[0.0, 0], [1, 0], [0, 1]]), [])], 2.0)
    >>> vertices.shape, [len(face) for face in faces]
    ((6, 3), [3, 3, 4, 4, 4])
    """
    flat = np.concatenate([contour for outer, holes in pieces for contour in (outer, *holes)])
    count = len(flat)
    vertices = np.concatenate([np.column_stack([flat, np.full(count, -depth / 2)]),
                               np.column_stack([flat, np.full(count, depth / 2)])]) + 0.0
    faces: list[list[int]] = []
    start = 0
    for outer, holes in pieces:
        rings = []
        for contour in (outer, *holes):
            ring = np.arange(start, start + len(contour))
            rings.append(ring)
            start += len(contour)
        loop = caps(flat, rings[0], rings[1:])
        faces.append([index + count for index in loop])
        faces.append(loop[::-1])
        for ring in rings:
            following = np.roll(ring, -1)
            faces.extend(np.stack([ring, following, following + count, ring + count], axis=-1).tolist())
    return vertices, faces


def outline_contours(outline: Geometry | ArrayLike) -> list[np.ndarray]:
    """The closed contours ``(N, 2)`` of an outline in the world's xy plane, curves cut into straight pieces."""
    from ...model.pathdata import PathData

    if not isinstance(outline, (str, PathData)) and not hasattr(outline, "outline"):
        points = np.array(outline, dtype=float)
        if points.ndim != 2 or points.shape[1] != 2:
            raise ValueError(f"outline points have shape (N, 2), got {points.shape}")
        contours = [points]
    else:
        data = PathData(outline) if isinstance(outline, str) else outline
        if not isinstance(data, PathData):
            data = data.outline()  # type: ignore[union-attr]
        contours = [_flatten(piece) * (1.0, -1.0) for piece in data.subpaths() if len(piece.normalize()) > 1]
    return [contour[np.any(np.abs(contour - np.roll(contour, 1, axis=0)) > EPSILON, axis=1)] for contour in contours]


def _flatten(data: object) -> np.ndarray:
    """The corners of path data, each curve cut into ``CURVE_STEPS`` straight pieces."""
    from ...model.pathdata import endpoint_to_center
    from ...model.pathdata.commands import ArcTo, ClosePath, CurveTo, LineTo, MoveTo, QuadTo
    from ...model.transform import Point

    steps = np.linspace(0.0, 1.0, CURVE_STEPS + 1)[1:, None]
    points: list[np.ndarray] = []
    current = np.zeros(2)
    for command in data.normalize():  # type: ignore[attr-defined]
        if isinstance(command, ClosePath):
            continue
        end = np.array([command.x, command.y], dtype=float)  # type: ignore[attr-defined]
        if isinstance(command, (MoveTo, LineTo)):
            points.append(end[None])
        elif isinstance(command, CurveTo):
            one, two = np.array([command.x1, command.y1]), np.array([command.x2, command.y2])
            t = steps
            points.append((1 - t) ** 3 * current + 3 * (1 - t) ** 2 * t * one + 3 * (1 - t) * t ** 2 * two + t ** 3 * end)
        elif isinstance(command, QuadTo):
            one, t = np.array([command.x1, command.y1]), steps
            points.append((1 - t) ** 2 * current + 2 * (1 - t) * t * one + t ** 2 * end)
        elif isinstance(command, ArcTo):
            arc = endpoint_to_center(Point(*current), Point(*end), command.rx, command.ry, command.rotation,
                                     command.large_arc, command.sweep)
            points.append(end[None] if arc is None else arc.sample(CURVE_STEPS)[1:])
        current = end
    return np.concatenate(points)
