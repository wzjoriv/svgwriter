"""
Polygons with different corner counts in one flat array, and cutting polygons by planes.

Clipping and plane splitting add corners, so after them the faces of a mesh no longer share one shape.
:class:`Polygons` keeps every corner in one ``(V, D)`` array with a count per polygon, so the work that
touches every corner stays vectorized; only polygons that a plane actually cuts go through :func:`split`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = ["Polygons", "split"]


@dataclass(frozen=True, slots=True)
class Polygons:
    """Polygons stored flat: corners ``(V, D)``, corner counts ``(F,)`` and the face each came from ``(F,)``.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.polygons import Polygons
    >>> squares = Polygons.from_faces(np.zeros((2, 4, 3)))
    >>> len(squares), squares.counts.tolist(), squares.source.tolist()
    (2, [4, 4], [0, 1])
    """

    points: np.ndarray
    counts: np.ndarray
    source: np.ndarray

    @classmethod
    def from_faces(cls, faces: np.ndarray, source: np.ndarray | None = None, corners: np.ndarray | None = None) -> Polygons:
        """Polygons from an ``(M, K, D)`` array of faces, all ``K`` corners of each or those *corners* marks.

        Parameters
        ----------
        faces : numpy.ndarray
            The faces' corners.
        source : numpy.ndarray, optional
            The face each polygon comes from ``(M,)``. Defaults to None, ``0`` to ``M - 1``.
        corners : numpy.ndarray, optional
            A boolean ``(M, K)`` mask of the corners each face has (shorter faces in a padded array).
            Defaults to None, every corner.

        Returns
        -------
        Polygons
            One polygon per face.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> Polygons.from_faces(np.zeros((3, 3, 2)), np.array([4, 5, 6])).points.shape
        (9, 2)
        >>> Polygons.from_faces(np.zeros((2, 4, 2)), corners=np.array([[1, 1, 1, 1], [1, 1, 1, 0]], bool)).counts.tolist()
        [4, 3]
        """
        count, width, dimension = faces.shape
        made = np.arange(count) if source is None else np.asarray(source, dtype=np.intp)
        if corners is None:
            return cls(faces.reshape(count * width, dimension), np.full(count, width, dtype=np.intp), made)
        return cls(faces[corners], corners.sum(axis=1).astype(np.intp), made)

    @classmethod
    def from_list(cls, polygons: list[np.ndarray], source: np.ndarray, dimension: int = 3) -> Polygons:
        """Polygons from a list of ``(K, D)`` arrays and their source faces.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> Polygons.from_list([np.zeros((3, 2)), np.zeros((5, 2))], np.array([0, 0]), 2).counts.tolist()
        [3, 5]
        """
        if not polygons:
            return cls.empty(dimension)
        counts = np.fromiter((len(polygon) for polygon in polygons), dtype=np.intp, count=len(polygons))
        return cls(np.concatenate(polygons), counts, np.asarray(source, dtype=np.intp))

    @classmethod
    def empty(cls, dimension: int = 3) -> Polygons:
        """No polygons.

        Examples
        --------
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> len(Polygons.empty())
        0
        """
        return cls(np.zeros((0, dimension)), np.zeros(0, dtype=np.intp), np.zeros(0, dtype=np.intp))

    @classmethod
    def join(cls, parts: list[Polygons]) -> Polygons:
        """All of *parts*, one after the other.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> one = Polygons.from_faces(np.zeros((1, 3, 3)))
        >>> len(Polygons.join([one, one]))
        2
        """
        parts = [part for part in parts if len(part)]
        if not parts:
            return cls.empty()
        if len(parts) == 1:
            return parts[0]
        return cls(np.concatenate([part.points for part in parts]), np.concatenate([part.counts for part in parts]),
                   np.concatenate([part.source for part in parts]))

    def __len__(self) -> int:
        return len(self.counts)

    @property
    def starts(self) -> np.ndarray:
        """Index of each polygon's first corner in :attr:`points`.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> Polygons.from_list([np.zeros((3, 2)), np.zeros((5, 2))], np.array([0, 1]), 2).starts.tolist()
        [0, 3]
        """
        return np.cumsum(self.counts) - self.counts

    def polygon(self, index: int) -> np.ndarray:
        """The corners ``(K, D)`` of polygon *index*.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> Polygons.from_faces(np.arange(12.0).reshape(2, 3, 2)).polygon(1)[0].tolist()
        [6.0, 7.0]
        """
        start = int(self.counts[:index].sum())
        return self.points[start:start + int(self.counts[index])]

    def polygons(self, index: np.ndarray) -> list[np.ndarray]:
        """The corners ``(K, D)`` of each polygon at the indices *index*, in that order.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> both = Polygons.from_list([np.zeros((3, 2)), np.ones((4, 2))], np.array([0, 1]), 2)
        >>> [part.shape for part in both.polygons(np.array([1, 0]))]
        [(4, 2), (3, 2)]
        """
        starts, counts = self.starts[index].tolist(), self.counts[index].tolist()
        return [self.points[start:start + count] for start, count in zip(starts, counts, strict=True)]

    def split_list(self) -> list[np.ndarray]:
        """Every polygon as its own ``(K, D)`` array.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> [part.shape for part in Polygons.from_faces(np.zeros((2, 3, 2))).split_list()]
        [(3, 2), (3, 2)]
        """
        return np.split(self.points, np.cumsum(self.counts)[:-1]) if len(self) else []

    def take(self, index: np.ndarray) -> Polygons:
        """The polygons at *index* (indices or a mask), in that order.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> both = Polygons.from_list([np.zeros((3, 2)), np.ones((4, 2))], np.array([0, 1]), 2)
        >>> picked = both.take(np.array([1, 0]))
        >>> picked.counts.tolist(), picked.points[0].tolist()
        ([4, 3], [1.0, 1.0])
        """
        if np.asarray(index).dtype == bool:
            return Polygons(self.points[np.repeat(index, self.counts)], self.counts[index], self.source[index])
        index = np.asarray(index, dtype=np.intp)
        counts = self.counts[index]
        offsets = np.cumsum(counts) - counts
        corners = np.repeat(self.starts[index] - offsets, counts) + np.arange(int(counts.sum()))
        return Polygons(self.points[corners], counts, self.source[index])

    def extent(self, values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Smallest and largest of per-corner *values* ``(V, ...)`` over each polygon: two ``(F, ...)`` arrays.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> both = Polygons.from_list([np.zeros((3, 2)), np.zeros((2, 2))], np.array([0, 1]), 2)
        >>> [part.tolist() for part in both.extent(np.array([1.0, -2.0, 3.0, 5.0, 4.0]))]
        [[-2.0, 4.0], [3.0, 5.0]]
        """
        if not len(self):
            empty = np.zeros((0, *values.shape[1:]))
            return empty, empty
        starts = self.starts
        return np.minimum.reduceat(values, starts, axis=0), np.maximum.reduceat(values, starts, axis=0)

    def signed_areas(self) -> np.ndarray:
        """Signed area of each 2D polygon, positive when its corners turn counter-clockwise (y up).

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> Polygons.from_faces(np.array([[[0.0, 0.0], [2.0, 0.0], [2.0, 1.0]]])).signed_areas().tolist()
        [1.0]
        """
        if not len(self):
            return np.zeros(0)
        x, y = self.points[:, 0], self.points[:, 1]
        following = np.arange(len(x)) + 1
        ends = np.cumsum(self.counts) - 1
        following[ends] = self.starts
        cross = x * y[following] - x[following] * y
        return np.add.reduceat(cross, self.starts) / 2


