"""
Faces that are not convex (letters, outlines with holes) cut into convex pieces for the renderer, whose
painting order and hidden-face test are exact for convex polygons; the pieces keep their face, so the face
still paints as one path.
"""

from __future__ import annotations

import numpy as np

from .._constants import EPSILON
from .._math import face_normals

__all__ = ["convex_pieces", "flat_corners"]


def flat_corners(polygon: np.ndarray) -> np.ndarray:
    """The corners of a planar polygon ``(K, 3)`` in 2D, seen from its front (counter-clockwise stays so).

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.mesh._convex import flat_corners
    >>> flat_corners(np.array([[0.0, 0, 5], [1, 0, 5], [0, 1, 5]])).tolist()
    [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]
    """
    normal = face_normals(polygon[None])[0]
    axis = int(np.argmax(np.abs(normal)))
    first, second = [(1, 2), (2, 0), (0, 1)][axis]
    flat = polygon[:, [first, second]]
    return flat if normal[axis] >= 0 else flat * (1.0, -1.0)


def _turns(points: np.ndarray) -> np.ndarray:
    """Cross product at each corner of a closed 2D polygon: positive where it turns left."""
    before = points - np.roll(points, 1, axis=0)
    after = np.roll(points, -1, axis=0) - points
    return before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0]


def _convex(points: np.ndarray, tolerance: float) -> bool:
    return bool((_turns(points) >= -tolerance).all())


def _triangles(points: np.ndarray, tolerance: float) -> list[tuple[int, int, int]]:
    """Ear-clipped triangles of a counter-clockwise polygon whose edges may touch but not cross."""
    count = len(points)
    xs, ys = points[:, 0].tolist(), points[:, 1].tolist()
    before = [(index - 1) % count for index in range(count)]
    after = [(index + 1) % count for index in range(count)]

    def turn(index: int) -> float:
        a, c = before[index], after[index]
        return (xs[index] - xs[a]) * (ys[c] - ys[index]) - (ys[index] - ys[a]) * (xs[c] - xs[index])

    reflex = np.array([turn(index) < -tolerance for index in range(count)], dtype=bool)

    def kind(index: int) -> int:
        """1: an ear to clip, 2: a straight corner to drop, 0: neither."""
        bend = turn(index)
        a, c = before[index], after[index]
        if bend <= tolerance:
            straight = bend >= -tolerance and (xs[index] - xs[a]) * (xs[c] - xs[index]) \
                + (ys[index] - ys[a]) * (ys[c] - ys[index]) >= 0
            return 2 if straight else 0
        test = points[reflex]
        if not len(test):
            return 1
        corners = points[[a, index, c]]
        apart = (np.abs(test[:, None, :] - corners[None]).max(axis=2) > tolerance).all(axis=1)
        inside = apart.copy()
        for first, second in ((0, 1), (1, 2), (2, 0)):
            (px, py), (qx, qy) = corners[first], corners[second]
            inside &= (qx - px) * (test[:, 1] - py) - (qy - py) * (test[:, 0] - px) >= -tolerance
        return 0 if inside.any() else 1

    kinds = {index: kind(index) for index in range(count)}
    result: list[tuple[int, int, int]] = []
    left = count
    current = 0
    misses = 0
    while left > 3:
        found = kinds[current]
        if not found and misses < left:
            current = after[current]
            misses += 1
            continue
        a, c = before[current], after[current]
        if found != 2:
            result.append((a, current, c))
        after[a], before[c] = c, a
        reflex[current] = False
        del kinds[current]
        left -= 1
        misses = 0
        for neighbor in (a, c):
            if turn(neighbor) >= -tolerance:
                reflex[neighbor] = False
            kinds[neighbor] = kind(neighbor)
        current = a
    if left == 3:
        a, c = before[current], after[current]
        if turn(current) > tolerance:
            result.append((a, current, c))
    return result


def _merged(pieces: list[list[int]], points: np.ndarray, tolerance: float) -> list[list[int]]:
    """Triangles joined across shared edges while the union stays convex (Hertel and Mehlhorn)."""
    owner: dict[tuple[int, int], int] = {}
    alive = [list(piece) for piece in pieces]
    for number, piece in enumerate(alive):
        for corner in range(len(piece)):
            owner[(piece[corner], piece[(corner + 1) % len(piece)])] = number
    for number in range(len(alive)):
        changed = True
        while changed and alive[number]:
            changed = False
            piece = alive[number]
            for corner in range(len(piece)):
                start, end = piece[corner], piece[(corner + 1) % len(piece)]
                other = owner.get((end, start))
                if other is None or other == number or not alive[other]:
                    continue
                theirs = alive[other]
                at = theirs.index(start)
                rest = [theirs[(at + step) % len(theirs)] for step in range(1, len(theirs) - 1)]
                joined = piece[:corner + 1] + rest + piece[corner + 1:]
                if not _convex(points[joined], tolerance):
                    continue
                alive[number], alive[other] = joined, []
                for index in range(len(joined)):
                    owner[(joined[index], joined[(index + 1) % len(joined)])] = number
                changed = True
                break
    return [piece for piece in alive if piece]


def convex_pieces(polygon: np.ndarray) -> list[np.ndarray] | None:
    """Corner indices of convex pieces covering the planar polygon ``(K, 3)``; None when it is convex already.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.mesh._convex import convex_pieces
    >>> square = np.array([[0.0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]])
    >>> convex_pieces(square) is None
    True
    >>> ell = np.array([[0.0, 0, 0], [2, 0, 0], [2, 1, 0], [1, 1, 0], [1, 2, 0], [0, 2, 0]])
    >>> sorted(len(piece) for piece in convex_pieces(ell))
    [4, 4]
    """
    points = flat_corners(polygon)
    tolerance = EPSILON * max(float(np.ptp(points, axis=0).max()), 1.0) ** 2
    if _convex(points, tolerance) and len(np.unique(np.round(points, 12), axis=0)) == len(points):
        return None
    pieces = _merged([list(triangle) for triangle in _triangles(points, tolerance)], points, tolerance)
    return [np.array(piece, dtype=np.intp) for piece in pieces]
