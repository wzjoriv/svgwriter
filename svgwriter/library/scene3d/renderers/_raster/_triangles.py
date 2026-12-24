"""
A world as triangles for the raster renderer: camera-space corners, the face each comes from, corner normals
for smooth shading, and the faces' colors, opacities and whether they lie on the ground.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from ..._constants import PLANE_TOLERANCE
from ..._math import face_normals, transform_points, unit

if TYPE_CHECKING:
    from ...camera import Camera
    from ...materials import Material
    from ...mesh import Mesh

__all__ = ["Triangles", "gather", "near_clip"]


@dataclass(frozen=True)
class Triangles:
    """Triangles in camera space and what the faces they come from look like.

    Attributes
    ----------
    corners : numpy.ndarray
        Camera-space corners ``(T, 3, 3)``.
    normals : numpy.ndarray
        Unit normals at the corners ``(T, 3, 3)``, turned towards the camera (the face normal at all three
        unless the mesh has vertex normals).
    face : numpy.ndarray
        The face each triangle comes from ``(T,)``.
    colors : numpy.ndarray
        Each face's color lit by its own normal ``(F, 3)``.
    opacity : numpy.ndarray
        Each face's opacity ``(F,)``.
    lying : numpy.ndarray
        Whether each face lies on the ground ``(F,)``.
    smooth : list of tuple
        For each mesh with vertex normals: its material, its first and last face, and its face colors or None.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers._raster._triangles import gather
    >>> made = gather(scene3d.box(), scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20), None, None, [])
    >>> made.corners.shape, len(made.colors)   # three faces turned to the camera, two triangles each
    ((6, 3, 3), 6)
    """

    corners: np.ndarray
    normals: np.ndarray
    face: np.ndarray
    colors: np.ndarray
    opacity: np.ndarray
    lying: np.ndarray
    smooth: list[tuple[Material, int, int, np.ndarray | None]]


def gather(meshes: object, camera: Camera, light: np.ndarray | None, ground: float | None,
           top: list[tuple[Mesh, np.ndarray]]) -> Triangles:
    """The faces of the meshes the camera may see as triangles, back faces culled; labels ``on_top`` go to *top*.

    Parameters
    ----------
    meshes : Node
        The world, or any node.
    camera : Camera
        Where the view looks from.
    light : numpy.ndarray or None
        Unit direction towards the light in camera space; None for the key light.
    ground : float or None
        The height of a ground that catches shadows, for :attr:`Triangles.lying`.
    top : list
        Filled with the label meshes that paint over everything, with their world matrices.

    Returns
    -------
    Triangles
        The triangles, culled faces left out.
    """
    from ..._constants import KEY_LIGHT
    from ...render.project import drawn
    from ...render.visibility import facing

    view = np.linalg.inv(np.asarray(camera.world_matrix))
    toward = unit(np.asarray(KEY_LIGHT, dtype=float)) if light is None else light
    parts: dict[str, list[np.ndarray]] = {name: [] for name in ("corners", "normals", "face", "colors", "opacity", "planes")}
    smooth: list[tuple[Material, int, int, np.ndarray | None]] = []
    spread: list[np.ndarray] = []
    total = 0
    for mesh, matrix, over in drawn(meshes, camera):  # type: ignore[arg-type]
        if over:
            top.append((mesh, matrix))
            continue
        if not len(mesh.faces):
            continue
        world = transform_points(matrix, mesh.vertices)
        spread.append(world)
        mirrored = bool(np.linalg.det(matrix[:3, :3]) < 0)
        to_camera = view @ matrix
        points = transform_points(to_camera, mesh.vertices)
        rows = mesh.faces[:, ::-1] if mirrored else mesh.faces
        keep, turned = facing(points[rows], camera, double_sided=mesh.material.double_sided)
        material = mesh.material
        tint = mesh.face_colors
        colors = np.clip(material.shade(turned, toward) if tint is None else material.shade(turned, toward, tint), 0.0, 1.0)
        triangles, owners = _fan(mesh, mirrored)
        chosen = keep[owners]
        triangles, owners = triangles[chosen], owners[chosen]
        corners = points[triangles]
        vertex_normals = getattr(mesh, "vertex_normals", None)
        if vertex_normals is None:
            normals = np.repeat(turned[owners][:, None, :], 3, axis=1)
        else:
            mapped = unit(np.asarray(vertex_normals, dtype=float) @ np.linalg.inv(to_camera[:3, :3]))
            raw = unit(face_normals(points[rows]))
            flip = np.where((raw * turned).sum(axis=1) < 0, -1.0, 1.0)
            normals = mapped[triangles] * flip[owners][:, None, None]
            smooth.append((material, total, total + len(mesh.faces), tint))
        parts["corners"].append(corners)
        parts["normals"].append(normals)
        parts["face"].append(owners + total)
        parts["colors"].append(colors)
        parts["opacity"].append(np.full(len(mesh.faces), material.opacity))
        parts["planes"].append(_planes(world[mesh.faces]))
        total += len(mesh.faces)
    if not total:
        empty = np.zeros((0, 3, 3))
        return Triangles(empty, empty, np.zeros(0, dtype=np.intp), np.zeros((0, 3)), np.zeros(0), np.zeros(0, bool), [])
    joined = {name: np.concatenate(values) for name, values in parts.items()}
    planes = joined["planes"]
    lying = np.zeros(total, dtype=bool)
    if ground is not None:
        epsilon = PLANE_TOLERANCE * max(float(np.ptp(np.concatenate(spread), axis=0).max()), 1.0)
        lying = (np.abs(planes[:, 1]) > 1 - PLANE_TOLERANCE) & (np.abs(planes[:, 1] * ground + planes[:, 3]) <= epsilon)
    return Triangles(joined["corners"], joined["normals"], joined["face"], joined["colors"], joined["opacity"], lying, smooth)


def near_clip(made: Triangles, near: float, far: float) -> Triangles:
    """*made* with the triangles that cross the camera's near or far limit cut to between them.

    The cut pieces are fanned into triangles again; their corner normals are blended from the triangle's.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.renderers._raster._triangles import Triangles, near_clip
    >>> corners = np.array([[[0.0, 0, 1], [1, 0, -1], [0, 1, -1]]])
    >>> made = Triangles(corners, np.zeros((1, 3, 3)), np.zeros(1, int), np.zeros((1, 3)), np.ones(1), np.zeros(1, bool), [])
    >>> clipped = near_clip(made, 0.5, 100)
    >>> len(clipped.corners), bool((clipped.corners[..., 2] <= -0.5 + 1e-9).all())
    (2, True)
    """
    depth = -made.corners[..., 2]
    inside = (depth >= near).all(axis=1) & (depth <= far).all(axis=1)
    gone = (depth < near).all(axis=1) | (depth > far).all(axis=1)
    cut = np.flatnonzero(~inside & ~gone)
    whole = np.flatnonzero(inside)
    if not len(cut):
        return _take(made, whole)
    from ...render.polygons import split

    planes = np.array([[0.0, 0.0, -1.0, -near], [0.0, 0.0, 1.0, far]])
    corners: list[np.ndarray] = []
    normals: list[np.ndarray] = []
    owners: list[int] = []
    for index in cut.tolist():
        piece = made.corners[index]
        for plane in planes:
            piece = split(piece, piece @ plane[:3] + plane[3], 1e-12)[0]
            if len(piece) < 3:
                break
        if len(piece) < 3:
            continue
        weights = _weights(made.corners[index], piece)
        blended = unit(weights @ made.normals[index])
        for second in range(1, len(piece) - 1):
            corners.append(piece[[0, second, second + 1]])
            normals.append(blended[[0, second, second + 1]])
            owners.append(index)
    kept = _take(made, whole)
    if not corners:
        return kept
    extra = np.asarray(owners)
    return Triangles(np.concatenate([kept.corners, np.stack(corners)]), np.concatenate([kept.normals, np.stack(normals)]),
                     np.concatenate([kept.face, made.face[extra]]), made.colors, made.opacity, made.lying, made.smooth)


def _take(made: Triangles, rows: np.ndarray) -> Triangles:
    return Triangles(made.corners[rows], made.normals[rows], made.face[rows], made.colors, made.opacity, made.lying,
                     made.smooth)


def _weights(triangle: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Barycentric weights ``(N, 3)`` of *points* in the plane of *triangle* ``(3, 3)``."""
    a, b, c = triangle
    normal = np.cross(b - a, c - a)
    area = float(normal @ normal)
    if area <= 0:
        return np.full((len(points), 3), 1 / 3)
    second = np.cross(points - a, c - a) @ normal
    third = np.cross(b - a, points - a) @ normal
    second, third = second / area, third / area
    return np.column_stack([1 - second - third, second, third])


