"""
Placement for transformable elements: anchors, ``place``, ``align`` and ``bbox``.
"""

from __future__ import annotations

import weakref
from typing import TYPE_CHECKING, Any, ClassVar, overload

from ...._internal._boxes import cached_box
from ...._internal._constants import MATRIX_3D
from ...._internal._follow import follow_one
from ...._internal._frames import convert, convert_edge, space_of, spaced, spaced_box
from ...._internal._page import split_length
from ...._internal._points import is_point
from ...._internal._tree import settle_parent
from ..._box_points import BoxPoints
from ...attributes.viewbox import ViewBox
from ...pathdata.data import BBox, point_name
from ...transform.matrix import Point
from ...units.lengths import Length
from ._constants import BASELINE, BASELINE_POINTS, ORIGIN
from ._points import Points

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ....document import Document
    from ....types import LengthLike, Pivot, PointLike
    from ...transform.matrix import Matrix
    from ..core import Element

__all__ = ["Placement"]


def _target_point(target: Any, name: str) -> Point:
    """The named point of an element's bounds, a box or a document's page, or a plain point as given."""
    if _is_document(target):
        target = _area(target)
    if isinstance(target, BoxPoints):
        return target.point(name)
    if isinstance(target, Points):
        return target._named_point(name)
    try:
        x, y = target
        return Point(float(x), float(y))
    except (TypeError, ValueError):
        raise TypeError(f"align() takes an element, a document, a BBox or an (x, y) point, not "
                        f"{type(target).__name__}") from None


if TYPE_CHECKING:
    from ..core import Element as _Host
else:
    _Host = object


