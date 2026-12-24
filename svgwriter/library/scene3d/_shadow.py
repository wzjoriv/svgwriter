"""
Shadows on the ground: what the light casts onto a :class:`~svgwriter.scene3d.Ground`, as flat outlines in the view.

Planar shadows push every face turned to the light along it onto the ground plane; turned the same way,
the pushed faces overlap without holes, so one path with the nonzero rule paints their union. Contact
shadows are an ellipse under each object of the world, the size of its footprint.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ._constants import SHADOW_SEGMENTS
from ._math import face_normals, transform_points
from .render.clip import clip, view_planes
from .render.polygons import Polygons

if TYPE_CHECKING:
    from .camera import Camera
    from .ground import Ground
    from .mesh import Mesh
    from .world import Node

__all__ = ["above_ground", "shadow_outlines"]

_GRAZING = 1e-3
"""Lights closer than this to level (the y of the unit direction) cast no planar shadow: it would run off forever."""


def above_ground(camera: Camera, level: float) -> bool:
    """Whether *camera* looks at the ground from above, so shadows on it can show.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d._shadow import above_ground
    >>> above_ground(scene3d.PerspectiveCamera().orbit(elevation=30), 0.0)
    True
    >>> above_ground(scene3d.PerspectiveCamera().orbit(elevation=-30), 0.0)
    False
    """
    from .camera import PerspectiveCamera

    frame = np.asarray(camera.world_matrix)
    if isinstance(camera, PerspectiveCamera):
        return bool(frame[1, 3] > level)
    return bool(frame[1, 2] > 0)


def _meshes(root: Node) -> list[tuple[Mesh, np.ndarray]]:
    """The visible meshes at or below *root* with their world matrices (labels cast no shadow)."""
    from .mesh import Mesh
    from .world import placed

    parent = root.parent
    slot = None if parent is None else parent._slot(root)
    base = np.eye(4) if parent is None else np.asarray(parent.world_matrix)
    return [(node, matrix) for node, matrix in placed(root, base if slot is None else base @ slot)
            if isinstance(node, Mesh) and len(node.faces)]


def _planar(root: Node, ground: Ground, toward: np.ndarray, epsilon: float) -> list[np.ndarray]:
    if toward[1] <= _GRAZING:
        return []
    shapes: list[np.ndarray] = []
    for mesh, matrix in _meshes(root):
        points = transform_points(matrix, mesh.vertices)
        if points[:, 1].max() <= ground.y + epsilon:
            continue
        cast = points - toward[None, :] * ((points[:, 1] - ground.y) / toward[1])[:, None]
        polygons = points[mesh.faces]
        normals = face_normals(polygons) * (1.0 if np.linalg.det(matrix[:3, :3]) >= 0 else -1.0)
        lit = (normals @ toward > epsilon) & (polygons[..., 1].max(axis=1) > ground.y + epsilon)
        shapes.extend(cast[row] for row, keep in zip(mesh.face_list(), lit.tolist(), strict=True) if keep)
    return shapes


def _contact(root: Node, ground: Ground, epsilon: float) -> list[tuple[np.ndarray, float]]:
    from .world import mesh_points

    spots: list[tuple[np.ndarray, float]] = []
    turn = np.linspace(0.0, 2 * np.pi, SHADOW_SEGMENTS, endpoint=False)
    parent = root.parent
    outer = np.eye(4) if parent is None else np.asarray(parent.world_matrix)
    if root.children:
        inner = outer @ np.asarray(root.t)
        placed = [(child, inner if (slot := root._slot(child)) is None else inner @ slot) for child in root.children]
    else:
        slot = None if parent is None else parent._slot(root)
        placed = [(root, outer if slot is None else outer @ slot)]
    for child, matrix in placed:
        points = mesh_points(child, matrix)
        if points is None or points[:, 1].max() <= ground.y + epsilon:
            continue
        low, high = points.min(axis=0), points.max(axis=0)
        lift = max(float(low[1]) - ground.y, 0.0)
        strength = max(0.0, 1.0 - lift / max(float(high[1] - low[1]), epsilon))
        if strength <= 0:
            continue
        middle = (low + high) / 2
        ring = np.column_stack([middle[0] + (high[0] - low[0]) / 2 * np.cos(turn), np.full(len(turn), ground.y),
                                middle[2] - (high[2] - low[2]) / 2 * np.sin(turn)])
        spots.append((ring, strength))
    return spots


def shadow_outlines(root: Node, camera: Camera, width: float, height: float, ground: Ground,
                    toward: np.ndarray) -> tuple[list[np.ndarray], list[float]]:
    """The shadows *root* casts on *ground* as viewport outlines, and how dark each is (0 to 1, of the ground's opacity).

    Parameters
    ----------
    root : Node
        What casts the shadows.
    camera : Camera
        Where the view looks from.
    width, height : float
        Viewport size in user units.
    ground : Ground
        The ground and its kind of shadow.
    toward : numpy.ndarray
        Unit vector towards the light in world coordinates.

    Returns
    -------
    tuple of list
        Outlines ``(K, 2)`` in the viewport, and a strength for each.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d._shadow import shadow_outlines
    >>> box = scene3d.box().translate(0, 0.5, 0)
    >>> camera = scene3d.PerspectiveCamera().orbit(elevation=40, distance=6)
    >>> outlines, strengths = shadow_outlines(box, camera, 100, 100, scene3d.Ground(), np.array([0.0, 1.0, 0.0]))
    >>> len(outlines), strengths
    (1, [1.0])
    """
    from .render import to_viewport

    if ground.shadow is None or not above_ground(camera, ground.y):
        return [], []
    points = [transform_points(matrix, mesh.vertices) for mesh, matrix in _meshes(root)]
    if not points:
        return [], []
    epsilon = 1e-9 * max(float(np.ptp(np.concatenate(points), axis=0).max()), 1.0)
    if ground.shadow == "planar":
        shapes = [(shape, 1.0) for shape in _planar(root, ground, toward, epsilon)]
    else:
        shapes = _contact(root, ground, epsilon)
    if not shapes:
        return [], []
    view = np.linalg.inv(np.asarray(camera.world_matrix))
    aspect = width / height
    polygons = Polygons.from_list([transform_points(view, shape) for shape, _ in shapes], np.arange(len(shapes)))
    polygons = clip(polygons, view_planes(camera, aspect), epsilon)
    if not len(polygons):
        return [], []
    flat = Polygons(to_viewport(polygons.points, camera, aspect, width, height), polygons.counts, polygons.source)
    strengths = [shapes[int(index)][1] for index in flat.source]
    return flat.split_list(), strengths
