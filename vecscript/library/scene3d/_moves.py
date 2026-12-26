"""
The transform methods of 3D nodes: moves, turns, scales and mirrors about a pivot, chained like 2D elements.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ...model.transform.matrix3d import Matrix3D
from ._constants import DEFAULT_UP
from ._kept import moves
from ._math import as_degrees, as_matrix_3d, as_point_3d, frame_at, plain_number
from ._units import world_length

if TYPE_CHECKING:
    from ...model.transform.matrix3d import Matrix3D as _Matrix3D
    from ...types import AngleLike, ArrayLike, LengthLike, Pivot3D, Point3DLike
    from .bbox import BBox3D, Point3D

__all__ = ["NodeMoves"]


class NodeMoves:
    """Transforms of a 3D node: each changes :attr:`t` in place and returns the node, as on 2D elements.

    Turns, scales and mirrors pivot on the node's :attr:`anchor` (its origin unless set) unless ``about=`` names
    a point of the node's box (``"bottom_center"``) or gives a point in the parent's coordinates (the node's
    own with ``local=True``).
    """

    t: _Matrix3D
    _anchor: str | tuple[float, float, float] | None

    if TYPE_CHECKING:
        @property
        def position(self) -> Point3D: ...

        @property
        def anchor(self) -> Point3D: ...

        def _origin(self) -> np.ndarray: ...

        @property
        def bbox(self) -> BBox3D: ...

        def _local_bbox(self) -> BBox3D: ...

    @moves
    def translate(self, dx: LengthLike, dy: LengthLike = 0.0, dz: LengthLike = 0.0, *, local: bool = False) -> None:
        """Move by ``(dx, dy, dz)`` and return ``self``.

        Parameters
        ----------
        dx, dy, dz : float or length
            Offset in world units, or lengths with a unit (``"2cm"``); *dy* and *dz* default to 0.
        local : bool, optional
            Measure along the node's own (turned, scaled) axes instead of its parent's. Defaults to False.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Node().rotate_y(90).translate(1, 0, 0, local=True).position
        Point3D(x=0.0, y=0.0, z=-1.0)
        """
        op = Matrix3D.translate(world_length(dx, "offset"), world_length(dy, "offset"), world_length(dz, "offset"))
        self.t = self.t @ op if local else op @ self.t

    @moves
    def rotate_x(self, degrees: AngleLike, *, about: Pivot3D | None = None, local: bool = False) -> None:
        """Turn about the x axis through the pivot and return ``self``.

        Positive angles turn y towards z (counter-clockwise looking from +x towards the origin).

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        about : str or (float, float, float), optional
            Pivot: a point name of the node's box (see :meth:`BBox3D.point <vecscript.scene3d.BBox3D.point>`)
            or a point in the parent's coordinates (the node's own with *local*). Defaults to the node's :attr:`anchor`.
        local : bool, optional
            Turn about the node's own x axis. Defaults to False.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> node = scene3d.Node().rotate_x(90)
        >>> [round(v) for v in node.t.values[:3]], [round(v) for v in node.t.values[8:11]]
        ([1, 0, 0], [0, 1, 0])
        """
        self._compose(Matrix3D.rotate_x(_degrees(degrees)), local, about)

    @moves
    def rotate_y(self, degrees: AngleLike, *, about: Pivot3D | None = None, local: bool = False) -> None:
        """Turn about the vertical (y) axis through the pivot and return ``self``.

        Positive angles turn z towards x (counter-clockwise seen from above).

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        about : str or (float, float, float), optional
            Pivot, as for :meth:`rotate_x`. Defaults to the node's :attr:`anchor`.
        local : bool, optional
            Turn about the node's own y axis. Defaults to False.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Node().translate(1, 0, 0).rotate_y(90).position
        Point3D(x=1.0, y=0.0, z=0.0)

        A door hinged on its left edge:

        >>> door = scene3d.box(1, 2, 0.1).rotate_y(-90, about="left")
        >>> [round(v, 6) for v in door.bbox.center]
        [-0.5, 0.0, 0.5]
        """
        self._compose(Matrix3D.rotate_y(_degrees(degrees)), local, about)

    @moves
    def rotate_z(self, degrees: AngleLike, *, about: Pivot3D | None = None, local: bool = False) -> None:
        """Turn about the z axis through the pivot and return ``self``.

        Positive angles turn x towards y (counter-clockwise seen from the front).

        Parameters
        ----------
        degrees : float or Angle
            Angle (numbers are degrees).
        about : str or (float, float, float), optional
            Pivot, as for :meth:`rotate_x`. Defaults to the node's :attr:`anchor`.
        local : bool, optional
            Turn about the node's own z axis. Defaults to False.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> [round(v) for v in scene3d.Node().rotate_z(90).t.values[:3]]
        [0, -1, 0]
        """
        self._compose(Matrix3D.rotate_z(_degrees(degrees)), local, about)

    @moves
    def rotate3d(self, x: float, y: float, z: float, degrees: AngleLike, *, about: Pivot3D | None = None,
                 local: bool = False) -> None:
        """Turn about the axis ``(x, y, z)`` through the pivot and return ``self``.

        Parameters
        ----------
        x, y, z : float
            Axis direction; its length does not matter.
        degrees : float or Angle
            Angle (numbers are degrees); counter-clockwise looking down the axis towards the origin.
        about : str or (float, float, float), optional
            Pivot, as for :meth:`rotate_x`. Defaults to the node's :attr:`anchor`.
        local : bool, optional
            Read the axis in the node's own frame. Defaults to False.

        Raises
        ------
        ValueError
            If the axis is ``(0, 0, 0)``.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> [round(v) for v in scene3d.Node().rotate3d(0, 1, 0, 90).t.values[:3]]
        [0, 0, 1]
        """
        self._compose(Matrix3D.rotate3d(x, y, z, _degrees(degrees)), local, about)

    @moves
    def scale(self, sx: float, sy: float | None = None, sz: float | None = None, *, about: Pivot3D | None = None,
              local: bool = False) -> None:
        """Scale about the pivot and return ``self``; negative factors mirror.

        Parameters
        ----------
        sx : float
            Factor along x, a plain number (a length raises: move by lengths with :meth:`translate`).
        sy, sz : float, optional
            Factors along y and z. Default to *sx*.
        about : str or (float, float, float), optional
            Fixed point, as for :meth:`rotate_x`. Defaults to the node's :attr:`anchor`.
        local : bool, optional
            Scale along the node's own axes. Defaults to False.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Node().scale(2).t.values[10]
        2.0
        >>> scene3d.box().scale(2, about="bottom_center").bbox.bottom
        -0.5
        """
        x = _factor(sx)
        self._compose(Matrix3D.scale(x, x if sy is None else _factor(sy), x if sz is None else _factor(sz)), local, about)

    @moves
    def flip_x(self, *, about: Pivot3D | None = None, local: bool = False) -> None:
        """Mirror left-right, across the plane ``x = about.x``, and return ``self``.

        Parameters
        ----------
        about : str or (float, float, float), optional
            A point on the mirror, as for :meth:`rotate_x`. Defaults to the node's :attr:`anchor`.
        local : bool, optional
            Mirror along the node's own x axis. Defaults to False.

        See Also
        --------
        flip_y, flip_z : Mirror top-bottom and front-back.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().translate(1, 0, 0).flip_x(about=(0, 0, 0)).position
        Point3D(x=-1.0, y=0.0, z=0.0)
        """
        self._compose(Matrix3D.scale(-1.0, 1.0, 1.0), local, about)

    @moves
    def flip_y(self, *, about: Pivot3D | None = None, local: bool = False) -> None:
        """Mirror top-bottom, across the plane ``y = about.y``, and return ``self``.

        Parameters
        ----------
        about : str or (float, float, float), optional
            A point on the mirror, as for :meth:`rotate_x`. Defaults to the node's :attr:`anchor`.
        local : bool, optional
            Mirror along the node's own y axis. Defaults to False.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.cone().flip_y(about="bottom").bbox.top
        -0.5
        """
        self._compose(Matrix3D.scale(1.0, -1.0, 1.0), local, about)

    @moves
    def flip_z(self, *, about: Pivot3D | None = None, local: bool = False) -> None:
        """Mirror front-back, across the plane ``z = about.z``, and return ``self``.

        Parameters
        ----------
        about : str or (float, float, float), optional
            A point on the mirror, as for :meth:`rotate_x`. Defaults to the node's :attr:`anchor`.
        local : bool, optional
            Mirror along the node's own z axis. Defaults to False.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().translate(0, 0, 2).flip_z(about=(0, 0, 0)).position.z
        -2.0
        """
        self._compose(Matrix3D.scale(1.0, 1.0, -1.0), local, about)

    @moves
    def apply(self, matrix: Matrix3D | ArrayLike, *, local: bool = False) -> None:
        """Compose *matrix* with the transform (after it, in the parent's frame) and return ``self``.

        Unlike the turns and scales, *matrix* is applied as is, about the parent's origin.

        Parameters
        ----------
        matrix : Matrix3D or array_like
            A :class:`~vecscript.Matrix3D` or a ``(4, 4)`` array read row by row.
        local : bool, optional
            Compose before the transform, in the node's own frame. Defaults to False.

        Examples
        --------
        >>> import vecscript as vs
        >>> from vecscript import scene3d
        >>> scene3d.Node().apply(vs.Matrix3D.translate(0, 0, 4)).position
        Point3D(x=0.0, y=0.0, z=4.0)
        """
        op = as_matrix_3d(matrix)
        self.t = self.t @ op if local else op @ self.t

    @moves
    def reset(self) -> None:
        """Clear the transform to the identity and return ``self``.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Node().translate(1, 2, 3).reset().t.is_identity
        True
        """
        self.t = Matrix3D()

    @moves
    def look_at(self, target: Point3DLike, *, up: Point3DLike = DEFAULT_UP) -> None:
        """Turn the node in place so its -z axis points at *target* and return ``self``.

        Cameras look down their -z axis, so this aims a camera. The node keeps its position and loses
        any scale.

        Parameters
        ----------
        target : (float, float, float)
            The point to face, in the parent's coordinates.
        up : (float, float, float), optional
            The direction the node's +y should lean towards. Defaults to y up.

        Raises
        ------
        ValueError
            If *target* is the node's own position.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> node = scene3d.Node().translate(0, 0, 5).look_at((0, 0, 0))
        >>> node.position, node.t.values[10]
        (Point3D(x=0.0, y=0.0, z=5.0), 1.0)
        """
        frame = frame_at(self._origin(), as_point_3d(target, "target"), as_point_3d(up, "up direction"))
        self.t = Matrix3D.from_array(frame)

    def _compose(self, op: Matrix3D, local: bool, about: Pivot3D | None) -> None:
        """Compose *op* about the pivot: *about* when given, else the :attr:`anchor` (the origin unless set)."""
        if local:
            if about is not None or self._anchor is not None:
                x, y, z = self.anchor if about is None else self._pivot(about, local=True)
                op = Matrix3D.translate(x, y, z) @ op @ Matrix3D.translate(-x, -y, -z)
            self.t = self.t @ op
            return
        x, y, z = self.position if about is None else self._pivot(about, local=False)
        self.t = Matrix3D.translate(x, y, z) @ op @ Matrix3D.translate(-x, -y, -z) @ self.t

    def _pivot(self, about: Pivot3D, *, local: bool) -> tuple[float, float, float]:
        if not isinstance(about, str):
            point = as_point_3d(about, "pivot")
            return (float(point[0]), float(point[1]), float(point[2]))
        box = self._local_bbox() if local else self.bbox
        if box.empty:
            from .bbox import anchor_shares

            anchor_shares(about)
            return (0.0, 0.0, 0.0) if local else self.position
        return box.point(about)


def _factor(value: float) -> float:
    return plain_number(value, "a scale factor", "move by lengths with translate(), or size a primitive with lengths")


def _degrees(value: AngleLike) -> float:
    return as_degrees(value, "a turn")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
