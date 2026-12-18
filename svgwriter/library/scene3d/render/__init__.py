"""
Rendering a world to flat faces: camera transform and projection (``project``), back-face culling and
painter's sort (``visibility``) and SVG paths (``emit``).

Examples
--------
>>> from svgwriter import scene3d
>>> from svgwriter.library.scene3d.render import render
>>> faces = render(scene3d.box(), scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20), 100, 100)
>>> len(faces), faces[0].points.shape
(3, (4, 2))
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ....model.color import Color
from .._constants import KEY_LIGHT
from .._math import unit
from .project import camera_space, collect, to_viewport
from .visibility import facing, paint_order

if TYPE_CHECKING:
    from ..camera import Camera
    from ..world import Node
    from .emit import Face

__all__ = ["render"]


def render(root: Node, camera: Camera, width: float, height: float) -> list[Face]:
    """The visible faces of *root* and the nodes below it, farthest first, in viewport coordinates.

    Parameters
    ----------
    root : Node
        The world, or any node, to draw.
    camera : Camera
        Where to look from.
    width, height : float
        Viewport size in user units; y grows down, as on the page.

    Returns
    -------
    list of Face
        Faces in painting order.
    """
    from .emit import Face

    view = np.linalg.inv(np.asarray(camera.world_matrix))
    light = unit(np.asarray(KEY_LIGHT, dtype=float))
    aspect = width / height
    found: list[tuple[np.ndarray, np.ndarray, np.ndarray, float]] = []
    for mesh, matrix in collect(root):
        polygons = camera_space(view @ matrix, mesh.vertices, mesh.faces, mirrored=np.linalg.det(matrix[:3, :3]) < 0)
        keep, normals = facing(polygons, camera, double_sided=mesh.material.double_sided)
        if not keep.any():
            continue
        polygons = polygons[keep]
        colors = np.clip(mesh.material.shade(normals[keep], light), 0.0, 1.0)
        depth = np.stack([-polygons[..., 2].min(axis=1), -polygons[..., 2].mean(axis=1)], axis=-1)
        for polygon, color, distance in zip(to_viewport(polygons, camera, aspect, width, height), colors, depth,
                                            strict=True):
            found.append((polygon, color, distance, mesh.material.opacity))
    if not found:
        return []
    hexes = Color(np.array([color for _, color, _, _ in found])).hex
    order = paint_order(np.array([distance for _, _, distance, _ in found]))
    return [Face(found[i][0], str(np.ravel(hexes)[i]), found[i][3]) for i in order]
