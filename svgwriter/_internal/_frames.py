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

__all__ = ["PENDING_SPACE", "SpacedFloat", "adopt_space", "common_space", "convert", "convert_edge",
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
        two different spaces gives a plain point.
        """

        _space: Any

        def __repr__(self) -> str:
            return f"Point(x={self.x!r}, y={self.y!r})"

        def __reduce__(self) -> Any:
            return Point, (self.x, self.y)

        def __add__(self, other: object) -> Point:  # type: ignore[override]
            return _rewrap(Point.__add__(self, other), self, other)

        def __radd__(self, other: object) -> Point:
            return _rewrap(Point.__add__(self, other), self, other)

        def __sub__(self, other: object) -> Point:
            return _rewrap(Point.__sub__(self, other), self, other)

        def __rsub__(self, other: object) -> Point:
            return _rewrap(Point.__rsub__(self, other), self, other)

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
    if ref is None or target is None:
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


def adopt_space(element: Element, values: list[Any]) -> list[Any]:
    """*values* (constructor arguments) with spaced points in one space, remembered on *element* for later.

    When the element joins a parent, :func:`settle_space` maps its point geometry from that space into
    the element's own.
    """
    values, space = common_space(values)
    if space is not None:
        element.__dict__[PENDING_SPACE] = weakref.ref(space)
    return values


def settle_space(element: Element) -> None:
    """Map the point geometry of a freshly parented *element* from the space its arguments were read in."""
    ref = element.__dict__.pop(PENDING_SPACE, None)
    source = ref() if ref is not None else None
    if source is None:
        return
    from ..model.elements import Transformable

    if source is element.parent and (not isinstance(element, Transformable) or element.matrix.is_identity):
        return
    matrix = _between(source, element)
    if matrix is not None:
        element._map_points(matrix)  # type: ignore[attr-defined]
