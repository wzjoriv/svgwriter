"""
The points of a 3D node as attributes (:class:`NodePoints`): its anchor, its position and the 27 named points and
six edges of its box, each read and written like those of a 2D element (``lamp.bottom = crate.top``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, overload

import numpy as np

from ._constants import EDGE_NAMES, ORIGIN_POINT
from ._kept import moves
from ._spaced import convert_edge, spaced_point
from .bbox import BBox3D, Point3D, anchor_shares

if TYPE_CHECKING:
    from ...model.transform.matrix3d import Matrix3D
    from ...types import LengthLike, Pivot3D, Point3DLike
    from .world import Node

__all__ = ["NodePoints"]


class _NodeAnchor:
    """A named point of a node's :attr:`~Node.bbox`, in the parent's coordinates; assigning moves the node there."""

    name: str

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name

    @overload
    def __get__(self, node: None, owner: type | None = None) -> _NodeAnchor: ...
    @overload
    def __get__(self, node: NodePoints, owner: type | None = None) -> Point3D: ...
    def __get__(self, node: NodePoints | None, owner: type | None = None) -> Point3D | _NodeAnchor:
        return self if node is None else node.bbox.point(self.name)

    def __set__(self, node: NodePoints, value: Point3DLike) -> None:
        node.place(value, at=self.name)


class _NodeEdge:
    """One side of a node's :attr:`~Node.bbox` (``top`` is its highest y); assigning moves the node along that axis."""

    name: str
    axis: int

    def __set_name__(self, owner: type, name: str) -> None:
        self.name, self.axis = name, EDGE_NAMES.index(name) // 2

    @overload
    def __get__(self, node: None, owner: type | None = None) -> _NodeEdge: ...
    @overload
    def __get__(self, node: NodePoints, owner: type | None = None) -> float: ...
    def __get__(self, node: NodePoints | None, owner: type | None = None) -> float | _NodeEdge:
        return self if node is None else getattr(node.bbox, self.name)

    def __set__(self, node: NodePoints, value: LengthLike) -> None:
        node._set_edge(self.name, self.axis, value)


