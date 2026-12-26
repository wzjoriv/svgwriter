"""
Hidden faces: which painted polygons end up wholly covered by opaque polygons painted after them.

The test is exact for convex polygons: a polygon is hidden when nothing is left of it after taking away
every later opaque polygon that overlaps it. Pairs are found by bounding boxes, then most are settled at
once by separating edges (no overlap) or containment (covered by one); only real partial overlaps are
cut piece by piece.
"""

from __future__ import annotations

import numpy as np

from .._constants import HIDDEN_AREA, HIDDEN_BLOCK, HIDDEN_PIECES
from .polygons import Polygons, split

__all__ = ["apart", "hidden"]


def _edges(polygons: Polygons, corners: int) -> np.ndarray:
    """``(F, corners, 3)`` edge lines ``(a, b, c)`` of counter-clockwise polygons, inside ``a x + b y + c >= 0``."""
    slot = np.arange(corners)[None, :]
    counts = polygons.counts[:, None]
    starts = polygons.starts[:, None]
    here = polygons.points[starts + np.minimum(slot, counts - 1)]
    there = polygons.points[starts + (slot + 1) % counts]
    direction = there - here
    normal = np.stack([-direction[..., 1], direction[..., 0]], axis=-1)
    length = np.linalg.norm(normal, axis=-1, keepdims=True)
    real = (length > 0) & (slot < counts)[..., None]
    normal = np.divide(normal, length, out=np.zeros_like(normal), where=real)
    offset = np.where(real[..., 0], -(normal * here).sum(axis=-1), 1.0)
    return np.concatenate([normal, offset[..., None]], axis=-1)


def _area(polygon: np.ndarray) -> float:
    x, y = polygon[:, 0], polygon[:, 1]
    return float(abs(x[:-1] @ y[1:] - x[1:] @ y[:-1] + x[-1] * y[0] - x[0] * y[-1]) / 2)


def hidden(polygons: Polygons, opaque: np.ndarray, epsilon: float) -> np.ndarray:
    """Which 2D polygons, painted in order, are wholly covered by later opaque ones.

    Polygons with no area (seen edge-on) count as hidden.

    Parameters
    ----------
    polygons : Polygons
        Convex polygons in painting order, in viewport units.
    opaque : numpy.ndarray
        ``(F,)`` whether each polygon covers what is beneath it.
    epsilon : float
        Distances this small count as touching.

    Returns
    -------
    numpy.ndarray
        ``(F,)`` booleans.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.occlusion import hidden
    >>> from vecscript.library.scene3d.render.polygons import Polygons
    >>> small = [[1.0, 1], [2, 1], [2, 2], [1, 2]]
    >>> left, right = [[0.0, 0], [2, 0], [2, 3], [0, 3]], [[2.0, 0], [3, 0], [3, 3], [2, 3]]
    >>> hidden(Polygons.from_faces(np.array([small, small])), np.array([True, True]), 1e-9).tolist()
    [True, False]
    >>> covered = np.array([[[1.0, 1], [3, 1], [3, 2], [1, 2]], left, right])
    >>> hidden(Polygons.from_faces(covered), np.ones(3, bool), 1e-9).tolist()
    [True, False, False]
    """
    count = len(polygons)
    result = np.zeros(count, dtype=bool)
    if not count:
        return result
    areas = polygons.signed_areas()
    result[np.abs(areas) <= HIDDEN_AREA] = True
    if (areas < 0).any():
        parts = polygons.split_list()
        parts = [part[::-1] if area < 0 else part for part, area in zip(parts, areas, strict=True)]
        polygons = Polygons.from_list(parts, polygons.source, 2)
    corners = int(polygons.counts.max())
    lines = _edges(polygons, corners)
    starts = polygons.starts
    slot = np.minimum(np.arange(corners)[None, :], polygons.counts[:, None] - 1)
    vertices = np.concatenate([polygons.points[starts[:, None] + slot], np.ones((count, corners, 1))], axis=2)
    low, high = polygons.extent(polygons.points)
    covers = opaque & ~result
    for begin in range(0, count, HIDDEN_BLOCK):
        rows = np.arange(begin, min(begin + HIDDEN_BLOCK, count))
        overlap = ((low[None, :, 0] < high[rows, None, 0] - epsilon) & (high[None, :, 0] > low[rows, None, 0] + epsilon)
                   & (low[None, :, 1] < high[rows, None, 1] - epsilon) & (high[None, :, 1] > low[rows, None, 1] + epsilon)
                   & covers[None, :] & (np.arange(count)[None, :] > rows[:, None]))
        for row, mask in zip(rows.tolist(), overlap, strict=True):
            if result[row]:
                continue
            others = np.flatnonzero(mask)
            if not len(others):
                continue
            mine = polygons.points[starts[row]:starts[row] + polygons.counts[row]]
            inside = lines[others] @ np.column_stack([mine, np.ones(len(mine))]).T
            apart = (inside <= epsilon).all(axis=2).any(axis=1)
            apart |= (vertices[others] @ lines[row].T <= epsilon).all(axis=1).any(axis=1)
            if ((inside >= -epsilon).all(axis=(1, 2)) & ~apart).any():
                result[row] = True
                continue
            overlapping = others[~apart]
            if np.abs(areas[overlapping]).sum() < abs(areas[row]) - HIDDEN_AREA:
                continue
            result[row] = _covered(mine, lines[overlapping[np.argsort(-np.abs(areas[overlapping]))]], epsilon)
    return result


