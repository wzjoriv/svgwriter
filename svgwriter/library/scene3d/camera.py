"""
Cameras: where a :class:`~svgwriter.scene3d.View3D` looks from and how depth shrinks with distance.

A camera is a :class:`~svgwriter.scene3d.Node` that looks down its own -z axis with +y up the picture.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

import numpy as np

from ...model.transform.matrix3d import Matrix3D
from ._constants import (
    DEFAULT_DISTANCE,
    DEFAULT_FAR,
    DEFAULT_FOV,
    DEFAULT_NEAR,
    DEFAULT_ORTHOGRAPHIC_HEIGHT,
    DEFAULT_UP,
    EPSILON,
    FIT_CENTERED,
    FIT_MARGIN,
    FIT_STEPS,
)
from ._kept import LengthField, moves
from ._math import as_degrees, as_point_3d, frame_at
from ._units import kept, world_length
from .world import Node, mesh_points

if TYPE_CHECKING:
    from ...types import AngleLike, LengthLike, Point3DLike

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
    near, far : float or length, optional
        Nearest and farthest distance drawn. Default to 0.1 and 1000.
    name : str, optional
        A name to find the camera by. Defaults to None.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.PerspectiveCamera(position=(0, 3, 4)).target
    (0.0, 0.0, 0.0)
    """

    near: LengthField[float, LengthLike] = LengthField("near distance")
    """The nearest distance drawn, in the camera's unit (faces nearer are cut off); set a number or a length."""
    far: LengthField[float, LengthLike] = LengthField("far distance")
    """The farthest distance drawn, in the camera's unit; set a number or a length."""
    _KEPT = (("_t", "_t_split"), ("_target", "_target_split"))
    _MOVED = ("up", "_height")

    def __init__(self, *, position: Point3DLike = _FRONT, target: Point3DLike = (0.0, 0.0, 0.0),
                 up: Point3DLike = DEFAULT_UP, near: LengthLike = DEFAULT_NEAR, far: LengthLike = DEFAULT_FAR,
                 name: str | None = None) -> None:
        super().__init__(name=name)
        self.near = near
        self.far = far
        if not 0 < self.near < self.far:
            raise ValueError(f"a camera needs 0 < near < far, got near={near}, far={far}")
        self.up: tuple[float, ...] = tuple(float(v) for v in as_point_3d(up, "up direction"))
        self.translate(*(float(v) for v in as_point_3d(position, "position")))
        self.look_at(target, up=self.up)

    def __svgwriter__(self) -> Any:
        """A small sample scene seen through this camera (``doc.add(camera)``, notebook display)."""
        from ._previews import camera_preview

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
        split = vars(self).get("_target_split")
        if split is None:
            return self._target
        return kept(self._target, split)

    @moves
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
        Point3D(x=0.0, y=5.0, z=0.0)
        """
        point = as_point_3d(target, "target")
        if up is not None:
            self.up = tuple(float(v) for v in as_point_3d(up, "up direction"))
        self.t = Matrix3D.from_array(frame_at(np.asarray(self.position), point, np.asarray(self.up)))
        self._target = (float(point[0]) + 0.0, float(point[1]) + 0.0, float(point[2]) + 0.0)
        vars(self).pop("_target_split", None)

    @moves
    def orbit(self, *, azimuth: AngleLike = 0.0, elevation: AngleLike = 0.0, distance: LengthLike | None = None,
              target: Point3DLike | None = None) -> None:
        """Stand on a sphere around the target and look at it; return ``self``.

        Parameters
        ----------
        azimuth : float or angle, optional
            Degrees around the vertical axis: 0 looks from the front (+z), 90 from the right (+x).
            Defaults to 0.
        elevation : float or angle, optional
            Degrees above the horizontal plane (negative looks from below). Defaults to 0.
        distance : float or length, optional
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
        Point3D(x=3.0, y=0.0, z=0.0)
        """
        center = as_point_3d(self.target if target is None else target, "target")
        radius = float(np.linalg.norm(np.asarray(self.position) - center)) if distance is None else world_length(distance, "distance")
        if not radius > EPSILON:
            raise ValueError(f"orbit needs a positive distance, got {radius}")
        turn, rise = math.radians(as_degrees(azimuth, "azimuth")), math.radians(as_degrees(elevation, "elevation"))
        offset = radius * np.array([math.cos(rise) * math.sin(turn), math.sin(rise), math.cos(rise) * math.cos(turn)])
        eye = np.round(center + offset, 12) + 0.0
        self.t = Matrix3D.translate(*(float(v) for v in eye))
        self.look_at(center)

    @moves
    def fit_to(self, nodes: Node | Iterable[Node], *, aspect: float = 1.0, margin: float = FIT_MARGIN) -> None:
        """Frame *nodes*: keep the direction the camera looks and move it so they fill the view; return ``self``.

        Looking the same way as before, the camera centers the nodes in the view: a perspective camera moves
        as close as it can and an orthographic one takes the smallest :attr:`height` that shows every visible
        mesh. :class:`~svgwriter.scene3d.View3D` does this before drawing with ``fit=True``.

        Parameters
        ----------
        nodes : Node or iterable of Node
            What to frame: a world, a group or several nodes.
        aspect : float, optional
            Width over height of the view the camera draws. Defaults to 1.
        margin : float, optional
            Share of the view's width and height left empty on each side, from 0 up to (not including) 0.5.
            Defaults to 0.05.

        Raises
        ------
        ValueError
            If no node has a visible mesh, or *aspect* or *margin* is out of range.

        See Also
        --------
        orbit : Pick the direction first.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> camera = scene3d.PerspectiveCamera(fov=90).fit_to(scene3d.box(2, 2, 2), margin=0)
        >>> tuple(round(value, 6) for value in camera.position)   # the front face fills the view
        (0.0, 0.0, 2.0)
        >>> scene3d.OrthographicCamera().fit_to(scene3d.box(2, 2, 2), margin=0).height
        2.0
        """
        if not aspect > 0:
            raise ValueError(f"fit_to needs a positive aspect, got {aspect}")
        if not 0 <= margin < 0.5:
            raise ValueError(f"margin is a share of the view from 0 up to 0.5, got {margin}")
        listed = [nodes] if isinstance(nodes, Node) else list(nodes)
        into = np.eye(4) if self.parent is None else np.linalg.inv(np.asarray(self.parent.world_matrix))
        clouds = []
        for node in listed:
            above = into @ np.asarray(node.world_matrix) @ np.linalg.inv(node._to_parent())
            cloud = mesh_points(node, above)
            if cloud is not None:
                clouds.append(cloud)
        if not clouds:
            raise ValueError("fit_to found no visible mesh to frame")
        points = np.concatenate(clouds)
        center = (points.min(axis=0) + points.max(axis=0)) / 2
        turn = np.asarray(self.t)[:3, :3]
        right, up, forward = turn[:, 0], turn[:, 1], -turn[:, 2]
        room = 1.0 - 2.0 * margin
        for _ in range(FIT_STEPS):
            offsets = points - center
            sideways, upward, ahead = offsets @ right, offsets @ up, offsets @ forward
            distance = self._fit_distance(np.abs(sideways), np.abs(upward), ahead, aspect, room)
            seen = self.project(np.stack([sideways, upward, -(distance + ahead)], axis=-1), aspect)
            middle = (seen.min(axis=0) + seen.max(axis=0)) / 2
            if float(np.abs(middle).max()) < FIT_CENTERED:
                break
            unit = self._view_unit(distance)
            center = center + right * float(middle[0]) * unit * aspect + up * float(middle[1]) * unit
        eye = center - forward * distance
        self.t = Matrix3D.translate(*(float(v) for v in eye))
        self.look_at(center)

    def _fit_distance(self, across: np.ndarray, rise: np.ndarray, ahead: np.ndarray, aspect: float,
                      room: float) -> float:
        """How far back from the middle the camera stands to show the points (subclasses set their size too)."""
        raise NotImplementedError

    def _view_unit(self, distance: float) -> float:
        """World units from the middle to the top of the view at *distance* in front of the camera."""
        raise NotImplementedError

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
    fov : float or angle, optional
        Vertical field of view in degrees, or an angle (``svg.Angle(0.15, "turn")``). Defaults to 50.
    position : (float, float, float), optional
        Where the camera stands. Defaults to ``(0, 0, 5)``.
    target : (float, float, float), optional
        The point it looks at. Defaults to the origin.
    up : (float, float, float), optional
        The direction that shows as up. Defaults to y up.
    near, far : float or length, optional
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

    def __init__(self, *, fov: AngleLike = DEFAULT_FOV, position: Point3DLike = _FRONT,
                 target: Point3DLike = (0.0, 0.0, 0.0), up: Point3DLike = DEFAULT_UP, near: LengthLike = DEFAULT_NEAR,
                 far: LengthLike = DEFAULT_FAR, name: str | None = None) -> None:
        degrees = as_degrees(fov, "fov")
        if not 0 < degrees < 180:
            raise ValueError(f"fov is in degrees between 0 and 180, got {fov}")
        self.fov: float = degrees
        super().__init__(position=position, target=target, up=up, near=near, far=far, name=name)

    def _fit_distance(self, across: np.ndarray, rise: np.ndarray, ahead: np.ndarray, aspect: float,
                      room: float) -> float:
        focal = 1.0 / math.tan(math.radians(self.fov) / 2)
        needed = np.maximum(focal * across / (aspect * room), focal * rise / room) - ahead
        nearest = float((self.near - ahead).max()) + EPSILON
        return max(float(needed.max()), nearest, EPSILON)

    def _view_unit(self, distance: float) -> float:
        return distance * math.tan(math.radians(self.fov) / 2)

    def project(self, points: np.ndarray, aspect: float) -> np.ndarray:
        focal = 1.0 / math.tan(math.radians(self.fov) / 2)
        depth = np.maximum(-points[:, 2], EPSILON)
        return np.stack([focal * points[:, 0] / depth / aspect, focal * points[:, 1] / depth], axis=-1)


class OrthographicCamera(Camera):
    """A camera without perspective: sizes do not change with distance, parallel lines stay parallel.

    The choice for technical drawings, isometric views and plots.

    Parameters
    ----------
    height : float or length, optional
        World units shown from the bottom to the top of the view. Defaults to 4.
    position : (float, float, float), optional
        Where the camera stands. Defaults to ``(0, 0, 5)``.
    target : (float, float, float), optional
        The point it looks at. Defaults to the origin.
    up : (float, float, float), optional
        The direction that shows as up. Defaults to y up.
    near, far : float or length, optional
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

    height: LengthField[float, LengthLike] = LengthField("camera height")
    """The world units shown from the bottom to the top of the view; set a number or a length."""

    def __init__(self, *, height: LengthLike = DEFAULT_ORTHOGRAPHIC_HEIGHT, position: Point3DLike = _FRONT,
                 target: Point3DLike = (0.0, 0.0, 0.0), up: Point3DLike = DEFAULT_UP, near: LengthLike = DEFAULT_NEAR,
                 far: LengthLike = DEFAULT_FAR, name: str | None = None) -> None:
        self.height = height
        if not self.height > 0:
            raise ValueError(f"an orthographic camera needs a positive height, got {height}")
        super().__init__(position=position, target=target, up=up, near=near, far=far, name=name)

    def _fit_distance(self, across: np.ndarray, rise: np.ndarray, ahead: np.ndarray, aspect: float,
                      room: float) -> float:
        self.height = max(2.0 * float(across.max()) / aspect, 2.0 * float(rise.max())) / room or self.height
        current = float(np.linalg.norm(np.asarray(self.position) - np.asarray(self.target)))
        return max(current, float((self.near - ahead).max()) + EPSILON)

    def _view_unit(self, distance: float) -> float:
        return self.height / 2

    def project(self, points: np.ndarray, aspect: float) -> np.ndarray:
        half = self.height / 2
        return np.stack([points[:, 0] / (half * aspect), points[:, 1] / half], axis=-1)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
