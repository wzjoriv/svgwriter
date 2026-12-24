"""
Named points and edges of an element's box, and placing one element next to another.
"""

from __future__ import annotations

import weakref
from typing import TYPE_CHECKING, Any, Literal

from ...._internal._frames import spaced, spaced_edge
from ..._box_points import side_choice
from ...transform.matrix import Point
from ._constants import ACROSS_COLUMNS, ACROSS_ROWS

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ...._internal._typing import Self
    from ....types import LengthLike, PointLike
    from ...pathdata.data import BBox
    from ..core import Element

__all__ = ["BaselinePoints", "Points"]


if TYPE_CHECKING:
    from ..core import Element as _Host
else:
    _Host = object


class Points(_Host):
    """Readable and settable box points (``center``, ``top_left``, ...) and the relative placers.

    The host provides ``_named_point``, ``_move_point``, ``_edge``, ``_move_edge`` and ``align``.
    """

    __slots__ = ()

    if TYPE_CHECKING:
        def _named_point(self, name: str) -> Point: ...
        def _move_point(self, name: str, value: PointLike) -> None: ...
        def _edge(self, side: str) -> float: ...
        def _move_edge(self, side: str, value: Any) -> None: ...
        def align(self, target: Element | BBox | PointLike, at: str = "center", *, to: str | None = None,
                  offset: PointLike = (0.0, 0.0), keep: bool = False) -> Self: ...
        def _place_at(self, point: Any, at: str | None) -> None: ...
        def _align_to(self, target: Any, at: str, to: str | None, offset: Any) -> None: ...

    def _keep(self, keep: bool, how: tuple[Any, ...] | None) -> bool:
        """Start following as *how* says (``True`` back: the move is made by following), or stop following."""
        from ...._internal._follow import follow_now, track, untrack

        if not keep:
            if "_kept" in self.__dict__:
                object.__delattr__(self, "_kept")
                untrack(self)  # type: ignore[arg-type]
            return False
        if how is None:
            raise TypeError("keep=True follows an element: align to one, or place at a point read from one "
                            "(b.place(a.center_right, at=\"center_left\", keep=True))")
        object.__setattr__(self, "_kept", how)
        track(self)  # type: ignore[arg-type]
        try:
            follow_now(self)  # type: ignore[arg-type]
        except Exception:
            self._keep(False, None)
            raise
        return True

    def _follow_sources(self) -> tuple[Element | None, ...]:
        kept = self.__dict__.get("_kept")
        return () if kept is None else (kept[1](),)

    def _follow_copied(self, placed: Mapping[int, Element]) -> None:
        """Make a clone's kept placement follow the copy of its source when the source was cloned with it."""
        kept = self.__dict__.get("_kept")
        source = None if kept is None else kept[1]()
        moved = None if source is None else placed.get(id(source))
        if moved is not None:
            object.__setattr__(self, "_kept", (kept[0], weakref.ref(moved), *kept[2:]))  # type: ignore[index]

    def _follow_redo(self) -> None:
        kept = self.__dict__["_kept"]
        source = kept[1]()
        if kept[0] == "place":
            _, _, name, dx, dy, at = kept
            self._place_at(source._read_point(name) + (dx, dy), at)
        else:
            _, _, at, to, offset = kept
            self._align_to(source, at, to, offset)

    def _read_point(self, name: str) -> Point:
        """A named point of :attr:`bbox`, marked with the parent space it is in (see :meth:`to_page`) and the
        element and name it was read from (for ``place(..., keep=True)``)."""
        point = spaced(self._named_point(name), self.parent)
        if self.parent is not None:
            point._origin = (weakref.ref(self), name, 0.0, 0.0)  # type: ignore[attr-defined]
        return point

    def below(self, target: Element | BBox, *, gap: float = 0.0, align: Literal["center", "middle", "left", "right", "start", "end"] = "center", keep: bool = False) -> Self:
        """Move the element under *target*, *gap* units below its bottom edge.

        Parameters
        ----------
        target : Element or BBox
            What to sit under; an element's :attr:`bbox` is used, in whatever
            coordinate space it lives.
        gap : float, optional
            Space between the two boxes. Defaults to 0 (touching).
        align : {"center", "left", "right"}, optional
            Which vertical edges or centers line up; ``"start"`` and ``"end"`` say ``"left"`` and ``"right"``,
            as in a :class:`~svgwriter.VStack`. Defaults to ``"center"``.
        keep : bool, optional
            Keep following *target*: when it moves, this element moves with it (see :meth:`align`).
            Defaults to False.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If `align` is not one of the choices.

        See Also
        --------
        above, right_of, left_of : The other sides.
        align : Line up any two named points.

        Notes
        -----
        The element is measured now, with the theme in effect: text placed before it joins a document is measured
        with that theme's sizes and fonts, so it can end up off once the document's own theme applies. Place after
        adding it, or pass ``keep=True`` to place it again when the document is saved or measured.

        Examples
        --------
        >>> import svgwriter as svg
        >>> frame = svg.rect(0, 0, 40, 20)
        >>> svg.rect(0, 0, 10, 4).below(frame, gap=8).bbox
        BBox(x=15.0, y=28.0, width=10.0, height=4.0)
        >>> svg.rect(0, 0, 10, 4).below(frame, align="left").bbox
        BBox(x=0.0, y=20.0, width=10.0, height=4.0)
        >>> svg.rect(0, 0, 10, 4).below(frame, align="end").bbox
        BBox(x=30.0, y=20.0, width=10.0, height=4.0)
        """
        side = side_choice(align, 0, ACROSS_COLUMNS, "below()")
        return self.align(target, f"top_{side}", to=f"bottom_{side}", offset=(0.0, gap), keep=keep)

    def above(self, target: Element | BBox, *, gap: float = 0.0, align: Literal["center", "middle", "left", "right", "start", "end"] = "center", keep: bool = False) -> Self:
        """Move the element over *target*, *gap* units above its top edge.

        Parameters
        ----------
        target : Element or BBox
            What to sit on.
        gap : float, optional
            Space between the two boxes. Defaults to 0.
        align : {"center", "left", "right"}, optional
            Which vertical edges or centers line up; ``"start"`` and ``"end"`` say ``"left"`` and ``"right"``,
            as in a :class:`~svgwriter.VStack`. Defaults to ``"center"``.
        keep : bool, optional
            Keep following *target*: when it moves, this element moves with it (see :meth:`align`).
            Defaults to False.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If `align` is not one of the choices.

        See Also
        --------
        below : The same, underneath.

        Notes
        -----
        The element is measured now, with the theme in effect: text placed before it joins a document is measured
        with that theme's sizes and fonts, so it can end up off once the document's own theme applies. Place after
        adding it, or pass ``keep=True`` to place it again when the document is saved or measured.

        Examples
        --------
        >>> import svgwriter as svg
        >>> frame = svg.rect(0, 20, 40, 20)
        >>> svg.rect(0, 0, 10, 4).above(frame, gap=2, align="right").bbox
        BBox(x=30.0, y=14.0, width=10.0, height=4.0)
        """
        side = side_choice(align, 0, ACROSS_COLUMNS, "above()")
        return self.align(target, f"bottom_{side}", to=f"top_{side}", offset=(0.0, -gap), keep=keep)

    def right_of(self, target: Element | BBox, *, gap: float = 0.0, align: Literal["center", "middle", "top", "bottom", "baseline", "start", "end"] = "center", keep: bool = False) -> Self:
        """Move the element beside *target*, *gap* units right of its right edge.

        Parameters
        ----------
        target : Element or BBox
            What to sit beside.
        gap : float, optional
            Space between the two boxes. Defaults to 0.
        align : {"center", "top", "bottom", "baseline"}, optional
            Which horizontal edges or centers line up; ``"start"`` and ``"end"`` say
            ``"top"`` and ``"bottom"``, as in an :class:`~svgwriter.HStack`. ``"baseline"`` lines up
            the first baselines of two texts (:class:`Text`,
            :class:`TextBlock`). Defaults to ``"center"``.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If `align` is not one of the choices, or ``"baseline"`` is asked of
            an element without text.

        See Also
        --------
        left_of : The other side.

        Notes
        -----
        The element is measured now, with the theme in effect: text placed before it joins a document is measured
        with that theme's sizes and fonts, so it can end up off once the document's own theme applies. Place after
        adding it, or pass ``keep=True`` to place it again when the document is saved or measured.

        Examples
        --------
        >>> import svgwriter as svg
        >>> icon = svg.rect(0, 0, 20, 20)
        >>> svg.rect(0, 0, 10, 4).right_of(icon, gap=5).bbox
        BBox(x=25.0, y=8.0, width=10.0, height=4.0)
        >>> name = svg.text("Name", x=0, y=20, font_size=12)
        >>> value = svg.text("42", font_size=20).right_of(name, gap=6, align="baseline")
        >>> round(value.baseline_left.y - name.baseline_left.y, 6)
        0.0
        """
        side = side_choice(align, 1, ACROSS_ROWS, "right_of()")
        return self.align(target, f"{side}_left", to=f"{side}_right", offset=(gap, 0.0), keep=keep)

    def left_of(self, target: Element | BBox, *, gap: float = 0.0, align: Literal["center", "middle", "top", "bottom", "baseline", "start", "end"] = "center", keep: bool = False) -> Self:
        """Move the element beside *target*, *gap* units left of its left edge.

        Parameters
        ----------
        target : Element or BBox
            What to sit beside.
        gap : float, optional
            Space between the two boxes. Defaults to 0.
        align : {"center", "top", "bottom", "baseline"}, optional
            Which horizontal edges or centers line up; see :meth:`right_of`.
            Defaults to ``"center"``.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If `align` is not one of the choices, or ``"baseline"`` is asked of
            an element without text.

        See Also
        --------
        right_of : The other side.

        Notes
        -----
        The element is measured now, with the theme in effect: text placed before it joins a document is measured
        with that theme's sizes and fonts, so it can end up off once the document's own theme applies. Place after
        adding it, or pass ``keep=True`` to place it again when the document is saved or measured.

        Examples
        --------
        >>> import svgwriter as svg
        >>> icon = svg.rect(30, 0, 20, 20)
        >>> svg.rect(0, 0, 10, 4).left_of(icon, gap=5, align="top").bbox
        BBox(x=15.0, y=0.0, width=10.0, height=4.0)
        """
        side = side_choice(align, 1, ACROSS_ROWS, "left_of()")
        return self.align(target, f"{side}_right", to=f"{side}_left", offset=(-gap, 0.0), keep=keep)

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
        """Center of :attr:`bbox`; assign a point (``a.center = b.center``) to move it there."""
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


