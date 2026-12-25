"""
Layouts in 3D: :class:`Stack3D` (a row, a column or a pile), :class:`Grid3D` and :class:`Arc3D` (a fan or a circle).

A layout is a group that places its children from their bounds every time it is drawn, like the 2D
:class:`~vecscript.HStack` and :class:`~vecscript.Grid`: add, remove or resize a child, or change ``gap``,
and the others move up. Where a layout puts a child comes on top of the child's own transform, so a child
can still turn or rise in its slot. Layouts center their content on their own origin, as the primitives do.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, ClassVar, Literal

import numpy as np

from ._constants import (
    ALIGN_SHARE,
    ALIGNMENTS,
    ARC_AXIS,
    ARC_RADIUS,
    AXES,
    FULL_TURN,
    GRID_PLANE,
    GRID_PLANES,
    LAYOUT_ALIGN,
    STACK_AXIS,
)
from ._kept import LengthField
from .world import Group3D, Node, mesh_points

if TYPE_CHECKING:
    from ...types import ArrayLike, LengthLike

__all__ = ["Arc3D", "Grid3D", "Layout3D", "Stack3D"]

Axis = Literal["x", "y", "z"]
Align = Literal["start", "center", "end"]


def _choice(value: str, choices: tuple[str, ...], what: str) -> str:
    if value not in choices:
        raise ValueError(f"unknown {what} {value!r}; choose one of {', '.join(choices)}")
    return value


def _translation(offset: ArrayLike) -> np.ndarray:
    matrix = np.eye(4)
    matrix[:3, 3] = offset
    return matrix


def _extent(child: Node) -> tuple[np.ndarray, np.ndarray]:
    """The box around *child*'s meshes in its parent's frame before the layout moves it; a point at its origin
    when it has none."""
    points = mesh_points(child, np.eye(4))
    if points is None:
        origin = np.asarray(child.position, dtype=float)
        return origin, origin
    return points.min(axis=0), points.max(axis=0)


class Layout3D(Group3D):
    """A group that places its children from their bounds; the base of :class:`Stack3D`, :class:`Grid3D` and
    :class:`Arc3D`.

    Subclasses define :meth:`arrange`, which gives the offset matrix of every child.

    Parameters
    ----------
    *children : Node
        The nodes to place, in order.
    align : {"start", "center", "end"}, optional
        Where each child sits in the room the layout gives it, on the axes the layout does not line children
        up along. Defaults to ``"center"``.
    name : str, optional
        A name to find the layout by. Defaults to None.
    visible : bool, optional
        Whether the layout's nodes are drawn. Defaults to True.

    Raises
    ------
    ValueError
        If *align* is not one of the names above.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> row = scene3d.Stack3D(scene3d.box(), scene3d.box())
    >>> isinstance(row, scene3d.Layout3D), len(row)
    (True, 2)
    """

    _settings: ClassVar[tuple[str, ...]] = ("align",)

    def __init__(self, *children: Node, align: Align = LAYOUT_ALIGN, name: str | None = None,
                 visible: bool = True) -> None:
        super().__init__(name=name, visible=visible)
        self.align_items = align
        for child in children:
            self.add(child)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "align":
            raise AttributeError(f"{type(self).__name__}.align is the align() method; the align= argument is stored "
                                 "as align_items: assign align_items instead", name=name, obj=self)
        super().__setattr__(name, value)

    @property
    def align_items(self) -> Align:
        """Where each child sits in its room: ``"start"``, ``"center"`` or ``"end"`` (the ``align=`` argument).

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Stack3D(align="start").align_items
        'start'
        """
        return self._align

    @align_items.setter
    def align_items(self, value: Align) -> None:
        self._align: Align = _choice(value, ALIGNMENTS, "align")  # type: ignore[assignment]

    def settings(self) -> dict[str, Any]:
        """The layout's options, as keyword arguments that build the same layout.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Stack3D(gap=0.2, axis="y").settings()
        {'align': 'center', 'axis': 'y', 'gap': 0.2}
        """
        return {name: getattr(self, "align_items" if name == "align" else name) for name in self._settings}

    def arrange(self, extents: list[tuple[np.ndarray, np.ndarray]]) -> list[np.ndarray]:
        """The ``(4, 4)`` offset of each child, from the box each child takes up before it is placed.

        Parameters
        ----------
        extents : list of (ndarray, ndarray)
            The lowest and highest corner of each child, in the layout's frame.

        Returns
        -------
        list of ndarray
            One matrix per child, applied after the child's own transform.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript import scene3d
        >>> cube = (np.full(3, -0.5), np.full(3, 0.5))
        >>> [m[0, 3].item() for m in scene3d.Stack3D().arrange([cube, cube])]
        [-0.5, 0.5]
        """
        return [np.eye(4) for _ in extents]

    def _slots(self) -> list[np.ndarray]:
        return self.arrange([_extent(child) for child in self.children])

    def _cross(self, low: np.ndarray, high: np.ndarray, room: np.ndarray, start: np.ndarray) -> np.ndarray:
        """The offset that puts the box *low*..*high* at :attr:`align_items` in the room *start*..*start* + *room*."""
        return start + ALIGN_SHARE[self.align_items] * (room - (high - low)) - low


class Stack3D(Layout3D):
    """Children in a line along one axis, *gap* apart and centered on the origin: a row, a column or a pile.

    The 3D :class:`~vecscript.HStack` and :class:`~vecscript.VStack`: ``axis="x"`` lines children up from
    left to right, ``"y"`` piles them from the bottom up and ``"z"`` lines them up from back to front.

    Parameters
    ----------
    *children : Node
        The nodes, in order along the axis.
    axis : {"x", "y", "z"}, optional
        The axis the children follow. Defaults to ``"x"``.
    gap : float, optional
        Space between the bounds of neighbors, in world units; negative values overlap them. Defaults to 0.
    align : {"start", "center", "end"}, optional
        Placement on the two other axes, against the largest child: ``"start"`` lines up the low sides (the
        bottoms and backs), ``"end"`` the high ones. Defaults to ``"center"``.
    name : str, optional
        A name to find the stack by. Defaults to None.
    visible : bool, optional
        Whether the stack's nodes are drawn. Defaults to True.

    Raises
    ------
    ValueError
        If *axis* or *align* is not one of the names above.

    See Also
    --------
    Grid3D : Children in rows and columns.
    Arc3D : Children along an arc or around a circle.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> row = scene3d.Stack3D(scene3d.box(1, 1, 1), scene3d.box(1, 2, 1), gap=0.5, align="start")
    >>> row.bbox
    BBox3D(x=-1.25, y=-1.0, z=-0.5, width=2.5, height=2.0, depth=1.0)
    >>> row.children[0].bbox.high
    Point3D(x=-0.25, y=0.0, z=0.5)
    >>> pile = scene3d.Stack3D(scene3d.box(), scene3d.box(), axis="y")
    >>> pile.children[1].bbox.bottom
    0.0
    """

    gap: LengthField[float, LengthLike] = LengthField("gap")
    """The space between neighboring children, in the layout's unit; set a number or a length."""
    _settings = ("align", "axis", "gap")

    def __init__(self, *children: Node, axis: Axis = STACK_AXIS, gap: LengthLike = 0.0, align: Align = LAYOUT_ALIGN,
                 name: str | None = None, visible: bool = True) -> None:
        self.axis = axis
        self.gap = gap
        super().__init__(*children, align=align, name=name, visible=visible)

    @property
    def axis(self) -> Axis:
        """The axis the children follow: ``"x"``, ``"y"`` or ``"z"``.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Stack3D(axis="z").axis
        'z'
        """
        return self._axis

    @axis.setter
    def axis(self, value: Axis) -> None:
        self._axis: Axis = _choice(value, AXES, "axis")  # type: ignore[assignment]

    def arrange(self, extents: list[tuple[np.ndarray, np.ndarray]]) -> list[np.ndarray]:
        """The offset of each child: one after another along :attr:`axis`, aligned on the other two.

        Parameters
        ----------
        extents : list of (ndarray, ndarray)
            The lowest and highest corner of each child, in the stack's frame.

        Returns
        -------
        list of ndarray
            One ``(4, 4)`` matrix per child.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript import scene3d
        >>> cube = (np.full(3, -0.5), np.full(3, 0.5))
        >>> [m[1, 3].item() for m in scene3d.Stack3D(axis="y", gap=1).arrange([cube, cube])]
        [-1.0, 1.0]
        """
        if not extents:
            return []
        index = AXES.index(self.axis)
        sizes = np.array([high - low for low, high in extents])
        room = sizes.max(axis=0)
        cursor = -(sizes[:, index].sum() + self.gap * (len(extents) - 1)) / 2
        offsets = []
        for (low, high), size in zip(extents, sizes, strict=True):
            offset = self._cross(low, high, room, -room / 2)
            offset[index] = cursor - low[index]
            cursor += size[index] + self.gap
            offsets.append(_translation(offset))
        return offsets


