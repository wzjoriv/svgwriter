"""
From the world to the page: meshes to camera space, then through the camera's projection to the viewport.

The world is y up and the page y down; :func:`to_viewport` is the one place the axis flips.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

import numpy as np

from .._math import transform_points

if TYPE_CHECKING:
    from ..camera import Camera
    from ..mesh import Mesh
    from ..world import Node

__all__ = ["camera_space", "collect", "to_viewport"]


def collect(root: Node) -> Iterator[tuple[Mesh, np.ndarray]]:
    """Every visible mesh at or below *root* with its ``(4, 4)`` world matrix; hidden nodes hide their children.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.render.project import collect
    >>> world = scene3d.World()
    >>> lid = world.add(scene3d.box(name="lid"))
    >>> _ = world.add(scene3d.Group3D(visible=False)).add(scene3d.sphere())
    >>> [mesh.name for mesh, _ in collect(world)]
    ['lid']
    """
    from ..mesh import Mesh

    def walk(node: Node, matrix: np.ndarray) -> Iterator[tuple[Mesh, np.ndarray]]:
        if not node.visible:
            return
        matrix = matrix @ np.asarray(node.t)
        if isinstance(node, Mesh):
            yield node, matrix
        for child in node.children:
            yield from walk(child, matrix)

    parent = root.parent.world_matrix if root.parent is not None else None
    yield from walk(root, np.eye(4) if parent is None else np.asarray(parent))


def camera_space(matrix: np.ndarray, vertices: np.ndarray, faces: np.ndarray, *, mirrored: bool = False) -> np.ndarray:
    """The faces as polygons ``(M, K, 3)`` in camera space, wound so fronts stay counter-clockwise.

    Parameters
    ----------
    matrix : numpy.ndarray
        The ``(4, 4)`` map from the mesh's coordinates to the camera's.
    vertices, faces : numpy.ndarray
        The mesh's arrays.
    mirrored : bool, optional
        Whether the map mirrors (negative determinant), which reverses the winding. Defaults to False.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.render.project import camera_space
    >>> camera_space(np.eye(4), np.eye(3), np.array([[0, 1, 2]])).shape
    (1, 3, 3)
    """
    polygons = transform_points(matrix, vertices)[faces]
    return polygons[:, ::-1] if mirrored else polygons


def to_viewport(polygons: np.ndarray, camera: Camera, aspect: float, width: float, height: float) -> np.ndarray:
    """Camera-space polygons ``(M, K, 3)`` as viewport points ``(M, K, 2)``, y down.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.render.project import to_viewport
    >>> camera = scene3d.OrthographicCamera(height=2)
    >>> to_viewport(np.array([[[0.0, 1.0, -1.0], [1.0, -1.0, -1.0], [0.0, 0.0, -1.0]]]), camera, 1.0, 100, 100).tolist()
    [[[50.0, 0.0], [100.0, 100.0], [50.0, 50.0]]]
    """
    count, corners = polygons.shape[:2]
    flat = camera.project(polygons.reshape(-1, 3), aspect)
    x = (flat[:, 0] + 1.0) / 2.0 * width
    y = (1.0 - flat[:, 1]) / 2.0 * height
    return np.stack([x, y], axis=-1).reshape(count, corners, 2)
