"""
Paths through a world for placing nodes along them: a 3D polyline, or a 2D path laid on the floor.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ._units import world_length

if TYPE_CHECKING:
    from ...types import ArrayLike, Geometry, LengthLike

__all__ = ["frame_along", "path_points"]


def path_points(path: Geometry | ArrayLike) -> np.ndarray:
    """The corners ``(N, 3)`` of a path through the world.

    Points ``(N, 3)`` are used as they are; a 2D shape, path data or path string lies on the floor (y = 0)
    as seen from above: page x along x, page y (down the page) along z, towards the front. Curves are cut
    into straight pieces.

    Raises
    ------
    ValueError
        If the path has fewer than two points.

    Examples
    --------
    >>> from vecscript.library.scene3d._along import path_points
    >>> path_points("M0 0 H2 V1").tolist()
    [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 0.0, 1.0]]
    """
    from ._outlines import _flatten, _pieces

    if isinstance(path, (np.ndarray, list, tuple)) and np.asarray(path, dtype=object).ndim == 2:
        rows: list[list[LengthLike]] = [list(row) for row in np.asarray(path, dtype=object)]
        points = np.array([[world_length(value, "coordinate") for value in row] for row in rows], dtype=float)
        if points.shape[1] != 3:
            raise ValueError(f"path points have shape (N, 3), got {points.shape}")
    else:
        from ...model.pathdata import PathData

        data = PathData(path) if isinstance(path, str) else path
        if not isinstance(data, PathData):
            data = data.outline()  # type: ignore[union-attr]
        flat = np.concatenate([_flatten(piece, _pieces(None, None)) for piece in data.subpaths()])
        points = np.column_stack([flat[:, 0], np.zeros(len(flat)), flat[:, 1]])
    if len(points) < 2:
        raise ValueError("a path needs at least two points")
    return points + 0.0


def frame_along(points: np.ndarray, position: LengthLike, by: str) -> tuple[np.ndarray, np.ndarray]:
    """The point at *position* along the polyline *points* and the unit direction of travel there.

    Raises
    ------
    ValueError
        If the path has no length or *by* is unknown.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d._along import frame_along
    >>> line = np.array([[0.0, 0, 0], [2, 0, 0], [2, 2, 0]])
    >>> [part.tolist() for part in frame_along(line, 0.75, "fraction")]
    [[2.0, 1.0, 0.0], [0.0, 1.0, 0.0]]
    """
    steps = np.diff(points, axis=0)
    lengths = np.linalg.norm(steps, axis=1)
    total = float(lengths.sum())
    if not total > 0:
        raise ValueError("the path has no length")
    if by == "fraction":
        distance = float(position) * total  # type: ignore[arg-type]
    elif by == "length":
        distance = world_length(position, "distance")
    else:
        raise ValueError(f"by is 'fraction' or 'length', got {by!r}")
    ends = np.cumsum(lengths)
    piece = int(np.clip(np.searchsorted(ends, distance), 0, len(steps) - 1))
    while lengths[piece] <= 0 and piece > 0:
        piece -= 1
    start = ends[piece] - lengths[piece]
    share = (distance - start) / lengths[piece] if lengths[piece] > 0 else 0.0
    return points[piece] + share * steps[piece] + 0.0, steps[piece] / max(lengths[piece], 1e-300)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
