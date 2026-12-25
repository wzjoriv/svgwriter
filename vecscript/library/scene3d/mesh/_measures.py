"""
What a mesh measures and how its faces meet: corners welded by position, triangles, area, volume, centroid,
whether it is closed, and the table of its edges with the faces on each side.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .._constants import WELD_TOLERANCE

__all__ = ["Edges", "Topology", "area", "surface_centroid", "topology", "volume_and_centroid"]


@dataclass(frozen=True)
class Edges:
    """Each edge of a mesh once: its two corners and the faces on its sides.

    Attributes
    ----------
    corners : numpy.ndarray
        ``(E, 2)`` vertex indices of the ends.
    faces : numpy.ndarray
        ``(E, 2)`` the face on each side; ``-1`` on the second side of a border edge.
    """

    corners: np.ndarray
    faces: np.ndarray


@dataclass(frozen=True)
class Topology:
    """A mesh's welded corners, triangles and edges, worked out once.

    Attributes
    ----------
    ids : numpy.ndarray
        ``(N,)`` for each vertex, the index of the first vertex at its position.
    triangles : numpy.ndarray
        ``(T, 3)`` vertex indices of a fan of each face, with no repeated corner.
    owners : numpy.ndarray
        ``(T,)`` the face each triangle is part of.
    closed : bool
        Whether every edge has a face on each side, the two running opposite ways (watertight, one way out).
    edges : Edges
        The edge table.
    """

    ids: np.ndarray
    triangles: np.ndarray
    owners: np.ndarray
    closed: bool
    edges: Edges


def topology(vertices: np.ndarray, faces: np.ndarray, sizes: np.ndarray) -> Topology:
    """The :class:`Topology` of a mesh.

    Parameters
    ----------
    vertices : numpy.ndarray
        ``(N, 3)`` corner positions.
    faces : numpy.ndarray
        ``(M, K)`` vertex indices, short faces padded with their last index.
    sizes : numpy.ndarray
        ``(M,)`` corners of each face.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.mesh._measures import topology
    >>> cube = scene3d.box()
    >>> found = topology(cube.vertices, cube.faces, cube.face_sizes)
    >>> found.closed, len(found.triangles), len(found.edges.corners)
    (True, 12, 12)
    """
    count = len(vertices)
    ids = _welded(vertices)
    widest = faces.shape[1]
    columns = np.arange(widest)
    following = (columns[None, :] + 1) % sizes[:, None]
    inside = columns[None, :] < sizes[:, None]
    start = ids[faces]
    end = ids[np.take_along_axis(faces, following, axis=1)]
    owner = np.broadcast_to(np.arange(len(faces))[:, None], faces.shape)
    keep = inside & (start != end)
    start, end, owner = start[keep], end[keep], owner[keep]
    closed = bool(len(start)) and np.array_equal(np.sort(start * count + end), np.sort(end * count + start))
    low, high = np.minimum(start, end), np.maximum(start, end)
    unique, inverse, counts = np.unique(low * count + high, return_inverse=True, return_counts=True)
    order = np.argsort(inverse, kind="stable")
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]]).astype(np.intp)
    side_a = owner[order[starts]]
    side_b = np.where(counts >= 2, owner[order[np.minimum(starts + 1, len(order) - 1)]], -1)
    corners = np.stack([unique // count, unique % count], axis=-1).astype(np.intp)
    triangles, owners = _fans(faces, sizes)
    return Topology(ids, triangles, owners, closed, Edges(corners, np.stack([side_a, side_b], axis=-1)))


def _welded(vertices: np.ndarray) -> np.ndarray:
    """For each vertex, the first vertex at the same position (within the weld tolerance of the mesh's size)."""
    if not len(vertices):
        return np.zeros(0, dtype=np.intp)
    size = float(np.ptp(vertices, axis=0).max())
    step = WELD_TOLERANCE * max(size, 1e-300)
    keys = np.round(vertices / step).astype(np.int64)
    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    return first[inverse.reshape(-1)].astype(np.intp)


def _fans(faces: np.ndarray, sizes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each face as a fan of triangles from its first corner, padding and repeated corners left out."""
    widest = faces.shape[1]
    if widest < 3:
        return np.zeros((0, 3), dtype=np.intp), np.zeros(0, dtype=np.intp)
    steps = np.arange(1, widest - 1)
    triangles = np.stack([np.broadcast_to(faces[:, :1], (len(faces), len(steps))), faces[:, steps], faces[:, steps + 1]],
                         axis=-1)
    owners = np.broadcast_to(np.arange(len(faces))[:, None], (len(faces), len(steps)))
    keep = (steps[None, :] + 1 < sizes[:, None]) & (triangles[..., 0] != triangles[..., 1]) \
        & (triangles[..., 1] != triangles[..., 2]) & (triangles[..., 0] != triangles[..., 2])
    return triangles[keep].reshape(-1, 3), owners[keep]


def _weights(vertices: np.ndarray, triangles: np.ndarray, normals: np.ndarray) -> np.ndarray:
    """Twice the area of each triangle, signed along the unit normal of its face (so the fan of a face that is
    not convex still adds up to the face's area)."""
    a, b, c = (vertices[triangles[:, k]] for k in range(3))
    return np.einsum("ij,ij->i", np.cross(b - a, c - a), normals)


def area(vertices: np.ndarray, triangles: np.ndarray, normals: np.ndarray) -> float:
    """The total area of the faces *triangles* cover; *normals* are the unit normals of their faces.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.mesh._measures import area
    >>> area(np.array([[0.0, 0, 0], [2, 0, 0], [0, 2, 0]]), np.array([[0, 1, 2]]), np.array([[0.0, 0, 1]]))
    2.0
    """
    return float(_weights(vertices, triangles, normals).sum() / 2)


def volume_and_centroid(vertices: np.ndarray, triangles: np.ndarray) -> tuple[float, np.ndarray]:
    """The signed volume of a closed surface of *triangles* and the centroid of that volume.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.mesh._measures import volume_and_centroid
    >>> cube = scene3d.box(2, 2, 2).transformed([[1, 0, 0, 1], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
    >>> found = cube._topology
    >>> volume, middle = volume_and_centroid(cube.vertices, found.triangles)
    >>> round(volume, 9), middle.round(9).tolist()
    (8.0, [1.0, 0.0, 0.0])
    """
    origin = vertices.mean(axis=0)
    a, b, c = (vertices[triangles[:, k]] - origin for k in range(3))
    parts = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0
    total = float(parts.sum())
    if abs(total) <= 0:
        return 0.0, origin
    return total, origin + (parts[:, None] * (a + b + c)).sum(axis=0) / (4.0 * total)


def surface_centroid(vertices: np.ndarray, triangles: np.ndarray, normals: np.ndarray) -> np.ndarray:
    """The area-weighted middle of the faces *triangles* cover (for open surfaces).

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.mesh._measures import surface_centroid
    >>> corners = np.array([[0.0, 0, 0], [3, 0, 0], [0, 3, 0]])
    >>> surface_centroid(corners, np.array([[0, 1, 2]]), np.array([[0.0, 0, 1]])).tolist()
    [1.0, 1.0, 0.0]
    """
    a, b, c = (vertices[triangles[:, k]] for k in range(3))
    weights = _weights(vertices, triangles, normals)
    if not weights.sum() > 0:
        return vertices.mean(axis=0) if len(vertices) else np.zeros(3)
    return (weights[:, None] * (a + b + c) / 3.0).sum(axis=0) / weights.sum()


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
