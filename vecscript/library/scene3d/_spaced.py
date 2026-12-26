"""
3D values that remember their coordinate space: points, edges and boxes read from a node.

A *space* is the node whose coordinates a value is in: ``crate.bbox`` and ``crate.top`` are in
``crate.parent``'s, ``mesh.centroid`` in the mesh's own. Lengths added to such a value convert into that space's
unit (``crate.top + "1cm"`` is 10 in a world of millimetres), and assigning it to another node's point
(``lamp.bottom = crate.top``) brings it from that space into the other node's parent, across groups, turns and
units. Plain tuples and numbers carry no space and keep meaning "the parent's coordinates".
"""

from __future__ import annotations

import weakref
from typing import TYPE_CHECKING, Any

import numpy as np

from ._units import inside, world_length
from .bbox import BBox3D, Point3D

if TYPE_CHECKING:
    from .world import Node

__all__ = ["SpacedBBox3D", "SpacedEdge3D", "SpacedPoint3D", "convert", "convert_edge", "space_of", "spaced_box",
           "spaced_edge", "spaced_point"]


class SpacedPoint3D(Point3D):
    """A :class:`~vecscript.scene3d.Point3D` that remembers the node whose coordinates it is in; prints and
    compares as a Point3D.

    Arithmetic keeps the space, and lengths added to it convert into the space's unit; mixing points of two
    spaces gives a plain point.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> desk = scene3d.World(unit="mm")
    >>> crate = desk.add(scene3d.box(100, 50, 100))
    >>> crate.top_center + (0, "1cm", 0)
    Point3D(x=0.0, y=35.0, z=0.0)
    """

    _space: Any
    _empty: bool = False

    def __repr__(self) -> str:
        return f"Point3D(x={self.x!r}, y={self.y!r}, z={self.z!r})"

    def __reduce__(self) -> Any:
        return Point3D, (self.x, self.y, self.z)

    def __add__(self, other: object) -> Point3D:  # type: ignore[override]
        return _rewrap(_within(self, Point3D.__add__, other), self, other)

    __radd__ = __add__

    def __sub__(self, other: object) -> Point3D:
        return _rewrap(_within(self, Point3D.__sub__, other), self, other)

    def __rsub__(self, other: object) -> Point3D:
        return _rewrap(_within(self, Point3D.__rsub__, other), self, other)

    def __mul__(self, other: object) -> Point3D:  # type: ignore[override]
        return _rewrap(Point3D.__mul__(self, other), self, other)

    __rmul__ = __mul__

    def __truediv__(self, other: object) -> Point3D:
        return _rewrap(Point3D.__truediv__(self, other), self, other)

    def __neg__(self) -> Point3D:
        return _rewrap(Point3D.__neg__(self), self)


class SpacedEdge3D(float):
    """An edge coordinate (``crate.top``) that remembers its space and axis; a float everywhere else.

    ``+`` and ``-`` with numbers or lengths keep the space, lengths converting into its unit
    (``lamp.bottom = crate.top + "4mm"``); other arithmetic gives a plain float.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> desk = scene3d.World(unit="cm")
    >>> crate = desk.add(scene3d.box(10, 4, 10))
    >>> crate.top + "5mm"
    2.5
    """

    _space: Any
    _axis: int

    def __add__(self, other: object) -> float:  # type: ignore[override]
        return _edge_math(self, other, 1.0, False)

    def __radd__(self, other: object) -> float:  # type: ignore[override]
        return _edge_math(self, other, 1.0, False)

    def __sub__(self, other: object) -> float:  # type: ignore[override]
        return _edge_math(self, other, -1.0, False)

    def __rsub__(self, other: object) -> float:  # type: ignore[override]
        return _edge_math(self, other, -1.0, True)

    def __reduce__(self) -> Any:
        return float, (float(self),)


class SpacedBBox3D(BBox3D):
    """A box measured in a node's coordinates; its points and edges carry that space.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> world = scene3d.World()
    >>> crate = world.add(scene3d.box(2, 1, 1))
    >>> crate.bbox.top_center
    Point3D(x=0.0, y=0.5, z=0.0)
    """

    _space: Any

    def __repr__(self) -> str:
        if self.empty:
            return f"BBox3D.empty_at({self.x!r}, {self.y!r}, {self.z!r})"
        return BBox3D.__repr__(self).replace(type(self).__name__, "BBox3D", 1)

    def __reduce__(self) -> Any:
        if self.empty:
            return BBox3D.empty_at, (self.x, self.y, self.z)
        return BBox3D, tuple(self)

    def _replace(self, **fields: float) -> BBox3D:
        return BBox3D(*self)._replace(**fields)

    def point(self, *where: str | float) -> Point3D:  # type: ignore[override]
        return _rewrap(BBox3D.point(self, *where), self)  # type: ignore[call-overload]

    @property
    def low(self) -> Point3D:
        return _rewrap(BBox3D.low.fget(self), self)  # type: ignore[attr-defined]

    @property
    def high(self) -> Point3D:
        return _rewrap(BBox3D.high.fget(self), self)  # type: ignore[attr-defined]

    @property
    def left(self) -> float:
        return _marked_edge(self.x, self, 0)

    @property
    def right(self) -> float:
        return _marked_edge(self.x + self.width, self, 0)

    @property
    def bottom(self) -> float:
        return _marked_edge(self.y, self, 1)

    @property
    def top(self) -> float:
        return _marked_edge(self.y + self.height, self, 1)

    @property
    def back(self) -> float:
        return _marked_edge(self.z, self, 2)

    @property
    def front(self) -> float:
        return _marked_edge(self.z + self.depth, self, 2)


