"""
Placement for transformable elements: anchors, ``place``, ``align`` and ``bbox``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, overload

from ...._internal._boxes import cached_box
from ...._internal._frames import convert, convert_edge, space_of, spaced, spaced_box, spaced_edge
from ...._internal._page import split_length
from ...._internal._points import is_point
from ...._internal._tree import settle_parent
from ...pathdata.data import BBox
from ...transform.matrix import Point
from ._constants import BASELINE, ORIGIN

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ....types import LengthLike, Pivot, PointLike
    from ...transform.matrix import Matrix
    from ..core import Element

__all__ = ["Placement"]


def _target_point(target: Any, name: str) -> Point:
    """The named point of an element's bounds or a box, or a plain point as given."""
    from ._transformable import Transformable

    if isinstance(target, BBox):
        return target.point(name)
    if isinstance(target, Transformable):
        return target._named_point(name)
    try:
        x, y = target
        return Point(float(x), float(y))
    except (TypeError, ValueError):
        raise TypeError(f"align() takes an element, a BBox or an (x, y) point, not {type(target).__name__}") from None


if TYPE_CHECKING:
    from ..core import Element as _Host
else:
    _Host = object


class Placement(_Host):
    """Anchors, placing and aligning; mixed into :class:`~svgwriter.model.elements.Transformable`."""

    __slots__ = ()

    point_attributes: ClassVar[tuple[tuple[str, str], ...]] = ()
    """The ``(x, y)`` attribute pairs of the geometry given as points (``x1, y1`` of a line), mapped when a
    shape made from another element's points joins a parent in a different coordinate space."""

    if TYPE_CHECKING:
        @property
        def matrix(self) -> Matrix: ...
        @property
        def local_bbox(self) -> BBox | None: ...

    @property
    def anchor(self) -> Point:
        """Pivot in local coordinates; the bounding-box centre unless set.

        Assign a point, or a name read on the element's own box each time,
        so it follows edits: ``"center"``, ``"top"``, ``"bottom"``,
        ``"left"``, ``"right"``, ``"top_left"``, ``"top_right"``,
        ``"bottom_left"``, ``"bottom_right"`` (and the other
        :meth:`BBox.point` names), ``"origin"`` for local ``(0, 0)``, or,
        on text, ``"baseline"`` for the start of its first baseline.
        Assign ``None`` to go back to the centre. The same names work as
        ``about=`` in every transform method and animation preset.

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
        box = self.local_bbox
        return box.center if box is not None else Point(0.0, 0.0)

    @anchor.setter
    def anchor(self, value: Pivot | None) -> None:
        if isinstance(value, str):
            self._check_point_name(value)
            self._anchor = value
            return
        self._anchor = None if value is None else (float(value[0]), float(value[1]))

    def _point_names(self) -> tuple[str, ...]:
        names = (*BBox.point_names(), ORIGIN)
        return (*names, BASELINE) if type(self)._baseline_point is not Placement._baseline_point else names

    def _check_point_name(self, name: str) -> None:
        if name not in self._point_names():
            raise ValueError(f"unknown pivot {name!r} for <{self.tag}>; choose one of "  # type: ignore[attr-defined]
                             f"{', '.join(self._point_names())}")

    def _baseline_point(self) -> Point | None:
        """Start of the first baseline in local coordinates; None for elements without text."""
        return None

    def _local_point(self, name: str) -> Point:
        """A named pivot in local coordinates, read on the current local box."""
        self._check_point_name(name)
        if name == ORIGIN:
            return Point(0.0, 0.0)
        if name == BASELINE:
            return self._baseline_point()  # type: ignore[return-value]
        box = self.local_bbox
        if box is None:
            from ._viewport import unsized_error

            raise unsized_error(self, f", so it has no {name!r} point")  # type: ignore[arg-type]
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
        return spaced(self.matrix.map(*self.anchor), self.parent)

    @position.setter
    def position(self, value: PointLike) -> None:
        value = convert(value, self.parent)
        self._move_to((value[0], value[1]), self.matrix.map(*self.anchor))

    @overload
    def place(self, point: PointLike, /, *, at: str | None = None) -> Self: ...
    @overload
    def place(self, x: float, y: float, /, *, at: str | None = None) -> Self: ...
    def place(self, x: float | PointLike, y: float | None = None, /, *, at: str | None = None) -> Self:
        """Move the element so its anchor, or the named point of its bounds, lands on a point.

        Parameters
        ----------
        x, y : float or point
            Target position in parent coordinates, or one point in their
            place (``place(a.center)``). A point read from another element
            converts from that element's coordinate space, as the
            :attr:`position` and :attr:`center` setters do.
        at : str, optional
            A named point of :attr:`bbox` (``"top_left"``, ``"center"``,
            ``"bottom"``, ...; see :meth:`BBox.point`). Defaults to None, which
            uses the anchor.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        ValueError
            If `at` is not a known point name.
        TypeError
            If `at` is given and the element's size is unknown, or the target
            is not one point or two numbers.

        See Also
        --------
        align : Place relative to another element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(0, 0, 1).place(10, 20).position
        Point(x=10.0, y=20.0)
        >>> svg.rect(0, 0, 4, 2).place(10, 10, at="bottom_right").bbox
        BBox(x=6.0, y=8.0, width=4.0, height=2.0)
        >>> doc = svg.Document(100, 100)
        >>> big = doc.add(svg.Group()).scale(2).add(svg.rect(5, 5))
        >>> dot = doc.add(svg.circle(1)).place(big.center)
        >>> dot.position
        Point(x=5.0, y=5.0)
        """
        if is_point(x):
            if y is not None:
                raise TypeError(f"place() takes one point or two numbers; got a point and {y!r}")
            point = convert(x, self.parent)
            x, y = point[0], point[1]  # type: ignore[index]
        elif y is None:
            raise TypeError(f"place() takes one point or two numbers; got only {x!r}")
        if at is None:
            self.position = (x, y)  # type: ignore[assignment]
            return self
        here = self._named_point(at)
        self._move_to((x, y), here)
        return self

    def align(self, target: Element | BBox | PointLike, at: str = "center", *, to: str | None = None,
              offset: PointLike = (0.0, 0.0)) -> Self:
        """Move the element so its point *at* meets the point *to* of *target*.

        Parameters
        ----------
        target : Element, BBox or (float, float)
            What to align with; an element's :attr:`bbox` are used.
        at : str, optional
            Named point of this element's bounds. Defaults to ``"center"``.
        to : str, optional
            Named point of the target. Defaults to `at`, so ``a.align(b, "left")``
            lines up left edges and ``a.align(b, "top", to="bottom")`` stacks
            *a* under *b*.
        offset : (float, float), optional
            Extra shift after aligning, for gaps. Defaults to ``(0, 0)``.

        Returns
        -------
        Transformable
            This element.

        Raises
        ------
        TypeError
            If either size is unknown or `target` is not an element, box or point.

        See Also
        --------
        place : Move to a coordinate.
        BBox.point : The point names.

        Examples
        --------
        >>> import svgwriter as svg
        >>> base = svg.rect(0, 0, 40, 10)
        >>> label = svg.rect(0, 0, 10, 4).align(base, "top", to="bottom", offset=(0, 2))
        >>> label.bbox
        BBox(x=15.0, y=12.0, width=10.0, height=4.0)
        """
        if isinstance(target, (BBox, Placement)):
            goal = _target_point(target, to or at)
            if isinstance(target, Placement) and target.parent is not self.parent:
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

    def _read_point(self, name: str) -> Point:
        """A named point of :attr:`bbox`, marked with the parent space it is in (see :meth:`to_page`)."""
        return spaced(self._named_point(name), self.parent)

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
    def left(self) -> float:
        """Smallest x of :attr:`bbox`; assign to move the element so its left edge is there."""
        return spaced_edge(self._edge("left"), self.parent, 0)

    @left.setter
    def left(self, value: LengthLike) -> None:
        self._move_edge("left", value)

    @property
    def right(self) -> float:
        """Largest x of :attr:`bbox`; assign to move the right edge there."""
        return spaced_edge(self._edge("right"), self.parent, 0)

    @right.setter
    def right(self, value: LengthLike) -> None:
        self._move_edge("right", value)

    @property
    def top(self) -> float:
        """Smallest y of :attr:`bbox`; assign to move the top edge there."""
        return spaced_edge(self._edge("top"), self.parent, 1)

    @top.setter
    def top(self, value: LengthLike) -> None:
        self._move_edge("top", value)

    @property
    def bottom(self) -> float:
        """Largest y of :attr:`bbox`; assign to move the bottom edge there."""
        return spaced_edge(self._edge("bottom"), self.parent, 1)

    @bottom.setter
    def bottom(self, value: LengthLike) -> None:
        self._move_edge("bottom", value)

    @property
    def center(self) -> Point:
        """Centre of :attr:`bbox`; assign a point (``a.center = b.center``) to move it there."""
        return self._read_point("center")

    @center.setter
    def center(self, value: PointLike) -> None:
        self._move_point("center", value)

    @property
    def top_left(self) -> Point:
        """Top-left corner of :attr:`bbox`; assign to move it there."""
        return self._read_point("top_left")

    @top_left.setter
    def top_left(self, value: PointLike) -> None:
        self._move_point("top_left", value)

    @property
    def top_center(self) -> Point:
        """Middle of the top edge of :attr:`bbox`; assign to move it there."""
        return self._read_point("top_center")

    @top_center.setter
    def top_center(self, value: PointLike) -> None:
        self._move_point("top_center", value)

    @property
    def top_right(self) -> Point:
        """Top-right corner of :attr:`bbox`; assign to move it there."""
        return self._read_point("top_right")

    @top_right.setter
    def top_right(self, value: PointLike) -> None:
        self._move_point("top_right", value)

    @property
    def center_left(self) -> Point:
        """Middle of the left edge of :attr:`bbox`; assign to move it there."""
        return self._read_point("center_left")

    @center_left.setter
    def center_left(self, value: PointLike) -> None:
        self._move_point("center_left", value)

    @property
    def center_right(self) -> Point:
        """Middle of the right edge of :attr:`bbox`; assign to move it there."""
        return self._read_point("center_right")

    @center_right.setter
    def center_right(self, value: PointLike) -> None:
        self._move_point("center_right", value)

    @property
    def bottom_left(self) -> Point:
        """Bottom-left corner of :attr:`bbox`; assign to move it there."""
        return self._read_point("bottom_left")

    @bottom_left.setter
    def bottom_left(self, value: PointLike) -> None:
        self._move_point("bottom_left", value)

    @property
    def bottom_center(self) -> Point:
        """Middle of the bottom edge of :attr:`bbox`; assign to move it there."""
        return self._read_point("bottom_center")

    @bottom_center.setter
    def bottom_center(self, value: PointLike) -> None:
        self._move_point("bottom_center", value)

    @property
    def bottom_right(self) -> Point:
        """Bottom-right corner of :attr:`bbox`; assign to move it there."""
        return self._read_point("bottom_right")

    @bottom_right.setter
    def bottom_right(self, value: PointLike) -> None:
        self._move_point("bottom_right", value)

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

        return space_matrix(self)  # type: ignore[arg-type]

    def to_page(self, point: PointLike) -> Point:
        """Where *point* is on the page.

        A plain pair is read in this element's own coordinates (its
        geometry, before :attr:`t`). A point read from an element
        (``a.center``, ``a.top_left``) already knows its space and is
        converted from there, so ``a.to_page(a.center)`` is the page position
        of *a*'s centre.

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
        return spaced(space_matrix(self).inverse().map(float(point[0]), float(point[1])), self)  # type: ignore[arg-type]

    def _named_point(self, name: str) -> Point:
        box = cached_box(self, "bbox", self._bbox)  # type: ignore[arg-type]  # unmarked: the hot path
        if box is None:
            from ._viewport import unsized_error

            raise unsized_error(self, f", so it has no {name!r} point")  # type: ignore[arg-type]
        return box.point(name)  # type: ignore[no-any-return]

    @property
    def bbox(self) -> BBox | None:
        """Bounding box in parent coordinates (after :attr:`t`).

        Returns
        -------
        BBox or None
            The box enclosing the transformed local box, or None when unknown.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 2, 2).translate(5, 5).bbox
        BBox(x=5.0, y=5.0, width=2.0, height=2.0)
        """
        return spaced_box(cached_box(self, "bbox", self._bbox), self.parent)  # type: ignore[arg-type, no-any-return]

    def _bbox(self) -> BBox | None:
        """Compute :attr:`bbox`; elements measured differently override this."""
        settle_parent(self)  # type: ignore[arg-type]
        box = self.local_bbox
        if box is None:
            return None
        m = self.matrix
        corners = [(box.x, box.y), (box.x + box.width, box.y), (box.x, box.y + box.height),
                   (box.x + box.width, box.y + box.height)]
        return BBox.from_points(m.map(*p) for p in corners)
