"""
Smooth curves through the vertices of an outline: a cardinal spline drawn as cubic Bézier curves.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from .._internal._presets import PATH_EFFECTS
from ..model.pathdata.commands import ClosePath, CurveTo, MoveTo, PathCommand
from ..model.pathdata.data import PathData
from ._constants import SMOOTH_TENSION
from .corners import _selected, _subpaths, _vertex_counts, corners

if TYPE_CHECKING:
    from ..types import CornerFilter, Geometry

__all__ = ["smooth"]


def _tangents(points: np.ndarray, closed: bool, kept: set[int], scale: float) -> tuple[np.ndarray, np.ndarray]:
    """The tangent leaving each vertex and the one arriving at it; kept vertices take one side each."""
    count = len(points)
    before = np.roll(points, 1, axis=0)
    after = np.roll(points, -1, axis=0)
    if not closed:
        before[0], after[-1] = points[0], points[-1]
    leaving = (after - before) * scale
    arriving = leaving.copy()
    for vertex in kept:
        arriving[vertex] = (points[vertex] - before[vertex]) * 2 * scale
        leaving[vertex] = (after[vertex] - points[vertex]) * 2 * scale
    if not closed and count:
        leaving[0] = (after[0] - points[0]) * 2 * scale
        arriving[-1] = (points[-1] - before[-1]) * 2 * scale
    return leaving, arriving


def smooth(item: Geometry, tension: float = SMOOTH_TENSION, *, keep: CornerFilter = None) -> PathData:
    """A smooth curve through the vertices of *item*: a cardinal spline drawn as cubic Bézier curves.

    Each subpath passes through every vertex of the outline (the ends of its segments), leaving each one in the
    direction from the vertex before it to the vertex after it, so a polyline of samples becomes a flowing line
    and a polygon a rounded blob. Open subpaths stay open and closed ones close smoothly.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline; its vertices are the points the curve runs through.
    tension : float, optional
        How tight the curve is, 0 to 1: 0 swings widest through the points (a Catmull-Rom spline), 1 draws the
        straight lines between them. Defaults to 0.
    keep : callable, int, iterable of int or None, optional
        Corners kept sharp: None for none, a predicate taking a :class:`Corner`, or one or more vertex numbers
        (``Corner.index``); the curve meets a kept corner from each side along the straight line to its
        neighbor. Defaults to None.

    Returns
    -------
    PathData
        The smooth outline, all cubic curves.

    Raises
    ------
    ValueError
        If *tension* is outside 0 to 1, or a vertex in *keep* is not a corner.

    See Also
    --------
    round_corners : Round only the corners, keeping the straight sides.
    corners : The corners and their vertex numbers.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.ops.smooth("M0 0 L10 10 L20 0"))
    'M0 0 C3.3333 3.3333 6.6667 10 10 10 C13.3333 10 16.6667 3.3333 20 0'
    >>> str(svg.ops.smooth("M0 0 L10 10 L20 0", tension=1))
    'M0 0 C0 0 10 10 10 10 C10 10 20 0 20 0'
    >>> square = svg.rect(0, 0, 10, 10)
    >>> blob = svg.ops.smooth(square, keep=0)
    >>> len(svg.ops.corners(blob))
    1
    """
    if not 0.0 <= float(tension) <= 1.0:
        raise ValueError(f"tension runs from 0 (loosest) to 1 (straight lines), got {tension}")
    scale = (1.0 - float(tension)) / 6.0
    pieces = _subpaths(item)
    chosen = set() if keep is None else _selected(corners(item), keep)
    commands: list[PathCommand] = []
    offset = 0
    for piece, count in zip(pieces, _vertex_counts(pieces), strict=True):
        points = np.array([segment[0] for segment in piece.segments] + ([] if piece.closed else
                                                                         [piece.segments[-1][-1]]))
        kept = {index - offset for index in chosen if offset <= index < offset + count}
        leaving, arriving = _tangents(points, piece.closed, kept, scale)
        commands.append(MoveTo(*(float(v) for v in points[0])))
        for index in range(count if piece.closed else count - 1):
            following = (index + 1) % count
            first, second = points[index] + leaving[index], points[following] - arriving[following]
            commands.append(CurveTo(*(float(v) for v in (*first, *second, *points[following]))))
        if piece.closed:
            commands.append(ClosePath())
        offset += count
    return PathData(commands)


PATH_EFFECTS(smooth)


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