def space_of(value: object) -> Node | None:
    """The node whose coordinates *value* is in, or None for plain values.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._spaced import space_of
    >>> world = scene3d.World()
    >>> crate = world.add(scene3d.box())
    >>> space_of(crate.center) is world, space_of((0, 1, 0))
    (True, None)
    """
    ref = getattr(value, "_space", None)
    return ref() if ref is not None else None


def spaced_point(point: Point3D, space: Node | None) -> Point3D:
    """*point* marked as in *space*'s coordinates; a plain Point3D when *space* is None."""
    if space is None:
        return Point3D(*point)
    marked = SpacedPoint3D(*point)
    marked._space = weakref.ref(space)
    return marked


def spaced_edge(value: float, space: Node | None, axis: int) -> float:
    """The coordinate *value* on *axis* (0 for x) marked as in *space*; a plain float when *space* is None."""
    if space is None:
        return float(value)
    marked = SpacedEdge3D(value)
    marked._space, marked._axis = weakref.ref(space), axis
    return marked


def spaced_box(box: BBox3D, space: Node | None) -> BBox3D:
    """*box* marked as measured in *space*; *box* itself when *space* is None."""
    if space is None:
        return box
    marked = SpacedBBox3D(*box)
    marked._space = weakref.ref(space)
    if box.empty:
        marked._empty = True
    return marked


def convert(point: object, into_space: Node | None) -> np.ndarray:
    """*point* in the coordinates of *into_space* (a node's parent), from the space it was read in.

    A plain point, or one read in *into_space* itself, is read as is (lengths in *into_space*'s unit).

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._spaced import convert
    >>> world = scene3d.World()
    >>> shelf = world.add(scene3d.Group3D()).translate(0, 2, 0)
    >>> crate = world.add(scene3d.box())
    >>> convert(crate.top_center, shelf).tolist()
    [0.0, -1.5, 0.0]
    """
    from ._math import as_point_3d

    source = space_of(point)
    if source is None or source is into_space:
        if into_space is None:
            return as_point_3d(point, "point")  # type: ignore[arg-type]
        with inside(into_space):
            return as_point_3d(point, "point")  # type: ignore[arg-type]
    world = _to_world(source) @ np.append(np.asarray(point, dtype=float), 1.0)
    if into_space is None:
        return world[:3] / world[3]
    local = np.linalg.inv(_to_world(into_space)) @ world
    return local[:3] / local[3]


def convert_edge(value: object, axis: int, into_space: Node | None, near: np.ndarray) -> float:
    """The edge coordinate *value* on *axis* in *into_space*'s coordinates; *near* (a point there) fills the other
    two axes when the value comes from another space.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._spaced import convert_edge
    >>> world = scene3d.World()
    >>> shelf = world.add(scene3d.Group3D()).translate(0, 2, 0)
    >>> crate = world.add(scene3d.box())
    >>> convert_edge(crate.top, 1, shelf, np.zeros(3))
    -1.5
    """
    source = space_of(value)
    if source is None or source is into_space:
        if into_space is None:
            return world_length(value, "edge")  # type: ignore[arg-type]
        with inside(into_space):
            return world_length(value, "edge")  # type: ignore[arg-type]
    there = convert(spaced_point(Point3D(*near.tolist()), into_space), source)
    there[axis] = float(value)  # type: ignore[arg-type]
    return float(convert(spaced_point(Point3D(*there.tolist()), source), into_space)[axis])


def _to_world(space: Node) -> np.ndarray:
    return np.asarray(space.world_matrix, dtype=float)


def _within(point: SpacedPoint3D, operation: Any, other: object) -> Any:
    space = space_of(point)
    if space is None:
        return operation(point, other)
    with inside(space):
        return operation(point, other)


def _join(*values: object) -> Any:
    found = None
    for value in values:
        ref = getattr(value, "_space", None)
        if ref is None:
            continue
        if found is not None and ref() is not found():
            return None
        found = ref
    return found


def _rewrap(result: Any, *operands: object) -> Any:
    if result is NotImplemented:
        return result
    ref = _join(*operands)
    if ref is None:
        return Point3D(*result)
    marked = SpacedPoint3D(*result)
    marked._space = ref
    return marked


def _marked_edge(value: float, box: Any, axis: int) -> float:
    ref = getattr(box, "_space", None)
    if ref is None:
        return value
    marked = SpacedEdge3D(value)
    marked._space, marked._axis = ref, axis
    return marked


def _edge_math(edge: SpacedEdge3D, other: object, sign: float, reflected: bool) -> Any:
    if isinstance(other, SpacedEdge3D) and _join(edge, other) is None:
        return float(edge) + sign * float(other) if not reflected else float(other) - float(edge)
    if isinstance(other, bool) or not isinstance(other, (int, float, str, np.number)) and not hasattr(other, "unit"):
        return NotImplemented
    space = space_of(edge)
    try:
        if space is None:
            amount = world_length(other, "offset")  # type: ignore[arg-type]
        else:
            with inside(space):
                amount = world_length(other, "offset")  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return NotImplemented
    result = amount - float(edge) if reflected else float(edge) + sign * amount
    marked = SpacedEdge3D(result)
    marked._space, marked._axis = edge._space, edge._axis
    return marked


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
