"""
Placing 3D nodes relative to points, paths and each other: ``place``, ``align``, ``right_of`` ... ``behind``,
``place_along`` and :func:`distribute`, the 2D placement words with a third axis.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from typing import TYPE_CHECKING, Any, Literal, TypeVar

import numpy as np

from ._constants import AXES
from ._kept import move, moves
from ._math import as_point_3d, transform_points
from ._units import tracking, world_length

if TYPE_CHECKING:
    from ...model.transform.matrix3d import Matrix3D
    from ...types import ArrayLike, Geometry, LengthLike, Point3DLike
    from .bbox import BBox3D, Point3D
    from .world import Node

__all__ = ["NodePlacement", "distribute"]

N = TypeVar("N", bound="Node")


class NodePlacement:
    """Placement of a 3D node: each method moves it with :meth:`translate` and returns it.

    Points and boxes are in the parent's coordinates, except those of a target node, which are read in the
    world and brought into this node's parent, so nodes under different groups line up.
    """

    if TYPE_CHECKING:
        parent: Node | None
        t: Matrix3D

        def _local_bbox(self) -> BBox3D: ...

        @property
        def position(self) -> Point3D: ...

        @property
        def bbox(self) -> BBox3D: ...

        @property
        def world_bbox(self) -> BBox3D: ...

        def translate(self, dx: LengthLike, dy: LengthLike = 0.0, dz: LengthLike = 0.0, *,
                      local: bool = False) -> Any: ...

    @moves
    def place(self, point: Point3DLike, /, *, at: str | None = None) -> None:
        """Move the node so its :attr:`anchor`, or the named point *at* of its box, lands on *point*; return ``self``.

        Parameters
        ----------
        point : (float, float, float)
            The target in the parent's coordinates; coordinates may be lengths (``"2cm"``). A point read from
            another node (``crate.top_center``) converts from that node's coordinates.
        at : str, optional
            A point name of :attr:`bbox` (``"bottom"``, ``"top_left_front"``; see
            :meth:`BBox3D.point <vecscript.scene3d.BBox3D.point>`). Defaults to None, the :attr:`anchor`.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> world = scene3d.World()
        >>> table = world.add(scene3d.box(2, 0.1, 1)).place((0, 1, 0), at="top")
        >>> vase = world.add(scene3d.cylinder(0.2, 0.6)).place(table.bbox.top_center, at="bottom")
        >>> vase.bbox.bottom, vase.bbox.top
        (1.0, 1.6)
        """
        from ._spaced import convert

        goal = convert(point, self.parent)
        here = np.asarray(self.position if at is None else self._point(at))
        self.translate(*(goal - here).tolist())

    @moves
    def align(self, target: Node | BBox3D | Point3DLike, at: str = "center", *, to: str | None = None,
              offset: Point3DLike = (0.0, 0.0, 0.0)) -> None:
        """Move the node so its point *at* meets the point *to* of *target*, plus *offset*; return ``self``.

        Parameters
        ----------
        target : Node, BBox3D or (float, float, float)
            What to line up with: a node's box (read in the world, so any two nodes of a world work), a box
            or a point in the parent's coordinates.
        at : str, optional
            A point name of this node's box. Defaults to ``"center"``.
        to : str, optional
            A point name of the target's box. Defaults to *at*, so ``a.align(b, "bottom")`` puts both on
            one level and ``a.align(b, "bottom", to="top")`` stands *a* on *b*.
        offset : (float, float, float), optional
            Extra shift afterwards, for gaps. Defaults to ``(0, 0, 0)``.

        Raises
        ------
        TypeError
            If this node or the target node shows nothing to measure.

        See Also
        --------
        right_of, above, in_front_of : Shortcuts that sit one node beside another.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> world = scene3d.World()
        >>> crate = world.add(scene3d.box(2, 1, 1)).translate(3, 0.5, 0)
        >>> ball = world.add(scene3d.sphere(0.25)).align(crate, "bottom", to="top")
        >>> ball.bbox.center
        Point3D(x=3.0, y=1.25, z=0.0)
        """
        from ._spaced import convert
        from .bbox import BBox3D
        from .world import Node

        if isinstance(target, Node):
            box = target.world_bbox
            if box.empty:
                raise TypeError(f"align() needs a target that shows something, {target!r} has nothing to measure")
            goal = self._from_world(np.asarray(box.point(to or at)))
        elif isinstance(target, BBox3D):
            goal = convert(target.point(to or at), self.parent)
        else:
            goal = convert(target, self.parent)
        if self.bbox.empty:
            raise TypeError(f"align() needs a node that shows something, {self!r} has nothing to measure")
        shift = goal + as_point_3d(offset, "offset") - np.asarray(self._point(at))
        self.translate(*shift.tolist())

    @moves
    def right_of(self, target: Node | BBox3D, *, gap: LengthLike = 0.0, align: str = "center") -> None:
        """Sit the node *gap* to the right of *target* (along +x) and return ``self``.

        Parameters
        ----------
        target : Node or BBox3D
            What to sit beside.
        gap : float or length, optional
            Space between the two boxes. Defaults to 0.
        align : str, optional
            Which sides line up on the other axes: ``"center"``, ``"bottom"``, ``"top"``, ``"front"``,
            ``"back"`` or two joined (``"bottom_back"``). Defaults to ``"center"``.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> world = scene3d.World()
        >>> tall = world.add(scene3d.box(1, 2, 1)).place((0, 0, 0), at="bottom")
        >>> short = world.add(scene3d.box()).right_of(tall, gap=0.5, align="bottom")
        >>> short.bbox.left, short.bbox.bottom
        (1.0, 0.0)
        """
        self._beside(target, align, "left", "right", (world_length(gap, "gap"), 0.0, 0.0))

    @moves
    def left_of(self, target: Node | BBox3D, *, gap: LengthLike = 0.0, align: str = "center") -> None:
        """Sit the node *gap* to the left of *target* (along -x) and return ``self``; see :meth:`right_of`.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().left_of(scene3d.box(), gap=1).bbox.right
        -1.5
        """
        self._beside(target, align, "right", "left", (-world_length(gap, "gap"), 0.0, 0.0))

    @moves
    def above(self, target: Node | BBox3D, *, gap: LengthLike = 0.0, align: str = "center") -> None:
        """Stand the node *gap* above *target* (along +y) and return ``self``; see :meth:`right_of`.

        *align* names the sides that line up across: ``"center"``, ``"left"``, ``"right"``, ``"front"``,
        ``"back"`` or two joined.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.sphere(0.25).above(scene3d.box(), align="front").bbox.front
        0.5
        """
        self._beside(target, align, "bottom", "top", (0.0, world_length(gap, "gap"), 0.0))

    @moves
    def below(self, target: Node | BBox3D, *, gap: LengthLike = 0.0, align: str = "center") -> None:
        """Hang the node *gap* below *target* (along -y) and return ``self``; see :meth:`above`.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().below(scene3d.box()).bbox.top
        -0.5
        """
        self._beside(target, align, "top", "bottom", (0.0, -world_length(gap, "gap"), 0.0))

    @moves
    def in_front_of(self, target: Node | BBox3D, *, gap: LengthLike = 0.0, align: str = "center") -> None:
        """Put the node *gap* in front of *target* (along +z, towards the viewer) and return ``self``.

        *align* names the sides that line up across: ``"center"``, ``"bottom"``, ``"top"``, ``"left"``,
        ``"right"`` or two joined.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().in_front_of(scene3d.box(), gap=0.5).bbox.back
        1.0
        """
        self._beside(target, align, "back", "front", (0.0, 0.0, world_length(gap, "gap")))

    @moves
    def behind(self, target: Node | BBox3D, *, gap: LengthLike = 0.0, align: str = "center") -> None:
        """Put the node *gap* behind *target* (along -z) and return ``self``; see :meth:`in_front_of`.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().behind(scene3d.box()).bbox.front
        -0.5
        """
        self._beside(target, align, "front", "back", (0.0, 0.0, -world_length(gap, "gap")))

    @moves
    def place_along(self, path: Geometry | ArrayLike, position: LengthLike = 0.0, *,
                    by: Literal["fraction", "length"] = "fraction", at: str | None = None,
                    orient: bool = True) -> None:
        """Move the node onto a path, turned to face along it, and return ``self``.

        The 3D form of the 2D ``place_along``: the origin (or the point *at* of the box) lands on the path,
        and with *orient* the node turns so its +x axis follows the direction of travel, its +y axis as near
        to up as the path allows. The turn replaces any the node had (its scale stays), so placing again
        moves it on rather than adding up.

        Parameters
        ----------
        path : array_like, shape, PathData or str
            Points ``(N, 3)`` in the parent's coordinates, or a 2D path laid on the floor as seen from
            above (page x along x, page y along z).
        position : float or length, optional
            Where along the path: a fraction of its length, or a distance from its start with
            ``by="length"``. Defaults to 0, the start.
        by : {"fraction", "length"}, optional
            How *position* is measured. Defaults to ``"fraction"``.
        at : str, optional
            A point name of the node's own box (``"bottom"``), read before turning. Defaults to None, the
            origin.
        orient : bool, optional
            Turn the node to face along the path; False only moves it. Defaults to True.

        Raises
        ------
        ValueError
            If the path has no length, *by* is unknown or *at* is not a point name.

        See Also
        --------
        distribute : Space nodes out along an axis.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> road = [(0, 0, 0), (4, 0, 0), (4, 0, -4)]
        >>> car = scene3d.box(1, 0.5, 0.5).place_along(road, 0.75, at="bottom")
        >>> [round(v, 6) + 0.0 for v in car.bbox.bottom_center]
        [4.0, 0.0, -2.0]

        A fence of posts along a path drawn in 2D, laid on the floor:

        >>> world = scene3d.World()
        >>> post = scene3d.box(0.1, 1, 0.1)
        >>> posts = [world.add(post.clone()).place_along("M0 0 H6", step / 6, at="bottom") for step in range(7)]
        >>> [round(each.bbox.center.x, 6) for each in posts][:3]
        [0.0, 1.0, 2.0]
        """
        from ...model.transform.matrix3d import Matrix3D
        from ._along import frame_along, path_points

        point, forward = frame_along(path_points(path), position, by)
        here = np.zeros(3)
        if at is not None:
            box = self._local_bbox()
            here = np.asarray(box.point(at)) if not box.empty else here
        current = np.asarray(self.t)
        sizes = np.linalg.norm(current[:3, :3], axis=0)
        if orient:
            up = np.array([0.0, 1.0, 0.0]) if abs(forward[1]) < 0.999 else np.array([-1.0, 0.0, 0.0])
            back = np.cross(forward, up)
            back = back / np.linalg.norm(back)
            linear = np.column_stack([forward, np.cross(back, forward), back]) * sizes
        else:
            linear = current[:3, :3]
        matrix = np.eye(4)
        matrix[:3, :3] = linear
        matrix[:3, 3] = point - linear @ here
        self.t = Matrix3D.from_array(matrix)

    def _beside(self, target: Node | BBox3D, align: str, side: str, facing: str, offset: tuple[float, float, float]) -> None:
        words = "" if align in ("center", "centre", "middle") else f"_{align}"
        self.align(target, f"{side}{words}", to=f"{facing}{words}", offset=offset)

    def _point(self, name: str) -> Point3D:
        box = self.bbox
        if box.empty:
            from .bbox import Point3D, anchor_shares

            anchor_shares(name)
            return Point3D(*self.position)
        return box.point(name)

    def _from_world(self, point: np.ndarray) -> np.ndarray:
        """A world point in this node's parent's coordinates (where the node's box and moves are)."""
        parent = self.parent
        if parent is None:
            return point
        frame = np.asarray(parent.world_matrix)
        slot = parent._slot(self)  # type: ignore[arg-type]
        if slot is not None:
            frame = frame @ slot
        return transform_points(np.linalg.inv(frame), point[None])[0]


def distribute(nodes: Sequence[N], axis: str = "x", *, gap: LengthLike | None = None) -> list[N]:
    """Space *nodes* out along an axis, moving each with :meth:`~vecscript.scene3d.Node.translate`.

    Parameters
    ----------
    nodes : sequence of Node
        The nodes, in order along the axis.
    axis : {"x", "y", "z"}, optional
        The axis. Defaults to ``"x"``.
    gap : float or length, optional
        Space between neighboring boxes; the first node stays and the rest follow it. Defaults to None:
        the first and last stay and the others move so the gaps between all of them are equal.

    Returns
    -------
    list of Node
        The nodes.

    Raises
    ------
    ValueError
        If the axis is unknown.
    TypeError
        If a node shows nothing to measure.

    See Also
    --------
    Stack3D : A layout that keeps its children spaced as they change.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> world = scene3d.World()
    >>> crates = [world.add(scene3d.box(size, size, size)) for size in (1, 0.5, 1)]
    >>> _ = crates[2].translate(4, 0, 0)
    >>> [round(crate.bbox.left, 6) for crate in scene3d.distribute(crates)]
    [-0.5, 1.75, 3.5]
    >>> [round(crate.bbox.left, 6) for crate in scene3d.distribute(crates, gap=0.5)]
    [-0.5, 1.0, 2.0]
    """
    if axis not in AXES:
        raise ValueError(f"axis is one of {', '.join(map(repr, AXES))}, got {axis!r}")
    index = AXES.index(axis)
    listed = list(nodes)
    with tracking() as seen:
        shifts = _spread(listed, index, gap)
    if len(listed) < 2:
        return listed
    for number, node in enumerate(listed):
        if seen[0]:
            move(node, partial(_spread_one, listed, number, index, gap))
        else:
            node.translate(*shifts[number])
    return listed


def _spread(nodes: Sequence[Node], index: int, gap: LengthLike | None) -> list[list[float]]:
    """The moves along axis *index* that space *nodes* out, one ``[dx, dy, dz]`` per node."""
    boxes = []
    for node in nodes:
        box = node.bbox
        if box.empty:
            raise TypeError(f"distribute() needs nodes that show something, {node!r} has nothing to measure")
        boxes.append(box)
    if len(boxes) < 2:
        return [[0.0, 0.0, 0.0] for _ in boxes]
    sizes = [box.size[index] for box in boxes]
    start = boxes[0].low[index]
    if gap is None:
        room = boxes[-1].high[index] - start - sum(sizes)
        space = room / (len(boxes) - 1)
    else:
        space = world_length(gap, "gap")
    edge = start
    shifts = []
    for box, size in zip(boxes, sizes, strict=True):
        shift = [0.0, 0.0, 0.0]
        shift[index] = edge - box.low[index]
        shifts.append(shift)
        edge += size + space
    return shifts


def _spread_one(nodes: Sequence[Node], number: int, index: int, gap: LengthLike | None) -> None:
    """Move node *number* of *nodes* to its place in :func:`distribute`, the others standing where they are."""
    nodes[number].translate(*_spread(nodes, index, gap)[number])


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