def _covered(polygon: np.ndarray, occluders: np.ndarray, epsilon: float) -> bool:
    if not len(occluders):
        return False
    left = [polygon]
    budget = HIDDEN_PIECES * 4
    for edges in occluders:
        remaining: list[np.ndarray] = []
        lines = [(np.array([a, b]), c) for a, b, c in edges]
        for piece in left:
            inner = piece
            for normal, c in lines:
                budget -= 1
                outer, inner = split(inner, -(inner @ normal + c), epsilon)
                if len(outer) and _area(outer) > HIDDEN_AREA:
                    remaining.append(outer)
                if not len(inner):
                    break
        left = remaining
        if not left:
            return True
        if len(left) > HIDDEN_PIECES or budget < 0:
            return False
    return False


def apart(first: np.ndarray, second: np.ndarray, epsilon: float) -> bool:
    """Whether two 2D polygons share no interior (touching along an edge counts as apart).

    Exact for convex polygons; a polygon that is not convex (a letter's face) never counts as apart.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.occlusion import apart
    >>> square = np.array([[0.0, 0], [1, 0], [1, 1], [0, 1]])
    >>> apart(square, square + [1, 0], 1e-9), apart(square, square + [0.5, 0.5], 1e-9)
    (True, False)
    """
    for polygon in (first, second):
        direction = _following(polygon) - polygon
        turns = direction[:, 0] * _following(direction[:, 1]) - direction[:, 1] * _following(direction[:, 0])
        if (turns > epsilon).any() and (turns < -epsilon).any():
            return False
        axes = np.stack([-direction[:, 1], direction[:, 0]], axis=1)
        length = np.linalg.norm(axes, axis=1, keepdims=True)
        axes = axes[length[:, 0] > 0] / length[length[:, 0] > 0]
        mine, theirs = first @ axes.T, second @ axes.T
        if ((mine.max(axis=0) <= theirs.min(axis=0) + epsilon) | (theirs.max(axis=0) <= mine.min(axis=0) + epsilon)).any():
            return True
    return False


def _following(values: np.ndarray) -> np.ndarray:
    """Each row's next row, the last row followed by the first (``np.roll(values, -1, axis=0)``)."""
    return np.concatenate((values[1:], values[:1]))


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
