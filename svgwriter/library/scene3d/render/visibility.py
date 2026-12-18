"""
Which faces show and in what order: near and far limits, back-face culling, and the painter's sort.

The sort paints by the distance of each face's farthest corner, farthest first (then by its centre), so
large floors and walls go down before what stands on them. It is right for separate convex objects on a
ground and can be wrong for long faces that interleave; exact ordering by plane splitting comes later.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from .._math import face_normals, unit

if TYPE_CHECKING:
    from ..camera import Camera

__all__ = ["facing", "paint_order"]


def facing(polygons: np.ndarray, camera: Camera, *, double_sided: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Which camera-space polygons ``(M, K, 3)`` to draw, and their unit normals turned towards the camera.

    A face is dropped when a corner is nearer than the camera's near limit, when its centre is beyond
    the far limit, or when its back is towards the camera (unless *double_sided*).

    Returns
    -------
    tuple of numpy.ndarray
        A boolean mask ``(M,)`` and normals ``(M, 3)``.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.render.visibility import facing
    >>> square = np.array([[0, 0, -3], [1, 0, -3], [1, 1, -3], [0, 1, -3]], dtype=float)
    >>> camera = scene3d.PerspectiveCamera()
    >>> facing(np.stack([square, square[::-1]]), camera)[0].tolist()
    [True, False]
    >>> facing(np.stack([square, square[::-1]]), camera, double_sided=True)[1][:, 2].tolist()
    [1.0, 1.0]
    """
    from ..camera import PerspectiveCamera

    normals = unit(face_normals(polygons))
    centres = polygons.mean(axis=1)
    toward = -centres if isinstance(camera, PerspectiveCamera) else np.array([0.0, 0.0, 1.0])
    front = (normals * toward).sum(axis=-1) > 0
    inside = (polygons[..., 2] <= -camera.near).all(axis=1) & (centres[:, 2] >= -camera.far)
    keep = inside if double_sided else inside & front
    return keep, np.where(front[:, None], normals, -normals)


def paint_order(distances: np.ndarray) -> np.ndarray:
    """Indices that paint faces farthest first, from rows of ``(farthest corner, centre)`` distances.

    Ties on the farthest corner go to the farther centre; full ties keep their order.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.render.visibility import paint_order
    >>> paint_order(np.array([[1.0, 1.0], [3.0, 2.0], [3.0, 2.5]])).tolist()
    [2, 1, 0]
    """
    return np.lexsort((-distances[:, 1], -distances[:, 0]))
