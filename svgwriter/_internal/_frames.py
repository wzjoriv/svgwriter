"""
Coordinate spaces: points and edges read from an element remember whose user space they are in.

A *space* is an element whose user space (the coordinates its children are written in) a value is
measured in: ``a.center`` is in ``a.parent``'s space. Assigning such a value to another element's
placement attribute converts it into that element's parent space, so ``b.center = a.center`` lines up
on the page across transforms, groups and nested ``<svg>`` viewports. Plain tuples and numbers carry
no space and keep meaning "the parent space of whatever they are assigned to".
"""

from __future__ import annotations

import functools
import weakref
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..model.elements.core import Element
    from ..model.transform.matrix import Matrix, Point

__all__ = ["PENDING_SPACE", "SpacedFloat", "has_space", "into_own", "mark_space", "spaced_box", "spaced_box_type", "take_points", "common_space", "convert", "convert_edge",
           "settle_space", "space_matrix", "space_of", "spaced", "spaced_edge", "spaced_point_type", "top_space"]

PENDING_SPACE = "_pending_space"
"""Key in an element's ``__dict__``: the space of point arguments given before it had a parent."""


def space_of(value: object) -> Element | None:
    """The element whose user space *value* is in, or None for plain values (and dropped spaces).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._frames import space_of
    >>> g = svg.Group()
    >>> r = g.add(svg.rect(4, 4))
    >>> space_of(r.center) is g, space_of((1, 2))
    (True, None)
    """
    ref = getattr(value, "_space", None)
    return ref() if ref is not None else None


def _join(*values: object) -> Any:
    """The shared space reference of *values* (plain ones do not count); None when two spaces differ."""
    found = None
    for value in values:
        ref = getattr(value, "_space", None)
        if ref is None:
            continue
        if found is not None and ref is not found and ref() is not found():
            return None
        found = ref
    return found


@functools.cache
def spaced_point_type() -> type:
    """The :class:`~svgwriter.Point` subclass that remembers a space (made on first use, so this module loads
    without the model)."""
    from ..model.transform.matrix import Point

    class SpacedPoint(Point):
        """A :class:`~svgwriter.Point` that remembers the user space it was read in; prints and compares as a Point.

        Arithmetic keeps the space, so ``a.center + (0, 8)`` still converts on assignment; mixing points of
        two different spaces gives a plain point. Lengths added to it count in the space's user units, so
        on a millimeter page ``a.center + (mm(1), mm(1))`` moves one unit.
        """

        _space: Any

        def __repr__(self) -> str:
            return f"Point(x={self.x!r}, y={self.y!r})"

        def __reduce__(self) -> Any:
            return Point, (self.x, self.y)

        def __add__(self, other: object) -> Point:  # type: ignore[override]
            return _carry(_rewrap(Point.__add__(self, _in_space(other, self)), self, other), self, other, 1.0)

        def __radd__(self, other: object) -> Point:
            return _carry(_rewrap(Point.__add__(self, _in_space(other, self)), self, other), self, other, 1.0)

        def __sub__(self, other: object) -> Point:
            return _carry(_rewrap(Point.__sub__(self, _in_space(other, self)), self, other), self, other, -1.0)

        def __rsub__(self, other: object) -> Point:
            return _rewrap(Point.__rsub__(self, _in_space(other, self)), self, other)

        def __mul__(self, other: object) -> Point:  # type: ignore[override]
            return _rewrap(Point.__mul__(self, other), self, other)

        def __rmul__(self, other: object) -> Point:  # type: ignore[override]
            return _rewrap(Point.__mul__(self, other), self, other)

        def __truediv__(self, other: object) -> Point:
            return _rewrap(Point.__truediv__(self, other), self, other)

        def __neg__(self) -> Point:
            return _rewrap(Point.__neg__(self), self)

    return SpacedPoint


class SpacedFloat(float):
    """An edge coordinate (``a.bottom``) that remembers its user space and axis; a float everywhere else.

    ``+`` and ``-`` with plain numbers keep the space (``label.top = card.bottom + 8``); other arithmetic
    gives a plain float.
    """

    _space: Any
    _axis: int

    def __add__(self, other: object) -> float:  # type: ignore[override]
        return _rewrap_edge(float.__add__(self, other), self, other)  # type: ignore[operator]

    def __radd__(self, other: object) -> float:  # type: ignore[override]
        return _rewrap_edge(float.__radd__(self, other), self, other)  # type: ignore[operator]

    def __sub__(self, other: object) -> float:  # type: ignore[override]
        return _rewrap_edge(float.__sub__(self, other), self, other)  # type: ignore[operator]

    def __rsub__(self, other: object) -> float:  # type: ignore[override]
        return _rewrap_edge(float.__rsub__(self, other), self, other)  # type: ignore[operator]

    def __reduce__(self) -> Any:
        return float, (float(self),)