class Placement(Points, _Host):
    """Anchors, placing and aligning; mixed into :class:`~svgwriter.model.elements.Transformable`."""

    __slots__ = ()

    point_attributes: ClassVar[tuple[tuple[str, str], ...]] = ()
    """The ``(x, y)`` attribute pairs of the geometry given as points (``x1, y1`` of a line), mapped when a
    shape made from another element's points joins a parent in a different coordinate space."""

    if TYPE_CHECKING:
        @property
        def matrix(self) -> Matrix: ...
        @property
        def local_bbox(self) -> BBox: ...

    @property
    def anchor(self) -> Point:
        """Pivot in local coordinates; the bounding-box center unless set.

        Assign a point, or a name read on the element's own box each time,
        so it follows edits: ``"center"``, ``"top"``, ``"bottom"``,
        ``"left"``, ``"right"``, ``"top_left"``, ``"top_right"``,
        ``"bottom_left"``, ``"bottom_right"`` (and the other
        :meth:`BBox.point` names), ``"origin"`` for local ``(0, 0)``, or,
        on text, ``"baseline"`` for the start of its first baseline.
        Assign ``None`` to go back to the center. The same names work as
        ``about=`` in every transform method and animation preset. On text
        the box is that of the characters shown, so the layer of an isolated
        range (``text[a:b].isolate()``) turns about its own characters.

        Raises
        ------
        ValueError
            On assigning an unknown name; the message lists the valid ones.

        Examples
        --------
        >>> import svgwriter as svg
        >>> r = svg.rect(0, 0, 10, 4)
        >>> r.anchor
        Point(x=5.0, y=2.0)
        >>> r.anchor = "bottom"
        >>> r.anchor
        Point(x=5.0, y=4.0)
        """
        if isinstance(self._anchor, str):
            return self._local_point(self._anchor)
        if self._anchor is not None:
            return Point(*self._anchor)
        box = self._pivot_box()
        return box.center if box is not None else Point(0.0, 0.0)

    @anchor.setter
    def anchor(self, value: Pivot | None) -> None:
        if isinstance(value, str):
            value = point_name(value)
            self._check_point_name(value)
            self._anchor = value
            return
        self._anchor = None if value is None else (float(value[0]), float(value[1]))

    def _point_names(self) -> tuple[str, ...]:
        names = (*BBox.point_names(), ORIGIN)
        return (*names, BASELINE, *BASELINE_POINTS) if self._has_baseline() else names

    def _has_baseline(self) -> bool:
        return type(self)._baseline_point is not Placement._baseline_point

    def _check_point_name(self, name: str) -> None:
        if point_name(name) not in self._point_names():
            raise ValueError(f"unknown pivot {name!r} for <{self.tag}>; choose one of "  # type: ignore[attr-defined]
                             f"{', '.join(self._point_names())}")

    def _baseline_point(self) -> Point | None:
        """Start of the first baseline in local coordinates; None for elements without text."""
        return None

    def _pivot_box(self) -> BBox | None:
        """The local box that named pivots and the default anchor are read on: the element's own box; None when empty."""
        box = self.local_bbox
        return None if box.empty else box

    def _local_point(self, name: str) -> Point:
        """A named pivot in local coordinates, read on the current local box."""
        name = point_name(name)
        self._check_point_name(name)
        if name == ORIGIN:
            return Point(0.0, 0.0)
        if name == BASELINE:
            return self._baseline_point()  # type: ignore[return-value]
        box = self._pivot_box()
        if box is None:
            from ._viewport import unsized_error

            raise unsized_error(self, f", so it has no {name!r} point")  # type: ignore[arg-type]
        if name in BASELINE_POINTS:
            return Point(box.x + BASELINE_POINTS[name] * box.width, self._baseline_point().y)  # type: ignore[union-attr]
        return box.point(name)

    @property
    def position(self) -> Point:
        """The anchor in parent coordinates; assign to move the element there.

        Examples
        --------
        >>> import svgwriter as svg
        >>> r = svg.rect(0, 0, 10, 10)
        >>> r.position = (20, 20)
        >>> r.position
        Point(x=20.0, y=20.0)
        """
        follow_one(self)  # type: ignore[arg-type]
        return spaced(self.matrix.map(*self.anchor), self.parent)

    @position.setter
    def position(self, value: PointLike) -> None:
        value = convert(value, self.parent)
        self._move_to((value[0], value[1]), self.matrix.map(*self.anchor))

    @overload
    def place(self, point: PointLike, /, *, at: str | None = None, keep: bool = False) -> Self: ...
    @overload
    def place(self, x: LengthLike, y: LengthLike, /, *, at: str | None = None, keep: bool = False) -> Self: ...
    def place(self, x: LengthLike | PointLike, y: LengthLike | None = None, /, *, at: str | None = None,
              keep: bool = False) -> Self:
        """Move the element so its anchor, or the named point of its bounds, lands on a point.

        Parameters
        ----------
        x, y : float, Length or point
            Target position in parent coordinates (lengths count as for
            :meth:`translate`), or one point in their place (``place(a.center)``). A point read from another element
            converts from that element's coordinate space, as the
            :attr:`position` and :attr:`center` setters do.
        at : str, optional
            A named point of the element (``"top_left"``, ``"center"``,
            ``"bottom"``, ...; see :meth:`BBox.point`). On a turned, skewed or
            mirrored element it is read on the element's own box and carried
            with it, as ``about=`` reads it: ``at="top_left"`` is the corner that
            was the top-left before the element turned. Defaults to None, which
            uses the anchor.
        keep : bool, optional
            Keep the element on the point when the element it was read from moves
            (``place(a.center_right + (10, 0), at="center_left", keep=True)``);
            the element moves again when the document is saved, rendered or the
            element measured. Placing it again without `keep` stops that.
            Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        ValueError
            If `at` is not a known point name.
        TypeError
            If `at` is given and the element's size is unknown, the target
            is not one point or two numbers, or `keep` is given a point not
            read from an element.
        FollowCycleError
            If `keep` makes elements follow each other in a loop.

        See Also
        --------
        align : Place relative to another element; its points are those of the upright :attr:`bbox`.

        Notes
        -----
        The element is measured now, with the theme in effect: text placed before it joins a document is measured
        with that theme's sizes and fonts, so it can end up off once the document's own theme applies. Place after
        adding it, or pass ``keep=True`` to place it again when the document is saved or measured.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(0, 0, 1).place(10, 20).position
        Point(x=10.0, y=20.0)
        >>> svg.rect(0, 0, 4, 2).place(10, 10, at="bottom_right").bbox
        BBox(x=6.0, y=8.0, width=4.0, height=2.0)
        >>> flag = svg.rect(0, 0, 40, 10).rotate(90).place(0, 0, at="top_left")
        >>> flag.matrix.map(0, 0), round(flag.bbox.left, 6), round(flag.bbox.bottom, 6)
        (Point(x=0.0, y=0.0), -10.0, 40.0)
        >>> doc = svg.Document(100, 100)
        >>> big = doc.add(svg.Group()).scale(2).add(svg.rect(5, 5))
        >>> dot = doc.add(svg.circle(1)).place(big.center)
        >>> dot.position
        Point(x=5.0, y=5.0)
        >>> tag = doc.rect(0, 0, 10, 4).place(big.center_right, at="center_left", keep=True)
        >>> _ = big.translate(5, 0)
        >>> tag.bbox.x
        20.0
        """
        if is_point(x):
            if y is not None:
                raise TypeError(f"place() takes one point or two numbers; got a point and {y!r}")
        elif y is None:
            raise TypeError(f"place() takes one point or two numbers; got only {x!r}")
        origin = getattr(x, "_origin", None) if keep else None
        if self._keep(keep, None if origin is None else ("place", *origin, at)):
            return self
        self._place_at(x, at, y)
        return self

    def _place_at(self, x: Any, at: str | None, y: Any = None) -> None:
        if is_point(x):
            if y is not None:
                raise TypeError(f"place() takes one point or two numbers; got a point and {y!r}")
            point = convert(x, self.parent)
            x, y = point[0], point[1]  # type: ignore[index]
        elif y is None:
            raise TypeError(f"place() takes one point or two numbers; got only {x!r}")
        if at is None:
            self.position = (x, y)  # type: ignore[assignment]
            return
        self._move_to((x, y), self._drawn_point(at))

    def _drawn_point(self, name: str) -> Point:
        """The named point in parent coordinates, read on the element's own box and carried by its transform.

        An upright element (no turn, skew or mirror) reads it on :attr:`bbox`, which is the same point.
        """
        m = self.matrix
        space = self.__dict__.get(MATRIX_3D)
        if (space is None or space.is_affine) and m.b == 0 and m.c == 0 and m.a > 0 and m.d > 0:
            return self._named_point(name)
        settle_parent(self)  # type: ignore[arg-type]
        follow_one(self)  # type: ignore[arg-type]
        local = self._local_point(name)
        return (space if space is not None and not space.is_affine else m).map(*local)  # type: ignore[no-any-return]

    def align(self, target: Element | Document | BBox | ViewBox | PointLike, at: str = "center", *,
              to: str | None = None, offset: PointLike = (0.0, 0.0), keep: bool = False) -> Self:
        """Move the element so its point *at* meets the point *to* of *target*.

        Parameters
        ----------
        target : Element, Document, BBox, ViewBox or (float, float)
            What to align with: an element's :attr:`bbox`, a document's page (its ``viewBox``, or its width
            and height), a box, or a point.
        at : str, optional
            Named point of this element's bounds. Defaults to ``"center"``.
        to : str, optional
            Named point of the target. Defaults to `at`, so ``a.align(b, "left")``
            lines up left edges and ``a.align(b, "top", to="bottom")`` stacks
            *a* under *b*.
        offset : (float, float), optional
            Extra shift after aligning, for gaps. Defaults to ``(0, 0)``.
        keep : bool, optional
            Keep the element aligned when `target` (an element) moves or
            resizes; it moves again when the document is saved, rendered or
            the element measured. Aligning or placing it again without `keep`
            stops that. Defaults to False.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        TypeError
            If either size is unknown, `target` is not an element, box or point,
            or `keep` is given something other than an element.
        FollowCycleError
            If `keep` makes elements follow each other in a loop.

        See Also
        --------
        place : Move to a coordinate.
        BBox.point : The point names.

        Notes
        -----
        The element is measured now, with the theme in effect: text placed before it joins a document is measured
        with that theme's sizes and fonts, so it can end up off once the document's own theme applies. Place after
        adding it, or pass ``keep=True`` to place it again when the document is saved or measured.

        Examples
        --------
        >>> import svgwriter as svg
        >>> base = svg.rect(0, 0, 40, 10)
        >>> label = svg.rect(0, 0, 10, 4).align(base, "top", to="bottom", offset=(0, 2))
        >>> label.bbox
        BBox(x=15.0, y=12.0, width=10.0, height=4.0)
        >>> doc = svg.Document(100, 100)
        >>> base, note = doc.add(base), doc.add(label.align(base, "top", to="bottom", keep=True))
        >>> _ = base.translate(0, 30)
        >>> note.bbox.y
        40.0
        >>> svg.rect(0, 0, 10, 10).align(doc, "center").bbox
        BBox(x=45.0, y=45.0, width=10.0, height=10.0)
        """
        held = (weakref.ref(target), at, to, offset) if keep and isinstance(target, Points) else None
        if self._keep(keep, None if held is None else ("align", *held)):
            return self
        self._align_to(target, at, to, offset)
        return self

    def _align_to(self, target: Any, at: str, to: str | None, offset: Any) -> Any:
        if _is_document(target):
            target = _area(target)
        if isinstance(target, (BoxPoints, Points)):
            goal = _target_point(target, to or at)
            if isinstance(target, Points) and target.parent is not self.parent:
                goal = convert(spaced(goal, target.parent), self.parent)
            gx, gy = target._page_shift() if isinstance(target, Placement) else (0.0, 0.0)  # type: ignore[attr-defined]
        else:
            _target_point(target, to or at)
            target = convert(target, self.parent)
            (x, gx), (y, gy) = split_length(target[0], self), split_length(target[1], self)  # type: ignore[index]
            goal = Point(x, y)
        (dx, late_x), (dy, late_y) = split_length(offset[0], self), split_length(offset[1], self)
        here = self.position if at is None else self._named_point(at)
        mx, my = self._page_shift()  # type: ignore[attr-defined]
        return self._shift_split((goal.x + dx - here.x, gx + late_x - mx),  # type: ignore[attr-defined, no-any-return]
                                 (goal.y + dy - here.y, gy + late_y - my))

    def _move_to(self, point: tuple[Any, Any], here: Point) -> Any:
        """Translate so *here* (a point of this element) lands on *point*, whose coordinates may be lengths."""
        (x, late_x), (y, late_y) = split_length(point[0], self), split_length(point[1], self)
        mx, my = self._page_shift()  # type: ignore[attr-defined]
        return self._shift_split((x - here.x, late_x - mx), (y - here.y, late_y - my))  # type: ignore[attr-defined]

    def _move_point(self, name: str, value: PointLike) -> None:
        value = convert(value, self.parent)
        self._move_to((value[0], value[1]), self._named_point(name))

    def _map_points(self, matrix: Matrix) -> None:
        """Map the :attr:`point_attributes` pairs by *matrix* (another space into this element's own)."""
        from ._viewport import user_units

        for x_name, y_name in self.point_attributes:
            x, y = getattr(self, x_name), getattr(self, y_name)
            if isinstance(x, (tuple, list)) or isinstance(y, (tuple, list)):
                continue  # per-character positions (text) stay as given
            x, y = matrix.map(user_units(x, self, "x"), user_units(y, self, "y"))
            self._assign(**{x_name: x, y_name: y})  # type: ignore[attr-defined]

    def _edge(self, side: str) -> float:
        box = self._named_point("top_left"), self._named_point("bottom_right")
        return {"left": box[0].x, "top": box[0].y, "right": box[1].x, "bottom": box[1].y}[side]

    def _move_edge(self, side: str, value: Any) -> None:
        if space_of(value) is not None:
            value = convert_edge(value, self.parent, self._named_point("center"))
        now, late = split_length(value, self)
        mx, my = self._page_shift()  # type: ignore[attr-defined]
        shift = (now - self._edge(side), late - (mx if side in ("left", "right") else my))
        self._shift_split(shift, (0.0, 0.0)) if side in ("left", "right") else self._shift_split((0.0, 0.0), shift)  # type: ignore[attr-defined]

    @property
    def page_matrix(self) -> Matrix:
        """The matrix from this element's own coordinates to the page.

        The page is the document's user space (its ``viewBox`` units): the
        element's :attr:`t` and every ancestor's transform are applied, and
        each nested ``<svg>`` adds its viewport placement and ``viewBox`` fit.
        An element outside a document maps to the space of its outermost
        ancestor.

        See Also
        --------
        to_page : Map a point to the page.
        from_page : Map a page point into this element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 200)
        >>> g = doc.add(svg.Group()).translate(50, 0).scale(2)
        >>> r = g.add(svg.rect(10, 10))
        >>> r.page_matrix.map(5, 5)
        Point(x=60.0, y=10.0)
        """
        from ...._internal._frames import space_matrix

        _settle_ancestors(self)
        return space_matrix(self)  # type: ignore[arg-type]

    def to_page(self, point: PointLike) -> Point:
        """Where *point* is on the page.

        A plain pair is read in this element's own coordinates (its
        geometry, before :attr:`t`). A point read from an element
        (``a.center``, ``a.top_left``) already knows its space and is
        converted from there, so ``a.to_page(a.center)`` is the page position
        of *a*'s center.

        Parameters
        ----------
        point : (float, float)
            The point to map.

        Returns
        -------
        Point
            Page coordinates. The point keeps its space, so assigning it to a
            placement attribute (``b.center = a.to_page(p)``) still lands on it.

        See Also
        --------
        from_page : The other way.
        page_matrix : The matrix behind both.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 200)
        >>> g = doc.add(svg.Group()).translate(50, 0).scale(2)
        >>> a = g.add(svg.rect(10, 10))
        >>> a.to_page(a.center), a.to_page((0, 0))
        (Point(x=60.0, y=10.0), Point(x=50.0, y=0.0))
        """
        from ...._internal._frames import convert, space_matrix, top_space

        top = top_space(self)  # type: ignore[arg-type]
        if space_of(point) is not None:
            return spaced(convert(point, top), top)  # type: ignore[no-any-return]
        _settle_ancestors(self)
        return spaced(space_matrix(self).map(float(point[0]), float(point[1])), top)  # type: ignore[arg-type]

    def from_page(self, point: PointLike) -> Point:
        """A page point in this element's own coordinates.

        The inverse of :meth:`to_page`: the result is in the coordinates the
        element's geometry is written in (before :attr:`t`). A point read from
        another element is converted from its own space instead of the page.

        Parameters
        ----------
        point : (float, float)
            The point to map.

        Returns
        -------
        Point
            Coordinates in this element's own space.

        Raises
        ------
        ValueError
            If a transform on the way is singular (scaled to zero).

        See Also
        --------
        to_page : The other way.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(200, 200)
        >>> g = doc.add(svg.Group()).translate(50, 0).scale(2)
        >>> g.from_page((60, 10))
        Point(x=5.0, y=5.0)
        >>> g.to_page(g.from_page((60, 10)))
        Point(x=60.0, y=10.0)
        """
        from ...._internal._frames import convert, space_matrix

        if space_of(point) is not None:
            return spaced(convert(point, self), self)  # type: ignore[arg-type, no-any-return]
        _settle_ancestors(self)
        return spaced(space_matrix(self).inverse().map(float(point[0]), float(point[1])), self)  # type: ignore[arg-type]

    def _named_point(self, name: str) -> Point:
        box = cached_box(self, "bbox", self._bbox)  # type: ignore[arg-type]  # unmarked: the hot path
        if box is None:
            from ._viewport import unsized_error

            raise unsized_error(self, f", so it has no {name!r} point")  # type: ignore[arg-type]
        if name in BASELINE_POINTS:
            return self._baseline_on(box, name)
        return box.point(name)  # type: ignore[no-any-return]

    def _baseline_on(self, box: BBox, name: str) -> Point:
        """The baseline point *name* in parent coordinates, across *box* (the element's :attr:`bbox`)."""
        if not self._has_baseline():
            raise ValueError(f"<{self.tag}> has no text, so it has no {name!r} point")  # type: ignore[attr-defined]
        y = self.matrix.map(*self._baseline_point()).y  # type: ignore[misc]
        return Point(box.x + BASELINE_POINTS[name] * box.width, y)

    @property
    def bbox(self) -> BBox:
        """Bounding box in parent coordinates (after :attr:`t`).

        Returns
        -------
        BBox
            The box enclosing the transformed local box; :attr:`BBox.empty` at the element's origin when
            it has no extent.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 2, 2).translate(5, 5).bbox
        BBox(x=5.0, y=5.0, width=2.0, height=2.0)
        >>> svg.group().translate(5, 5).bbox
        BBox.empty_at(5.0, 5.0)
        """
        box = cached_box(self, "bbox", self._bbox)
        return spaced_box(box if box is not None else self._empty_bbox(), self.parent)  # type: ignore[arg-type, no-any-return]

    def _bbox(self) -> BBox | None:
        """Compute :attr:`bbox`, None for no extent; elements measured differently override this."""
        settle_parent(self)  # type: ignore[arg-type]
        follow_one(self)  # type: ignore[arg-type]
        box = self.local_bbox
        if box.empty:
            return None
        corners = [(box.x, box.y), (box.x + box.width, box.y), (box.x, box.y + box.height),
                   (box.x + box.width, box.y + box.height)]
        space = self.__dict__.get(MATRIX_3D)
        # a projective map keeps convex shapes convex, so the projected corners enclose the projected element
        m = space if space is not None and not space.is_affine else self.matrix
        return BBox.from_points(m.map(*p) for p in corners)

    def _empty_bbox(self) -> BBox:
        """The empty box at the element's origin, in parent coordinates: its box when nothing is measured."""
        return BBox.empty_at(*self.matrix.map(0.0, 0.0))


def _is_document(target: Any) -> bool:
    """Whether *target* is a document: it has a root ``<svg>`` and measures its content."""
    return hasattr(target, "root") and hasattr(target, "content_bbox")


def _area(target: Any) -> BBox:
    """The page of a document in its user units: its ``viewBox``, or its width and height."""
    box = target.root.get("viewBox")
    if box is not None:
        return BBox(box.min_x, box.min_y, box.width, box.height)
    width, height = target.size
    if width is None or height is None:
        raise TypeError("align() and fit() need a document with a size to place on its page")
    return BBox(0.0, 0.0, *(side.to_user_units() if isinstance(side, Length) else float(side)
                            for side in (width, height)))


def _settle_ancestors(element: Any) -> None:
    """Let every layout group above *element* place its children, outermost first, so its page position is
    current."""
    chain = []
    node = element
    while node is not None:
        chain.append(node)
        node = node.parent
    for node in reversed(chain):
        settle_parent(node)
