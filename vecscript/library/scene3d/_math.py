"""
Vector helpers for the 3D world (y up, right-handed), on top of the shared :class:`~vecscript.Matrix3D`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ...model.transform.matrix3d import Matrix3D
from ._constants import DEFAULT_UP, EPSILON, VIEW_DIRECTIONS
from ._units import world_length

if TYPE_CHECKING:
    from ...types import AngleLike, ArrayLike, Point3DLike, Points3DLike

__all__ = ["as_degrees", "as_matrix_3d", "as_point_3d", "as_points_3d", "columns", "face_normals", "frame_at",
           "plain_number", "transform_normals", "transform_points", "unit", "view_frame"]


def as_degrees(value: AngleLike, what: str = "angle") -> float:
    """*value* in degrees: a number as is, an :class:`~vecscript.Angle` or an angle string (``"0.25turn"``) converted.

    Raises
    ------
    TypeError
        If *value* is neither a number nor an angle.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.library.scene3d._math import as_degrees
    >>> as_degrees(30), as_degrees("0.25turn"), as_degrees(vs.Angle(1, "rad")) == 180 / 3.141592653589793
    (30.0, 90.0, True)
    """
    from numbers import Real

    from ...model.units import Angle

    if isinstance(value, Real) and not isinstance(value, bool):
        return float(value)
    try:
        return float(Angle.from_string(value).degrees)
    except (TypeError, ValueError):
        raise TypeError(f"{what} is a number of degrees or an angle such as '45deg', got {value!r}") from None


def plain_number(value: object, what: str, hint: str) -> float:
    """*value*, a plain number with no unit (a factor or a count), as a float.

    Raises
    ------
    TypeError
        If *value* is a length or anything else that is not a real number; *hint* says what to use instead.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.library.scene3d._math import plain_number
    >>> plain_number(2, "a scale factor", "")
    2.0
    >>> plain_number(vs.mm(2), "a scale factor", "move by lengths with translate()")
    Traceback (most recent call last):
    ...
    TypeError: a scale factor is a plain number, got Length(value=2.0, unit=<Unit.MM: 'mm'>); move by lengths with translate()
    """
    from numbers import Real

    if isinstance(value, Real) and not isinstance(value, bool):
        return float(value)
    raise TypeError(f"{what} is a plain number, got {value!r}" + (f"; {hint}" if hint else ""))


def as_point_3d(value: Point3DLike, what: str = "point") -> np.ndarray:
    """*value* as a float array ``(3,)``; coordinates may be lengths with units (see
    :func:`~vecscript.library.scene3d._units.world_length`).

    Examples
    --------
    >>> from vecscript.library.scene3d._math import as_point_3d
    >>> as_point_3d((1, 2, 3)).tolist(), as_point_3d(("1in", 0, 0)).tolist()
    ([1.0, 2.0, 3.0], [96.0, 0.0, 0.0])
    """
    try:
        array = np.asarray(value, dtype=float).reshape(-1)
    except (TypeError, ValueError):
        if isinstance(value, str) or not hasattr(value, "__len__") or len(value) != 3:  # type: ignore[arg-type]
            raise ValueError(f"a 3D {what} has three numbers (x, y, z), got {value!r}") from None
        array = np.array([world_length(item, what) for item in value])  # type: ignore[union-attr]
    if array.shape != (3,):
        raise ValueError(f"a 3D {what} has three numbers (x, y, z), got {value!r}")
    return array


def as_points_3d(values: Points3DLike, what: str = "point") -> np.ndarray:
    """*values* as a float array ``(N, 3)``, each row read as :func:`as_point_3d` reads one point.

    Raises
    ------
    ValueError
        If *values* is not a sequence of points with three numbers each.

    Examples
    --------
    >>> from vecscript.library.scene3d._math import as_points_3d
    >>> as_points_3d([(1, 2, 3), ("1in", 0, 0)]).tolist()
    [[1.0, 2.0, 3.0], [96.0, 0.0, 0.0]]
    >>> as_points_3d([]).shape
    (0, 3)
    """
    try:
        array = np.asarray(values, dtype=float)
    except (TypeError, ValueError):
        pass
    else:
        if array.ndim == 2 and array.shape[1] == 3:
            return array
    if isinstance(values, str) or not hasattr(values, "__iter__"):
        raise ValueError(f"3D {what}s are a sequence of (x, y, z) triples, got {values!r}")
    return np.array([as_point_3d(value, what) for value in values]).reshape(-1, 3)


def as_matrix_3d(value: Matrix3D | ArrayLike) -> Matrix3D:
    """*value* as a :class:`Matrix3D`; a ``(4, 4)`` array is read row by row.

    Examples
    --------
    >>> from vecscript.library.scene3d._math import as_matrix_3d
    >>> as_matrix_3d([[1, 0, 0, 2], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]).values[3]
    2.0
    """
    return value if isinstance(value, Matrix3D) else Matrix3D.from_array(np.asarray(value, dtype=float))


def unit(vector: np.ndarray) -> np.ndarray:
    """*vector* (or each row of it) scaled to length 1; zero vectors stay zero.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d._math import unit
    >>> unit(np.array([3.0, 0.0, 4.0])).tolist()
    [0.6, 0.0, 0.8]
    """
    length = np.linalg.norm(vector, axis=-1, keepdims=True)
    return np.divide(vector, length, out=np.zeros_like(vector), where=length > EPSILON)


def columns(*values: np.ndarray) -> np.ndarray:
    """Float arrays ``(N,)`` side by side as the columns of one ``(N, K)`` array, as ``np.stack(values, axis=-1)``
    makes them, without its overhead on the one-point arrays a projected point is.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d._math import columns
    >>> columns(np.array([1.0, 2.0]), np.array([3.0, 4.0])).tolist()
    [[1.0, 3.0], [2.0, 4.0]]
    """
    joined = np.empty((len(values[0]), len(values)))
    for index, value in enumerate(values):
        joined[:, index] = value
    return joined


def transform_points(matrix: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Points ``(N, 3)`` through the affine part of a ``(4, 4)`` matrix.

    Examples
    --------
    >>> import numpy as np
    >>> import vecscript as vs
    >>> from vecscript.library.scene3d._math import transform_points
    >>> transform_points(np.asarray(vs.Matrix3D.translate(1, 2, 3)), np.zeros((1, 3))).tolist()
    [[1.0, 2.0, 3.0]]
    """
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def transform_normals(matrix: np.ndarray, normals: np.ndarray) -> np.ndarray:
    """Unit normals ``(N, 3)`` through a ``(4, 4)`` matrix: by the inverse transpose of its linear part, so they
    stay at right angles to their surfaces under uneven scales, then scaled back to length 1.

    Examples
    --------
    >>> import numpy as np
    >>> import vecscript as vs
    >>> from vecscript.library.scene3d._math import transform_normals
    >>> slope = np.array([[1.0, 1.0, 0.0]]) / np.sqrt(2)
    >>> transform_normals(np.asarray(vs.Matrix3D.scale(2, 1, 1)), slope).round(6).tolist()
    [[0.447214, 0.894427, 0.0]]
    """
    return unit(normals @ np.linalg.inv(matrix[:3, :3]))