def _in_space(other: object, point: Any) -> object:
    """*other* with its lengths turned into the user units of *point*'s space (a millimeter page counts mm)."""
    from ..model.units.lengths import Length

    items = other if isinstance(other, (tuple, list)) else (other,)
    if not any(isinstance(item, Length) for item in items):
        return other
    from ._page import page_unit

    space = space_of(point)
    unit = page_unit(space) if space is not None else None
    scale = 1.0 if unit is None else unit[1] / Length(1, unit[0]).to_user_units()
    converted = tuple(float(item) * scale if isinstance(item, Length) else item for item in items)
    return converted if isinstance(other, (tuple, list)) else converted[0]


def _carry(result: Any, point: Any, other: object, sign: float) -> Any:
    """*result* still knowing the element and name *point* was read from, offset by the plain pair *other*."""
    origin = point.__dict__.get("_origin")
    if origin is None or not hasattr(result, "_space") or getattr(other, "_space", None) is not None:
        return result
    try:
        dx, dy = (float(part) for part in other)  # type: ignore[attr-defined]
    except (TypeError, ValueError):
        return result
    result._origin = (origin[0], origin[1], origin[2] + sign * dx, origin[3] + sign * dy)
    return result


def _rewrap(result: Any, *operands: object) -> Any:
    if result is NotImplemented:
        return result
    ref = _join(*operands)
    if ref is None:
        return result
    point = spaced_point_type()(result.x, result.y)
    point._space = ref
    return point


def _rewrap_edge(result: Any, edge: SpacedFloat, other: object) -> Any:
    if result is NotImplemented or isinstance(other, SpacedFloat) and _join(edge, other) is None:
        return result
    if not isinstance(other, (int, float)) or isinstance(other, bool):
        return result
    value = SpacedFloat(result)
    value._space, value._axis = edge._space, edge._axis
    return value


def spaced(point: Point, space: Element | None) -> Point:
    """*point* marked as being in *space*'s user space; *point* itself when *space* is None."""
    if space is None:
        return point
    marked = spaced_point_type()(point.x, point.y)
    marked._space = weakref.ref(space)
    return marked


def spaced_edge(value: float, space: Element | None, axis: int) -> float:
    """The edge coordinate *value* on *axis* (0 for x) marked as being in *space*; plain when *space* is None."""
    if space is None:
        return value
    marked = SpacedFloat(value)
    marked._space, marked._axis = weakref.ref(space), axis
    return marked


@functools.cache
def spaced_box_type() -> type:
    """The :class:`~svgwriter.BBox` subclass whose edges and points remember the space it was measured in."""
    from ..model.pathdata.data import BBox

    class SpacedBox(BBox):
        """A box measured in an element's parent space; its points and edges carry that space."""

        _space: Any

        def __repr__(self) -> str:
            if self._empty:
                return f"BBox.empty_at({self.x!r}, {self.y!r})"
            return f"BBox(x={self.x!r}, y={self.y!r}, width={self.width!r}, height={self.height!r})"

        def __reduce__(self) -> Any:
            if self._empty:
                return BBox.empty_at, (self.x, self.y)
            return BBox, tuple(self)

        def point(self, name: str) -> Point:
            return _rewrap(BBox.point(self, name), self)  # type: ignore[no-any-return]

        @property
        def center(self) -> Point:
            return _rewrap(BBox.center.fget(self), self)  # type: ignore[attr-defined, no-any-return]

        @property
        def left(self) -> float:
            return _edge(self.x, self, 0)

        @property
        def right(self) -> float:
            return _edge(self.x + self.width, self, 0)

        @property
        def top(self) -> float:
            return _edge(self.y, self, 1)

        @property
        def bottom(self) -> float:
            return _edge(self.y + self.height, self, 1)

    return SpacedBox


def _edge(value: float, box: Any, axis: int) -> float:
    if getattr(box, "_space", None) is None:  # a box derived from a spaced one (``_replace``) has none
        return value
    marked = SpacedFloat(value)
    marked._space, marked._axis = box._space, axis
    return marked


def spaced_box(box: Any, space: Element | None) -> Any:
    """*box* marked as measured in *space*; *box* itself when either is None."""
    if box is None or space is None:
        return box
    marked = spaced_box_type()(*box)
    marked._space = weakref.ref(space)
    if box.empty:
        marked._empty = True
    return marked


def space_matrix(element: Element) -> Matrix:
    """The matrix from *element*'s user space (where its children are drawn) to the page.

    The page is the user space of the outermost element: the document root, whose ``viewBox`` units are
    the page units. Every transform on the way is applied, and each nested ``<svg>`` adds its viewport
    placement and ``viewBox`` fit, as the renderer draws them.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._frames import space_matrix
    >>> doc = svg.Document(100, 100)
    >>> g = doc.add(svg.Group()).translate(10, 0).scale(2)
    >>> space_matrix(g).map(1, 1)
    Point(x=12.0, y=2.0)
    """
    from ..model.elements import Transformable
    from ..model.transform.matrix import IDENTITY
    from ._render._viewports import viewport_matrix

    matrix = IDENTITY
    node: Element | None = element
    while node is not None and node.parent is not None:
        if node.tag == "svg":
            matrix = viewport_matrix(node) @ matrix
        if isinstance(node, Transformable):
            matrix = node.matrix @ matrix
        node = node.parent
    return matrix