class BaselinePoints(_Host):
    """Points on the first baseline of a text, at the left, center and right of its box.

    Examples
    --------
    >>> import svgwriter as svg
    >>> label = svg.text("Total", font_size=12)
    >>> label.baseline_center = (50, 20)
    >>> label.baseline_center
    Point(x=50.0, y=20.0)
    """

    __slots__ = ()

    if TYPE_CHECKING:
        def _read_point(self, name: str) -> Point: ...
        def _move_point(self, name: str, value: PointLike) -> None: ...

    @property
    def baseline_left(self) -> Point:
        """Where the first baseline meets the left edge of :attr:`bbox`; assign to move it there.

        Examples
        --------
        >>> import svgwriter as svg
        >>> label = svg.text("Total", font_size=12)
        >>> label.baseline_left = (10, 50)
        >>> label.baseline_left
        Point(x=10.0, y=50.0)
        """
        return self._read_point("baseline_left")

    @baseline_left.setter
    def baseline_left(self, value: PointLike) -> None:
        self._move_point("baseline_left", value)

    @property
    def baseline_center(self) -> Point:
        """Middle of the first baseline across :attr:`bbox`; assign to move it there.

        Examples
        --------
        >>> import svgwriter as svg
        >>> title = svg.text("Title", font_size=16)
        >>> title.baseline_center = (50, 30)
        >>> title.baseline_center
        Point(x=50.0, y=30.0)
        """
        return self._read_point("baseline_center")

    @baseline_center.setter
    def baseline_center(self, value: PointLike) -> None:
        self._move_point("baseline_center", value)

    @property
    def baseline_right(self) -> Point:
        """Where the first baseline meets the right edge of :attr:`bbox`; assign to move it there.

        Examples
        --------
        >>> import svgwriter as svg
        >>> price = svg.text("9.99", font_size=12)
        >>> price.baseline_right = (100, 40)
        >>> price.baseline_right
        Point(x=100.0, y=40.0)
        """
        return self._read_point("baseline_right")

    @baseline_right.setter
    def baseline_right(self, value: PointLike) -> None:
        self._move_point("baseline_right", value)