def _fan(mesh: Mesh, mirrored: bool) -> tuple[np.ndarray, np.ndarray]:
    """The mesh's faces (their convex pieces) as triangles of vertex indices ``(T, 3)`` and the face of each."""
    split = mesh._convex_split()
    if split is None:
        rows = mesh.faces[:, ::-1] if mirrored else mesh.faces
        count, corners = rows.shape
        seconds = np.arange(1, corners - 1)
        triangles = np.stack([np.repeat(rows[:, :1], corners - 2, axis=1), rows[:, seconds], rows[:, seconds + 1]], axis=-1)
        return triangles.reshape(-1, 3), np.repeat(np.arange(count), corners - 2)
    pieces, owners = split
    fans: list[list[int]] = []
    faces: list[int] = []
    for piece, owner in zip(pieces, owners.tolist(), strict=True):
        ring = piece[::-1] if mirrored else piece
        for second in range(1, len(ring) - 1):
            fans.append([int(ring[0]), int(ring[second]), int(ring[second + 1])])
            faces.append(owner)
    return np.asarray(fans, dtype=np.intp).reshape(-1, 3), np.asarray(faces, dtype=np.intp)


def _planes(polygons: np.ndarray) -> np.ndarray:
    from ...render.bsp import face_planes

    return face_planes(polygons)