class Grid3D(Layout3D):
    """Children in rows of *columns* cells on a plane, *gap* apart and centered on the origin.

    The 3D :class:`~vecscript.Grid`: each column is as wide as its widest child and each row as deep as its
    deepest, and children fill the rows in order.

    Parameters
    ----------
    *children : Node
        The nodes, row by row.
    columns : int
        Cells in a row.
    gap : float or (float, float), optional
        Space between neighboring cells, in world units; a pair sets the gap between columns, then between
        rows. Defaults to 0.
    plane : {"xz", "xy"}, optional
        ``"xz"`` lays the grid on the floor with rows from back to front, ``"xy"`` stands it up facing the
        front with rows from top to bottom, like a page. Defaults to ``"xz"``.
    align : {"start", "center", "end"}, optional
        Where each child sits in its cell, and how children line up off the plane; in an ``"xy"`` grid
        ``"start"`` is the top, as on a page. Defaults to ``"center"``.
    name : str, optional
        A name to find the grid by. Defaults to None.
    visible : bool, optional
        Whether the grid's nodes are drawn. Defaults to True.

    Raises
    ------
    ValueError
        If *columns* is below 1, or *plane* or *align* is not one of the names above.

    See Also
    --------
    Stack3D : Children in one line.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> legs = scene3d.Grid3D(*(scene3d.box(0.1, 0.8, 0.1) for _ in range(4)), columns=2, gap=(1.8, 0.8))
    >>> [round(value, 6) for value in legs.bbox.high]
    [1.0, 0.4, 0.5]
    """

    gap: LengthField[float | tuple[float, float], LengthLike | tuple[LengthLike, LengthLike]] = LengthField("gap")
    """The space between columns and rows (one number, or a pair: across, then down), in the layout's unit."""
    _settings = ("align", "columns", "gap", "plane")

    def __init__(self, *children: Node, columns: int, gap: LengthLike | tuple[LengthLike, LengthLike] = 0.0,
                 plane: Literal["xz", "xy"] = GRID_PLANE, align: Align = LAYOUT_ALIGN, name: str | None = None,
                 visible: bool = True) -> None:
        self.columns = columns
        self.gap = gap
        self.plane = plane
        super().__init__(*children, align=align, name=name, visible=visible)

    @property
    def columns(self) -> int:
        """Cells in a row.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Grid3D(columns=3).columns
        3
        """
        return self._columns

    @columns.setter
    def columns(self, value: int) -> None:
        if int(value) != value or value < 1:
            raise ValueError(f"a grid needs a whole number of columns from 1 up, got {value!r}")
        self._columns = int(value)

    @property
    def plane(self) -> Literal["xz", "xy"]:
        """The plane the grid fills: ``"xz"`` (the floor) or ``"xy"`` (facing the front).

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Grid3D(columns=2, plane="xy").plane
        'xy'
        """
        return self._plane

    @plane.setter
    def plane(self, value: Literal["xz", "xy"]) -> None:
        self._plane: Literal["xz", "xy"] = _choice(value, GRID_PLANES, "plane")  # type: ignore[assignment]

    def arrange(self, extents: list[tuple[np.ndarray, np.ndarray]]) -> list[np.ndarray]:
        """The offset of each child: into its cell, aligned there and off the plane.

        Parameters
        ----------
        extents : list of (ndarray, ndarray)
            The lowest and highest corner of each child, in the grid's frame.

        Returns
        -------
        list of ndarray
            One ``(4, 4)`` matrix per child.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript import scene3d
        >>> cube = (np.full(3, -0.5), np.full(3, 0.5))
        >>> [m[2, 3].item() for m in scene3d.Grid3D(columns=1, gap=1).arrange([cube, cube])]
        [-1.0, 1.0]
        """
        if not extents:
            return []
        across, down = AXES.index(self.plane[0]), AXES.index(self.plane[1])
        flip = -1.0 if self.plane == "xy" else 1.0
        column_gap, row_gap = self.gap if isinstance(self.gap, tuple) else (self.gap, self.gap)
        sizes = np.array([high - low for low, high in extents])
        count = math.ceil(len(extents) / self.columns)
        widths = np.zeros(self.columns)
        depths = np.zeros(count)
        for number, size in enumerate(sizes):
            row, column = divmod(number, self.columns)
            widths[column] = max(widths[column], size[across])
            depths[row] = max(depths[row], size[down])
        lefts = np.concatenate(([0.0], np.cumsum(widths + column_gap)[:-1]))
        lefts -= (widths.sum() + column_gap * (self.columns - 1)) / 2
        tops = np.concatenate(([0.0], np.cumsum(depths + row_gap)[:-1]))
        tops -= (depths.sum() + row_gap * (count - 1)) / 2
        room = sizes.max(axis=0)
        offsets = []
        for number, (low, high) in enumerate(extents):
            row, column = divmod(number, self.columns)
            start, cell = -room / 2, room.copy()
            start[across], cell[across] = lefts[column], widths[column]
            cell[down] = depths[row]
            start[down] = tops[row] if flip > 0 else -tops[row] - depths[row]
            offset = self._cross(low, high, cell, start)
            if flip < 0:
                share = ALIGN_SHARE[self.align_items]
                offset[down] = start[down] + (1 - share) * (cell[down] - (high[down] - low[down])) - low[down]
            offsets.append(_translation(offset))
        return offsets