def split(polygon: np.ndarray, distances: np.ndarray, epsilon: float) -> tuple[np.ndarray, np.ndarray]:
    """*polygon* ``(K, D)`` cut by a plane: the parts with *distances* above and below zero.

    Corners within *epsilon* of the plane go to both parts. A part with fewer than three corners comes
    back empty.

    Parameters
    ----------
    polygon : numpy.ndarray
        The corners.
    distances : numpy.ndarray
        Signed distance of each corner from the plane.
    epsilon : float
        Distances this close to zero count as on the plane.

    Returns
    -------
    tuple of numpy.ndarray
        The front part and the back part.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.polygons import split
    >>> square = np.array([[0.0, 0.0], [2.0, 0.0], [2.0, 2.0], [0.0, 2.0]])
    >>> front, back = split(square, square[:, 0] - 1.0, 1e-9)
    >>> front.tolist(), len(back)
    ([[1.0, 0.0], [2.0, 0.0], [2.0, 2.0], [1.0, 2.0]], 4)
    """
    front: list[list[float]] = []
    back: list[list[float]] = []
    corners = polygon.tolist()
    heights = np.asarray(distances, dtype=float).tolist()
    count = len(corners)
    for i in range(count):
        here, there = heights[i], heights[(i + 1) % count]
        point = corners[i]
        if here >= -epsilon:
            front.append(point)
        if here <= epsilon:
            back.append(point)
        if (here > epsilon and there < -epsilon) or (here < -epsilon and there > epsilon):
            share = here / (here - there)
            cut = [start + (end - start) * share for start, end in zip(point, corners[(i + 1) % count], strict=True)]
            front.append(cut)
            back.append(cut)
    empty = np.zeros((0, polygon.shape[1]))
    return (np.array(front) if len(front) >= 3 else empty), (np.array(back) if len(back) >= 3 else empty)
