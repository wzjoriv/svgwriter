"""
Near, far and side clipping: polygons in camera space cut to what the camera sees.

The planes bound the camera's view volume (for a perspective camera, the frustum through its eye), so
cutting by them in camera space keeps exactly the parts that project into the view, and nothing at or
behind the eye ever reaches the projection.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from .polygons import Polygons, split

if TYPE_CHECKING:
    from ..camera import Camera

__all__ = ["clip", "view_planes"]


def view_planes(camera: Camera, aspect: float) -> np.ndarray:
    """The ``(6, 4)`` planes ``(a, b, c, d)`` bounding what *camera* sees; inside is ``a x + b y + c z + d >= 0``.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.render.clip import view_planes
    >>> view_planes(scene3d.PerspectiveCamera(near=0.5), 1.0)[0].tolist()
    [0.0, 0.0, -1.0, -0.5]
    """
    from ..camera import PerspectiveCamera

    near = [0.0, 0.0, -1.0, -camera.near]
    far = [0.0, 0.0, 1.0, camera.far]
    if isinstance(camera, PerspectiveCamera):
        focal = 1.0 / math.tan(math.radians(camera.fov) / 2)
        sides = [[focal, 0.0, -aspect, 0.0], [-focal, 0.0, -aspect, 0.0],
                 [0.0, focal, -1.0, 0.0], [0.0, -focal, -1.0, 0.0]]
    else:
        half_y = camera.height / 2  # type: ignore[attr-defined]
        half_x = half_y * aspect
        sides = [[1.0, 0.0, 0.0, half_x], [-1.0, 0.0, 0.0, half_x], [0.0, 1.0, 0.0, half_y], [0.0, -1.0, 0.0, half_y]]
    planes = np.array([near, far, *sides])
    return planes / np.linalg.norm(planes[:, :3], axis=1, keepdims=True)


def clip(polygons: Polygons, planes: np.ndarray, epsilon: float) -> Polygons:
    """The parts of *polygons* inside every plane, in the same order; polygons wholly outside are dropped.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.clip import clip
    >>> from vecscript.library.scene3d.render.polygons import Polygons
    >>> square = Polygons.from_faces(np.array([[[-1.0, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1]]]))
    >>> clip(square, np.array([[1.0, 0, 0, 0]]), 1e-9).points[:, 0].tolist()
    [0.0, 1.0, 1.0, 0.0]
    """
    if not len(polygons):
        return polygons
    distances = polygons.points @ planes[:, :3].T + planes[:, 3]
    low, high = polygons.extent(distances)
    inside = (low >= -epsilon).all(axis=1)
    cut = np.flatnonzero(~inside & ~(high < -epsilon).any(axis=1))
    if not len(cut):
        return polygons.take(inside)
    pieces: list[np.ndarray] = []
    kept: list[int] = []
    for index, piece in zip(cut.tolist(), polygons.polygons(cut), strict=True):
        for plane in planes[low[index] < -epsilon]:
            piece = split(piece, piece @ plane[:3] + plane[3], epsilon)[0]
            if not len(piece):
                break
        if len(piece):
            pieces.append(piece)
            kept.append(index)
    whole = np.flatnonzero(inside)
    joined = Polygons.join([polygons.take(whole),
                            Polygons.from_list(pieces, polygons.source[kept], polygons.points.shape[1])])
    return joined.take(np.argsort(np.concatenate([whole, kept]), kind="stable"))
