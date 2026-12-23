"""
Vector helpers for the 3D world (y up, right-handed), on top of the shared :class:`~svgwriter.Matrix3D`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ...model.transform.matrix3d import Matrix3D
from ._constants import EPSILON

if TYPE_CHECKING:
    from ...types import ArrayLike, Point3DLike

__all__ = ["as_matrix_3d", "as_point_3d", "face_normals", "frame_at", "transform_normals", "transform_points", "unit"]


def as_point_3d(value: Point3DLike, what: str = "point") -> np.ndarray:
    """*value* as a float array ``(3,)``.

    Examples
    --------
    >>> from svgwriter.library.scene3d._math import as_point_3d
    >>> as_point_3d((1, 2, 3)).tolist()
    [1.0, 2.0, 3.0]
    """
    array = np.asarray(value, dtype=float).reshape(-1)
    if array.shape != (3,):
        raise ValueError(f"a 3D {what} has three numbers (x, y, z), got {value!r}")
    return array


def as_matrix_3d(value: Matrix3D | ArrayLike) -> Matrix3D:
    """*value* as a :class:`Matrix3D`; a ``(4, 4)`` array is read row by row.

    Examples
    --------
    >>> from svgwriter.library.scene3d._math import as_matrix_3d
    >>> as_matrix_3d([[1, 0, 0, 2], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]).values[3]
    2.0
    """
    return value if isinstance(value, Matrix3D) else Matrix3D.from_array(np.asarray(value, dtype=float))


def unit(vector: np.ndarray) -> np.ndarray:
    """*vector* (or each row of it) scaled to length 1; zero vectors stay zero.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d._math import unit
    >>> unit(np.array([3.0, 0.0, 4.0])).tolist()
    [0.6, 0.0, 0.8]
    """
    length = np.linalg.norm(vector, axis=-1, keepdims=True)
    return np.divide(vector, length, out=np.zeros_like(vector), where=length > EPSILON)


def transform_points(matrix: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Points ``(N, 3)`` through the affine part of a ``(4, 4)`` matrix.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter.library.scene3d._math import transform_points
    >>> transform_points(np.asarray(svg.Matrix3D.translate(1, 2, 3)), np.zeros((1, 3))).tolist()
    [[1.0, 2.0, 3.0]]
    """
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def transform_normals(matrix: np.ndarray, normals: np.ndarray) -> np.ndarray:
    """Unit normals ``(N, 3)`` through a ``(4, 4)`` matrix: by the inverse transpose of its linear part, so they
    stay at right angles to their surfaces under uneven scales, then scaled back to length 1.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> from svgwriter.library.scene3d._math import transform_normals
    >>> slope = np.array([[1.0, 1.0, 0.0]]) / np.sqrt(2)
    >>> transform_normals(np.asarray(svg.Matrix3D.scale(2, 1, 1)), slope).round(6).tolist()
    [[0.447214, 0.894427, 0.0]]
    """
    return unit(normals @ np.linalg.inv(matrix[:3, :3]))


def face_normals(polygons: np.ndarray) -> np.ndarray:
    """Unnormalized normals of polygons ``(M, K, 3)`` by Newell's method (counter-clockwise faces point at you).

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d._math import face_normals
    >>> face_normals(np.array([[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]]], dtype=float)).tolist()
    [[0.0, 0.0, 2.0]]
    """
    following = np.roll(polygons, -1, axis=1)
    x, y, z = polygons[..., 0], polygons[..., 1], polygons[..., 2]
    nx_, ny_, nz_ = following[..., 0], following[..., 1], following[..., 2]
    return np.stack([((y - ny_) * (z + nz_)).sum(axis=1),
                     ((z - nz_) * (x + nx_)).sum(axis=1),
                     ((x - nx_) * (y + ny_)).sum(axis=1)], axis=-1)


def frame_at(eye: np.ndarray, target: np.ndarray, up: np.ndarray) -> np.ndarray:
    """The ``(4, 4)`` frame at *eye* whose -z axis looks at *target* with +y towards *up*.

    Raises
    ------
    ValueError
        If *eye* and *target* are the same point.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d._math import frame_at
    >>> frame_at(np.array([0.0, 0, 5]), np.zeros(3), np.array([0.0, 1, 0]))[:3, 3].tolist()
    [0.0, 0.0, 5.0]
    """
    back = eye - target
    if np.linalg.norm(back) < EPSILON:
        raise ValueError("look_at needs a target away from the node's own position")
    back = unit(back)
    side = np.cross(up, back)
    if np.linalg.norm(side) < EPSILON:
        side = np.cross((0.0, 0.0, 1.0) if abs(back[1]) > abs(back[2]) else (0.0, 1.0, 0.0), back)
    side = unit(side)
    frame = np.eye(4)
    frame[:3, 0], frame[:3, 1], frame[:3, 2], frame[:3, 3] = side, np.cross(back, side), back, eye
    return frame
