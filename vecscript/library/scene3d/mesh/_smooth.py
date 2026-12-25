"""
Smooth vertex normals derived from a mesh's own faces: each vertex's faces averaged by their corner angles,
with vertices split where faces meet at more than the crease angle.
"""

from __future__ import annotations

import numpy as np

from .._constants import CREASE_TOLERANCE, EPSILON
from .._math import face_normals, unit

__all__ = ["smooth_normals"]


def smooth_normals(vertices: np.ndarray, faces: np.ndarray, sizes: np.ndarray, crease: float
                   ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vertices, faces and unit vertex normals of a smooth surface over *faces*.

    Each vertex's normal is the mean of the normals of the faces around it, weighted by the angle each face
    makes at the vertex (a plain mean where those angles are all zero). Faces around a vertex fall into
    groups of faces whose normals turn by at most *crease* degrees from one to the next; a vertex shared by
    several groups is copied once per further group, so each side of a sharp edge keeps its own normal.
    Running it again on its own result changes nothing.

    Parameters
    ----------
    vertices : numpy.ndarray
        Corner positions ``(N, 3)``.
    faces : numpy.ndarray
        Vertex indices ``(M, K)``, shorter faces padded with their last index.
    sizes : numpy.ndarray
        Corners of each face ``(M,)``.
    crease : float
        Largest angle in degrees between neighbouring faces that still shade as one surface.

    Returns
    -------
    tuple of numpy.ndarray
        The vertices (copies appended after the originals), the faces naming them and the normals.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.mesh._smooth import smooth_normals
    >>> cube = scene3d.box()
    >>> points, faces, normals = smooth_normals(cube.vertices, cube.faces, cube.face_sizes, 30)
    >>> points.shape, normals[faces[0]].tolist()
    ((24, 3), [[0.0, 0.0, -1.0], [0.0, 0.0, -1.0], [0.0, 0.0, -1.0], [0.0, 0.0, -1.0]])
    >>> points, faces, normals = smooth_normals(cube.vertices, cube.faces, cube.face_sizes, 100)
    >>> points.shape, normals[0].round(3).tolist()
    ((8, 3), [-0.577, -0.577, -0.577])
    """
    count, width = faces.shape
    slot = np.arange(width)[None, :]
    real = slot < sizes[:, None]
    ahead = np.take_along_axis(faces, (slot + 1) % sizes[:, None], axis=1)
    behind = np.take_along_axis(faces, (slot - 1) % sizes[:, None], axis=1)
    out, back = unit(vertices[ahead] - vertices[faces]), unit(vertices[behind] - vertices[faces])
    angle = np.arccos(np.clip(np.einsum("mkc,mkc->mk", out, back), -1.0, 1.0))
    usable = (np.linalg.norm(out, axis=2) > EPSILON) & (np.linalg.norm(back, axis=2) > EPSILON)
    weight = np.where(real & usable, angle, 0.0)[real]
    normals = unit(face_normals(vertices[faces]))
    owner = np.broadcast_to(np.arange(count)[:, None], faces.shape)[real]
    corner_vertex = faces[real]
    corner_normal = normals[owner]
    flat = np.linalg.norm(corner_normal, axis=1) <= EPSILON
    limit = np.cos(np.radians(crease) + CREASE_TOLERANCE)
    mean = _summed(len(vertices), corner_vertex, corner_normal)
    calm = np.ones(len(vertices), dtype=bool)
    within = (np.einsum("ij,ij->i", corner_normal, unit(mean)[corner_vertex]) >= np.cos(np.radians(crease) / 2 + CREASE_TOLERANCE)) | flat
    np.logical_and.at(calm, corner_vertex, within)
    target = corner_vertex.copy()
    extra: list[int] = []
    order = np.argsort(corner_vertex, kind="stable")
    edges = np.searchsorted(corner_vertex[order], np.arange(len(vertices) + 1))
    for vertex in np.flatnonzero(~calm).tolist():
        corners = order[edges[vertex]:edges[vertex + 1]]
        groups = _groups(corner_normal[corners], flat[corners], limit)
        for group in range(1, int(groups.max()) + 1):
            target[corners[groups == group]] = len(vertices) + len(extra)
            extra.append(vertex)
    points = np.concatenate([vertices, vertices[extra]]) if extra else vertices
    total = len(points)
    weighted = _summed(total, target, corner_normal * weight[:, None])
    plain = _summed(total, target, corner_normal)
    lengths = np.linalg.norm(weighted, axis=1, keepdims=True)
    result = unit(np.where(lengths > EPSILON, weighted, plain))
    table = faces.copy()
    table[real] = target
    padded = np.take_along_axis(table, np.minimum(slot, sizes[:, None] - 1), axis=1)
    return points, padded, result


def _summed(count: int, index: np.ndarray, values: np.ndarray) -> np.ndarray:
    total = np.zeros((count, 3))
    np.add.at(total, index, values)
    return total


def _groups(normals: np.ndarray, flat: np.ndarray, limit: float) -> np.ndarray:
    """Group numbers of the faces around one vertex: chains of faces turning by at most the crease; faces with
    no normal join group 0."""
    groups = np.full(len(normals), -1)
    near = (normals @ normals.T) >= limit
    number = 0
    for start in range(len(normals)):
        if groups[start] >= 0 or flat[start]:
            continue
        groups[start] = number
        stack = [start]
        while stack:
            here = stack.pop()
            for other in np.flatnonzero(near[here] & (groups < 0) & ~flat).tolist():
                groups[other] = number
                stack.append(other)
        number += 1
    groups[groups < 0] = 0
    return groups
