"""
Flat outlines from meshes: a cross-section where a plane cuts a mesh, and the projection of a mesh seen from
one side, both as 2D paths.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from .._math import unit, view_frame
from .._outlines import flat_path, signed_area
from .._units import inside, world_length

if TYPE_CHECKING:
    from ....model.elements import Path
    from ....types import LengthLike, Point3DLike
    from . import Mesh

__all__ = ["projection", "section"]


def section(mesh: Mesh, normal: str | Point3DLike, at: LengthLike) -> Path:
    """The loops where the plane ``point . normal = at`` cuts *mesh*, drawn as seen from the side *normal* faces.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.mesh._slicing import section
    >>> str(section(scene3d.box(2, 2, 2), "z", 0).d)
    'M1 1 L-1 1 L-1 -1 L1 -1 Z'
    """
    right, up = view_frame(normal)
    facing = unit(np.cross(right, up))
    with inside(mesh):
        level = world_length(at, "section offset")
    found = mesh._topology
    points = mesh.vertices
    triangles = found.ids[found.triangles]
    height = points @ facing - level
    above = height >= 0
    count = above[triangles].sum(axis=1)
    cut = triangles[(count == 1) | (count == 2)]
    links: dict[tuple[int, int], list[tuple[int, int]]] = {}
    places: dict[tuple[int, int], np.ndarray] = {}
    for corners in cut.tolist():
        ends = []
        for a, b in ((corners[0], corners[1]), (corners[1], corners[2]), (corners[2], corners[0])):
            if above[a] != above[b]:
                key = (a, b) if a < b else (b, a)
                if key not in places:
                    share = height[key[0]] / (height[key[0]] - height[key[1]])
                    places[key] = points[key[0]] + share * (points[key[1]] - points[key[0]])
                ends.append(key)
        if len(ends) == 2 and ends[0] != ends[1]:
            links.setdefault(ends[0], []).append(ends[1])
            links.setdefault(ends[1], []).append(ends[0])
    loops = []
    seen: set[tuple[int, int]] = set()
    for start in links:
        if start in seen:
            continue
        loop, previous, current = [start], None, start
        seen.add(start)
        while True:
            options = [key for key in links[current] if key != previous and key not in seen]
            if not options:
                break
            previous, current = current, options[0]
            seen.add(current)
            loop.append(current)
        if len(loop) >= 3:
            loops.append(np.array([places[key] for key in loop]))
    return flat_path([_straightened(_flat(loop, right, up)) for loop in loops], close=True)


def projection(mesh: Mesh, direction: str | Point3DLike) -> Path:
    """The outline of *mesh* seen from far along *direction*: the union of its faces projected flat.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.mesh._slicing import projection
    >>> projection(scene3d.box(2, 1, 1), "front").bbox
    BBox(x=-1.0, y=-0.5, width=2.0, height=1.0)
    """
    from ....ops import simplify

    right, up = view_frame(direction)
    toward = unit(np.cross(right, up))
    faces = mesh.face_list()
    normals = mesh.face_normals
    keep = (normals @ toward > 1e-9) if mesh.closed else np.abs(normals @ toward) > 1e-9
    polygons = []
    for face, shown in zip(faces, keep.tolist(), strict=True):
        if shown:
            flat = _flat(mesh.vertices[face], right, up)
            polygons.append(flat if signed_area(flat) > 0 else flat[::-1])
    if not polygons:
        return flat_path([], close=True)
    outline = flat_path(polygons, close=True)
    from ....model.elements import Path

    return Path(d=simplify(outline.d), fill_rule="evenodd")


def _flat(points: np.ndarray, right: np.ndarray, up: np.ndarray) -> np.ndarray:
    """3D points as page points (y down) of a drawing whose right and up are *right* and *up*."""
    return np.stack([points @ right, -(points @ up)], axis=-1)


def _straightened(points: np.ndarray) -> np.ndarray:
    """*points* of a closed loop without the corners that lie on the line through their neighbors."""
    size = max(float(np.ptp(points, axis=0).max()), 1e-300)
    points = points[np.abs(points - np.roll(points, 1, axis=0)).max(axis=1) > 1e-12 * size]
    while len(points) > 3:
        before, after = np.roll(points, 1, axis=0) - points, np.roll(points, -1, axis=0) - points
        bend = np.abs(before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0])
        straight = bend <= 1e-9 * size * size
        if not straight.any():
            break
        points = points[~straight] if (~straight).sum() >= 3 else points[:3]
    return points


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