class Arc3D(Layout3D):
    """Children along an arc about an axis through the origin, each turned to face out: a fan, or a circle.

    The arc is centered on the axis's reference direction (the front, +z, for ``axis="y"``; the top, +y,
    for ``"z"`` and ``"x"``) and children follow it in order, left to right (back to front for ``"x"``).
    Without *span* or *step*, neighbors keep *gap* between their bounds along the arc.

    Parameters
    ----------
    *children : Node
        The nodes, in order along the arc.
    radius : float, optional
        Distance from the axis to where the children sit, in world units. Defaults to 1.
    axis : {"x", "y", "z"}, optional
        The axis the arc turns about: ``"y"`` lays a ring on the floor, ``"z"`` fans cards held up facing the
        front. Defaults to ``"y"``.
    gap : float, optional
        Space between the bounds of neighbors along the arc, in world units. Defaults to 0.
    span : float, optional
        Degrees from the first child to the last, spread evenly; 360 or more spaces them evenly around a full
        circle, the first at the reference direction. Defaults to None (spaced by *gap*).
    step : float, optional
        Degrees between neighbors. Defaults to None (spaced by *gap*).
    face : bool, optional
        Turn each child with the arc, so its front faces out; when False children only move. Defaults to True.
    align : {"start", "center", "end"}, optional
        Which part of each child sits on the radius: ``"start"`` its inner side, ``"end"`` its outer side.
        Defaults to ``"center"``.
    name : str, optional
        A name to find the arc by. Defaults to None.
    visible : bool, optional
        Whether the arc's nodes are drawn. Defaults to True.

    Raises
    ------
    ValueError
        If both *span* and *step* are given, *radius* is not above 0, or *axis* or *align* is not one of the
        names above.

    See Also
    --------
    Stack3D : Children in a straight line.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> ring = scene3d.Arc3D(*(scene3d.sphere(0.2) for _ in range(4)), radius=2, span=360)
    >>> [tuple(round(v, 6) + 0 for v in node.world_matrix.values[3:12:4]) for node in ring]
    [(0.0, 0.0, 2.0), (2.0, 0.0, 0.0), (0.0, 0.0, -2.0), (-2.0, 0.0, 0.0)]
    >>> fan = scene3d.Arc3D(*(scene3d.plane(0.6, 0.9) for _ in range(3)), axis="z", radius=1.5, step=10)
    >>> round(fan.children[2].world_matrix.values[3], 3)
    0.26
    """

    gap: LengthField[float, LengthLike] = LengthField("gap")
    """The space along the arc between neighboring children, in the layout's unit."""
    radius: LengthField[float, LengthLike] = LengthField("radius")
    """The distance from the arc's center to each child's middle, in the layout's unit."""
    _settings = ("align", "axis", "face", "gap", "radius", "span", "step")
    _frames: ClassVar[dict[str, tuple[int, int, float]]] = {"y": (2, 0, 1.0), "z": (1, 0, -1.0), "x": (1, 2, 1.0)}
    """For each axis: the radial axis, the tangent axis and the turn direction that moves along +tangent."""

    def __init__(self, *children: Node, radius: LengthLike = ARC_RADIUS, axis: Axis = ARC_AXIS, gap: LengthLike = 0.0,
                 span: float | None = None, step: float | None = None, face: bool = True,
                 align: Align = LAYOUT_ALIGN, name: str | None = None, visible: bool = True) -> None:
        if span is not None and step is not None:
            raise ValueError("give an arc a span or a step, not both")
        self.radius = radius
        if self.radius <= 0:
            raise ValueError(f"an arc's radius must be above 0, got {radius!r}")
        self.axis = axis
        self.gap = gap
        self.span = span
        self.step = step
        self.face = face
        super().__init__(*children, align=align, name=name, visible=visible)

    @property
    def axis(self) -> Axis:
        """The axis the arc turns about: ``"x"``, ``"y"`` or ``"z"``.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Arc3D(axis="z").axis
        'z'
        """
        return self._axis

    @axis.setter
    def axis(self, value: Axis) -> None:
        self._axis: Axis = _choice(value, AXES, "axis")  # type: ignore[assignment]

    def angles(self, extents: list[tuple[np.ndarray, np.ndarray]]) -> list[float]:
        """The angle of each child from the reference direction, in degrees, before the turn direction.

        Parameters
        ----------
        extents : list of (ndarray, ndarray)
            The lowest and highest corner of each child, in the arc's frame.

        Returns
        -------
        list of float
            One angle per child, increasing along the arc.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript import scene3d
        >>> cube = (np.full(3, -0.5), np.full(3, 0.5))
        >>> scene3d.Arc3D(span=90).angles([cube, cube, cube])
        [-45.0, 0.0, 45.0]
        """
        count = len(extents)
        if self.step is not None:
            return [(number - (count - 1) / 2) * self.step for number in range(count)]
        if self.span is not None:
            if self.span >= FULL_TURN:
                return [number * FULL_TURN / count for number in range(count)]
            return [0.0] * count if count == 1 else [-self.span / 2 + number * self.span / (count - 1)
                                                     for number in range(count)]
        tangent = self._frames[self.axis][1]
        widths = [float(high[tangent] - low[tangent]) for low, high in extents]
        turns = [0.0]
        for left, right in zip(widths, widths[1:], strict=False):
            turns.append(turns[-1] + math.degrees((left / 2 + self.gap + right / 2) / self.radius))
        middle = turns[-1] / 2
        return [turn - middle for turn in turns]

    def arrange(self, extents: list[tuple[np.ndarray, np.ndarray]]) -> list[np.ndarray]:
        """The offset of each child: onto the radius, then turned (or moved) to its angle.

        Parameters
        ----------
        extents : list of (ndarray, ndarray)
            The lowest and highest corner of each child, in the arc's frame.

        Returns
        -------
        list of ndarray
            One ``(4, 4)`` matrix per child.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript import scene3d
        >>> cube = (np.full(3, -0.5), np.full(3, 0.5))
        >>> scene3d.Arc3D(radius=3).arrange([cube])[0][2, 3].item()
        3.0
        """
        radial, tangent, sign = self._frames[self.axis]
        index = AXES.index(self.axis)
        share = ALIGN_SHARE[self.align_items]
        offsets = []
        for (low, high), angle in zip(extents, self.angles(extents), strict=True):
            middle = (low + high) / 2
            anchor = middle.copy()
            anchor[radial] = low[radial] + share * (high[radial] - low[radial])
            target = np.zeros(3)
            target[radial] = self.radius
            turn = np.eye(4)
            turn[:3, :3] = _rotation(index, math.radians(sign * angle))
            if self.face:
                offsets.append(turn @ _translation(target - anchor))
            else:
                offsets.append(_translation(turn[:3, :3] @ target - anchor))
        return offsets


def _rotation(axis: int, radians: float) -> np.ndarray:
    cos, sin = math.cos(radians), math.sin(radians)
    first, second = (axis + 1) % 3, (axis + 2) % 3
    matrix = np.eye(3)
    matrix[first, first] = matrix[second, second] = cos
    matrix[second, first], matrix[first, second] = sin, -sin
    return matrix


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