class NodePoints:
    """Where a node is, as attributes to read and assign: :attr:`anchor`, :attr:`position`, the six edges
    (``left``, ``right``, ``bottom``, ``top``, ``back``, ``front``) and the 27 named points of its box
    (``top_center``, ``bottom_left_front``, ``center``...).

    Reading an edge or point gives it in the parent's coordinates, as on :attr:`bbox`; assigning one moves the
    node so that edge or point lands there. A value read from another node converts from that node's
    coordinates, so ``lamp.bottom_center = crate.top_center`` stands the lamp on the crate even when they sit in
    different groups or units, and lengths add in the unit of the space they were read in
    (``crate.top + "4mm"``).

    Examples
    --------
    >>> from vecscript import scene3d
    >>> world = scene3d.World()
    >>> crate = world.add(scene3d.box(2, 1, 1))
    >>> ball = world.add(scene3d.sphere(0.25))
    >>> ball.bottom = crate.top
    >>> ball.left = crate.right + 0.5
    >>> ball.center
    Point3D(x=1.75, y=0.75, z=0.0)
    """

    _anchor: str | tuple[float, float, float] | None = None

    if TYPE_CHECKING:
        parent: Node | None
        t: Matrix3D

        @property
        def bbox(self) -> BBox3D: ...

        @property
        def world_matrix(self) -> Matrix3D: ...

        def _map(self) -> Matrix3D: ...

        def _local_bbox(self) -> BBox3D: ...

        def place(self, point: Point3DLike, /, *, at: str | None = None) -> Any: ...

        def translate(self, dx: LengthLike, dy: LengthLike = 0.0, dz: LengthLike = 0.0, *,
                      local: bool = False) -> Any: ...

    @property
    def anchor(self) -> Point3D:
        """The pivot of turns, scales and mirrors, and the point :attr:`position` and :meth:`place` move, in the
        node's own coordinates; its origin unless set.

        Assign a point name of the node's own box (``"bottom"``, ``"top_left_front"``; see
        :meth:`BBox3D.point <vecscript.scene3d.BBox3D.point>`), read on the box each time so it follows the
        geometry, a point in the node's own coordinates, or ``"origin"`` or None to go back to the origin.
        ``about=`` on a single move overrides it. A saved view keeps it.

        Raises
        ------
        ValueError
            On assigning an unknown name.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> lamp = scene3d.cylinder(0.1, 1)
        >>> lamp.anchor
        Point3D(x=0.0, y=0.0, z=0.0)
        >>> lamp.anchor = "bottom"
        >>> lamp.anchor, lamp.rotate_z(90).bbox.left
        (Point3D(x=0.0, y=-0.5, z=0.0), -1.0)
        """
        kept = self._anchor
        if kept is None:
            point = Point3D(0.0, 0.0, 0.0)
        elif isinstance(kept, str):
            box = self._local_bbox()
            point = Point3D(0.0, 0.0, 0.0) if box.empty else BBox3D(*box).point(kept)
        else:
            point = Point3D(*kept)
        return spaced_point(point, self)  # type: ignore[arg-type]

    @anchor.setter
    def anchor(self, value: Pivot3D | None) -> None:
        if isinstance(value, str):
            name = value.lower()
            if name != ORIGIN_POINT:
                anchor_shares(name)
            self._anchor = None if name == ORIGIN_POINT else name
            return
        if value is None:
            self._anchor = None
            return
        from ._math import as_point_3d

        x, y, z = (float(v) + 0.0 for v in as_point_3d(value, "anchor"))
        self._anchor = (x, y, z)

    @property
    def position(self) -> Point3D:
        """Where the node's :attr:`anchor` (its origin unless set) sits in its parent's coordinates; assign to move
        it there.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> post = scene3d.Node().translate(2, 0, -1)
        >>> post.position
        Point3D(x=2.0, y=0.0, z=-1.0)
        >>> post.position = (0, 1, 0)
        >>> post.position
        Point3D(x=0.0, y=1.0, z=0.0)
        """
        return spaced_point(self._in_parent(np.asarray(self.anchor)), self.parent)

    @position.setter
    def position(self, value: Point3DLike) -> None:
        self.place(value)

    @property
    def world_position(self) -> Point3D:
        """Where the node's :attr:`anchor` sits in the world, after every ancestor's transform and layout.

        See Also
        --------
        position : The same point in the parent's coordinates.
        world_bbox : The node's box in the world.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> outer = scene3d.Group3D().translate(1, 0, 0)
        >>> outer.add(scene3d.Node().translate(0, 2, 0)).world_position
        Point3D(x=1.0, y=2.0, z=0.0)
        """
        matrix = np.asarray(self.world_matrix, dtype=float)
        point = matrix @ np.append(np.asarray(self.anchor, dtype=float), 1.0)
        return spaced_point(Point3D(*(float(v) + 0.0 for v in point[:3] / point[3])), _root(self))

    def _origin(self) -> np.ndarray:
        """Where the node's own origin sits in its parent's coordinates, whatever its anchor."""
        values = self.t.values
        return np.array([values[3], values[7], values[11]], dtype=float) + 0.0

    def _in_parent(self, point: np.ndarray) -> Point3D:
        if self._anchor is None:
            return Point3D(*self._origin().tolist())
        mapped = np.asarray(self._map(), dtype=float) @ np.append(point, 1.0)
        return Point3D(*(float(v) + 0.0 for v in mapped[:3] / mapped[3]))

    @moves
    def _set_edge(self, name: str, axis: int, value: LengthLike) -> None:
        box = self.bbox
        goal = convert_edge(value, axis, self.parent, np.asarray(box.center, dtype=float))
        shift = [0.0, 0.0, 0.0]
        shift[axis] = goal - float(getattr(box, name))
        self.translate(*shift)

    top_left_back = _NodeAnchor()
    top_left = _NodeAnchor()
    top_left_front = _NodeAnchor()
    top_center_back = _NodeAnchor()
    top_center = _NodeAnchor()
    top_center_front = _NodeAnchor()
    top_right_back = _NodeAnchor()
    top_right = _NodeAnchor()
    top_right_front = _NodeAnchor()
    center_left_back = _NodeAnchor()
    center_left = _NodeAnchor()
    center_left_front = _NodeAnchor()
    center_center_back = _NodeAnchor()
    center = _NodeAnchor()
    center_center_front = _NodeAnchor()
    center_right_back = _NodeAnchor()
    center_right = _NodeAnchor()
    center_right_front = _NodeAnchor()
    bottom_left_back = _NodeAnchor()
    bottom_left = _NodeAnchor()
    bottom_left_front = _NodeAnchor()
    bottom_center_back = _NodeAnchor()
    bottom_center = _NodeAnchor()
    bottom_center_front = _NodeAnchor()
    bottom_right_back = _NodeAnchor()
    bottom_right = _NodeAnchor()
    bottom_right_front = _NodeAnchor()
    left = _NodeEdge()
    right = _NodeEdge()
    bottom = _NodeEdge()
    top = _NodeEdge()
    back = _NodeEdge()
    front = _NodeEdge()


def _root(node: Any) -> Node | None:
    if node.parent is None:
        return None
    while node.parent is not None:
        node = node.parent
    return node  # type: ignore[no-any-return]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