def top_space(element: Element) -> Element:
    """The outermost ancestor of *element* (itself when it has no parent), whose user space is the page."""
    while element.parent is not None:
        element = element.parent
    return element


def _between(source: Element, target: Element) -> Matrix | None:
    """The matrix from *source*'s user space to *target*'s; None when they are not in one tree."""
    if top_space(source) is not top_space(target):
        return None
    return space_matrix(target).inverse() @ space_matrix(source)


def convert(point: Any, target: Element | None) -> Any:
    """*point* in *target*'s user space when it remembers another space in the same tree; as given otherwise."""
    ref = getattr(point, "_space", None)
    if ref is None or target is None or isinstance(point, float):
        return point
    source = ref()
    if source is None or source is target:
        return point
    matrix = _between(source, target)
    return point if matrix is None else matrix.map(point.x, point.y)


def convert_edge(value: Any, target: Element | None, through: Point) -> Any:
    """The edge *value* in *target*'s user space, read along the line through *through* (a target-space point).

    Exact when the two spaces are not rotated or skewed relative to each other; otherwise the edge line is
    crossed at *through*.
    """
    ref = getattr(value, "_space", None)
    if ref is None or target is None:
        return value
    source = ref()
    if source is None or source is target:
        return value
    to_source = _between(target, source)
    if to_source is None:
        return value
    seen = list(to_source.map(through.x, through.y))
    seen[value._axis] = float(value)
    return to_source.inverse().map(*seen)[value._axis]


def common_space(values: list[Any]) -> tuple[list[Any], Element | None]:
    """*values* with their spaced points in one shared space, and that space (None when none is spaced).

    Points of one space stay as they are; points of different spaces of one tree move to the page (the
    tree's outermost element). Plain values are left alone and stay in whatever space the result is used.
    """
    spaces = [s for s in (space_of(v) for v in values) if s is not None]
    if not spaces:
        return values, None
    first = spaces[0]
    if all(s is first for s in spaces):
        return values, first
    top = top_space(first)
    if any(top_space(s) is not top for s in spaces):
        return values, None
    return [convert(v, top) for v in values], top


def has_space(values: Any) -> bool:
    """Whether any of *values* is a point read from an element (so it remembers a space)."""
    return any(getattr(v, "_space", None) is not None and not isinstance(v, float) for v in values)


def take_points(element: Element, values: list[Any]) -> list[Any]:
    """*values* (point arguments of *element*'s geometry) brought into one space *element* can use.

    An element with a parent gets them in its own coordinates at once. An element without one keeps
    them in one shared space, remembered on the element; when it joins a parent, :func:`settle_space`
    maps its point geometry from that space into its own. Values without a space are returned as they
    are, at the cost of one attribute check each.
    """
    if not has_space(values):
        return values
    if element.__dict__.get("parent") is not None:  # read raw: constructors call this before Element.__init__
        return [into_own(v, element) for v in values]
    ref = element.__dict__.get(PENDING_SPACE)
    pending = ref() if ref is not None else None
    if pending is not None:
        return [convert(v, pending) for v in values]
    values, space = common_space(values)
    if space is not None:
        element.__dict__[PENDING_SPACE] = weakref.ref(space)
    return values


def mark_space(element: Any, space: Element | None) -> None:
    """Remember that *element*'s point geometry was given in *space* (see :func:`settle_space`)."""
    fields = getattr(element, "__dict__", None)
    if space is not None and fields is not None and "children" in fields and fields.get("parent") is None:
        fields[PENDING_SPACE] = weakref.ref(space)


def into_own(point: Any, element: Element) -> Any:
    """*point* in *element*'s own coordinates (its geometry, before its transform)."""
    source = space_of(point)
    if source is None or source is element:
        return point
    from ..model.elements import Transformable

    if source is element.parent and (not isinstance(element, Transformable) or element.matrix.is_identity):
        return point
    return convert(point, element)


def settle_space(element: Element) -> None:
    """Map the point geometry of a freshly parented *element* from the space its arguments were read in."""
    ref = element.__dict__.pop(PENDING_SPACE, None)
    source = ref() if ref is not None else None
    if source is None:
        return
    from ..model.elements import Transformable

    if source is element.parent and (not isinstance(element, Transformable) or element.matrix.is_identity):
        return
    if source is element:
        return
    matrix = _between(source, element)
    if matrix is not None:
        element._map_points(matrix)  # type: ignore[attr-defined]
