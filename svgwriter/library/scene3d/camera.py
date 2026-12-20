"""
Cameras: where a :class:`~svgwriter.scene3d.View3D` looks from and how depth shrinks with distance.

A camera is a :class:`~svgwriter.scene3d.Node` that looks down its own -z axis with +y up the picture.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import numpy as np

from ..._internal._registry import chainable
from ...model.transform.matrix3d import Matrix3D
from ._constants import (
    DEFAULT_DISTANCE,
    DEFAULT_FAR,
    DEFAULT_FOV,
    DEFAULT_NEAR,
    DEFAULT_ORTHOGRAPHIC_HEIGHT,
    DEFAULT_UP,
    EPSILON,
)
from ._math import as_point_3d, frame_at
from .world import Node

if TYPE_CHECKING:
    from ...types import Point3DLike

__all__ = ["Camera", "OrthographicCamera", "PerspectiveCamera"]

_FRONT: tuple[float, float, float] = (0.0, 0.0, DEFAULT_DISTANCE)


class Camera(Node):
    """What the cameras share: a position, the point they look at, and near and far limits.

    Use :class:`PerspectiveCamera` or :class:`OrthographicCamera`.

    Parameters
    ----------
    position : (float, float, float), optional
        Where the camera stands. Defaults to ``(0, 0, 5)``, in front of the origin.
    target : (float, float, float), optional
        The point it looks at. Defaults to the origin.
    up : (float, float, float), optional
        The direction that shows as up in the picture. Defaults to y up.
    near, far : float, optional
        Nearest and farthest distance drawn. Default to 0.1 and 1000.
    name : str, optional
        A name to find the camera by. Defaults to None.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.PerspectiveCamera(position=(0, 3, 4)).target
    (0.0, 0.0, 0.0)
    """

    def __init__(self, *, position: Point3DLike = _FRONT, target: Point3DLike = (0.0, 0.0, 0.0),
                 up: Point3DLike = DEFAULT_UP, near: float = DEFAULT_NEAR, far: float = DEFAULT_FAR,
                 name: str | None = None) -> None:
        super().__init__(name=name)
        if not 0 < near < far:
            raise ValueError(f"a camera needs 0 < near < far, got near={near}, far={far}")
        self.near: float = float(near)
        self.far: float = float(far)
        self.up: tuple[float, ...] = tuple(float(v) for v in as_point_3d(up, "up direction"))
        self.translate(*(float(v) for v in as_point_3d(position, "position")))
        self.look_at(target, up=self.up)

    def __svgwriter__(self) -> Any:
        """A small sample scene seen through this camera (``doc.add(camera)``, notebook display)."""
        from .view import camera_preview

        return camera_preview(self)

    @property
    def target(self) -> tuple[float, float, float]:
        """The point the camera looks at, set by :meth:`look_at` and :meth:`orbit`.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.PerspectiveCamera().look_at((1, 0, 0)).target
        (1.0, 0.0, 0.0)
        """
        return self._target

    @chainable
    def look_at(self, target: Point3DLike, *, up: Point3DLike | None = None) -> None:
        """Aim the camera at *target* from where it stands and return ``self``.

        Parameters
        ----------
        target : (float, float, float)
            The point to look at.
        up : (float, float, float), optional
            The direction that shows as up. Defaults to None, which keeps :attr:`up`.

        Raises
        ------
        ValueError
            If *target* is where the camera stands.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.OrthographicCamera(position=(0, 5, 0), up=(0, 0, -1)).look_at((0, 0, 0)).position
        (0.0, 5.0, 0.0)
        """
        point = as_point_3d(target, "target")
        if up is not None:
            self.up = tuple(float(v) for v in as_point_3d(up, "up direction"))
        self.t = Matrix3D.from_array(frame_at(np.asarray(self.position), point, np.asarray(self.up)))
        self._target = (float(point[0]) + 0.0, float(point[1]) + 0.0, float(point[2]) + 0.0)

    @chainable
    def orbit(self, *, azimuth: float = 0.0, elevation: float = 0.0, distance: float | None = None,
              target: Point3DLike | None = None) -> None:
        """Stand on a sphere around the target and look at it; return ``self``.

        Parameters
        ----------
        azimuth : float, optional
            Degrees around the vertical axis: 0 looks from the front (+z), 90 from the right (+x).
            Defaults to 0.
        elevation : float, optional
            Degrees above the horizontal plane (negative looks from below). Defaults to 0.
        distance : float, optional
            Distance from the target. Defaults to None, which keeps the current distance.
        target : (float, float, float), optional
            The point to circle. Defaults to None, which keeps :attr:`target`.

        Raises
        ------
        ValueError
            If the distance is not positive.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.PerspectiveCamera().orbit(azimuth=90, distance=3).position
        (3.0, 0.0, 0.0)
        """
        center = as_point_3d(self.target if target is None else target, "target")
        radius = float(np.linalg.norm(np.asarray(self.position) - center)) if distance is None else float(distance)
        if not radius > EPSILON:
            raise ValueError(f"orbit needs a positive distance, got {radius}")
        turn, rise = math.radians(azimuth), math.radians(elevation)
        offset = radius * np.array([math.cos(rise) * math.sin(turn), math.sin(rise), math.cos(rise) * math.cos(turn)])
        eye = np.round(center + offset, 12) + 0.0
        self.t = Matrix3D.translate(*(float(v) for v in eye))
        self.look_at(center)

    def project(self, points: np.ndarray, aspect: float) -> np.ndarray:
        """Camera-space points ``(N, 3)`` to normalized view coordinates ``(N, 2)``, -1..1 across the view.

        Parameters
        ----------
        points : numpy.ndarray
            Points in the camera's own frame (it looks down -z).
        aspect : float
            View width over height.

        Returns
        -------
        numpy.ndarray
            ``x`` to the right and ``y`` up, 1 at the view's edges.

        Examples
        --------
        >>> import numpy as np
        >>> from svgwriter import scene3d
        >>> scene3d.OrthographicCamera(height=2).project(np.array([[1.0, 1.0, -3.0]]), 1.0).tolist()
        [[1.0, 1.0]]
        """
        raise NotImplementedError


class PerspectiveCamera(Camera):
    """A camera that sees like an eye: farther things look smaller.

    Parameters
    ----------
    fov : float, optional
        Vertical field of view in degrees. Defaults to 50.
    position : (float, float, float), optional
        Where the camera stands. Defaults to ``(0, 0, 5)``.
    target : (float, float, float), optional
        The point it looks at. Defaults to the origin.
    up : (float, float, float), optional
        The direction that shows as up. Defaults to y up.
    near, far : float, optional
        Nearest and farthest distance drawn. Default to 0.1 and 1000.
    name : str, optional
        A name to find the camera by. Defaults to None.

    Raises
    ------
    ValueError
        If *fov* is not between 0 and 180 degrees, or the limits are not ``0 < near < far``.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> camera = scene3d.PerspectiveCamera(fov=90)
    >>> camera.project(np.array([[1.0, 0.0, -1.0], [1.0, 0.0, -2.0]]), 1.0).round(6).tolist()
    [[1.0, 0.0], [0.5, 0.0]]
    """

    def __init__(self, *, fov: float = DEFAULT_FOV, position: Point3DLike = _FRONT,
                 target: Point3DLike = (0.0, 0.0, 0.0), up: Point3DLike = DEFAULT_UP, near: float = DEFAULT_NEAR,
                 far: float = DEFAULT_FAR, name: str | None = None) -> None:
        if not 0 < fov < 180:
            raise ValueError(f"fov is in degrees between 0 and 180, got {fov}")
        self.fov: float = float(fov)
        super().__init__(position=position, target=target, up=up, near=near, far=far, name=name)

    def project(self, points: np.ndarray, aspect: float) -> np.ndarray:
        focal = 1.0 / math.tan(math.radians(self.fov) / 2)
        depth = np.maximum(-points[:, 2], EPSILON)
        return np.stack([focal * points[:, 0] / depth / aspect, focal * points[:, 1] / depth], axis=-1)


class OrthographicCamera(Camera):
    """A camera without perspective: sizes do not change with distance, parallel lines stay parallel.

    The choice for technical drawings, isometric views and plots.

    Parameters
    ----------
    height : float, optional
        World units shown from the bottom to the top of the view. Defaults to 4.
    position : (float, float, float), optional
        Where the camera stands. Defaults to ``(0, 0, 5)``.
    target : (float, float, float), optional
        The point it looks at. Defaults to the origin.
    up : (float, float, float), optional
        The direction that shows as up. Defaults to y up.
    near, far : float, optional
        Nearest and farthest distance drawn. Default to 0.1 and 1000.
    name : str, optional
        A name to find the camera by. Defaults to None.

    Raises
    ------
    ValueError
        If *height* is not positive, or the limits are not ``0 < near < far``.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.OrthographicCamera(height=10).orbit(azimuth=45, elevation=35.264, distance=20).height
    10.0
    """

    def __init__(self, *, height: float = DEFAULT_ORTHOGRAPHIC_HEIGHT, position: Point3DLike = _FRONT,
                 target: Point3DLike = (0.0, 0.0, 0.0), up: Point3DLike = DEFAULT_UP, near: float = DEFAULT_NEAR,
                 far: float = DEFAULT_FAR, name: str | None = None) -> None:
        if not height > 0:
            raise ValueError(f"an orthographic camera needs a positive height, got {height}")
        self.height: float = float(height)
        super().__init__(position=position, target=target, up=up, near=near, far=far, name=name)

    def project(self, points: np.ndarray, aspect: float) -> np.ndarray:
        half = self.height / 2
        return np.stack([points[:, 0] / (half * aspect), points[:, 1] / half], axis=-1)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