def face_normals(polygons: np.ndarray) -> np.ndarray:
    """Unnormalized normals of polygons ``(M, K, 3)`` by Newell's method (counter-clockwise faces point at you).

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d._math import face_normals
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
    >>> from vecscript.library.scene3d._math import frame_at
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


def view_frame(direction: str | Point3DLike) -> tuple[np.ndarray, np.ndarray]:
    """The world directions of a flat drawing's right and up, looking from *direction* towards the origin.

    *direction* is a side (``"front"``, ``"top"``, ``"right"``...), an axis name (``"x"`` is the right side,
    ``"y"`` the top, ``"z"`` the front) or a vector pointing from the scene towards the eye.

    Raises
    ------
    ValueError
        If the name is unknown or the vector is zero.

    Examples
    --------
    >>> from vecscript.library.scene3d._math import view_frame
    >>> [axis.tolist() for axis in view_frame("top")]
    [[1.0, 0.0, 0.0], [0.0, 0.0, -1.0]]
    >>> [axis.round(6).tolist() for axis in view_frame((0, 0, 2))]
    [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
    """
    if isinstance(direction, str):
        side = {"x": "right", "y": "top", "z": "front"}.get(direction, direction)
        if side not in VIEW_DIRECTIONS:
            raise ValueError(f"direction is one of {', '.join(map(repr, [*VIEW_DIRECTIONS, 'x', 'y', 'z']))} "
                             f"or three numbers, got {direction!r}")
        right, up = VIEW_DIRECTIONS[side]
        return np.array(right), np.array(up)
    toward = as_point_3d(direction, "direction")
    if np.linalg.norm(toward) < EPSILON:
        raise ValueError("a view direction cannot be (0, 0, 0)")
    frame = frame_at(toward, np.zeros(3), np.asarray(DEFAULT_UP))
    return frame[:3, 0] + 0.0, frame[:3, 1] + 0.0
