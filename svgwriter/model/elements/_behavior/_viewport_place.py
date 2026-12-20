"""
Placement for a nested ``<svg>``: its named points, ``place`` and ``align`` move ``x`` and ``y``.
"""

from __future__ import annotations

import weakref
from typing import TYPE_CHECKING, Any, overload

from ...._internal._frames import convert, convert_edge, space_of, spaced
from ...._internal._points import is_point
from ...pathdata.data import BBox
from ...transform.matrix import Point
from ._points import Points
from ._viewport import unsized_error, user_units

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ....types import PointLike
    from ..core import Element

__all__ = ["ViewportPlacement"]


if TYPE_CHECKING:
    from ..core import Element as _Host
else:
    _Host = object


class ViewportPlacement(Points, _Host):
    """Points, edges and placing for an element without a transform, moved by its ``x`` and ``y``."""

    __slots__ = ()

    if TYPE_CHECKING:
        @property
        def bbox(self) -> BBox | None: ...

    def _named_point(self, name: str) -> Point:
        box = self.bbox
        if box is None:
            raise unsized_error(self, f", so it has no {name!r} point")
        return Point(*box.point(name))

    def _read_point(self, name: str) -> Point:
        point = spaced(self._named_point(name), self.parent)
        if self.parent is not None:
            point._origin = (weakref.ref(self), name, 0.0, 0.0)  # type: ignore[attr-defined]
        return point

    def _shift(self, dx: float, dy: float) -> None:
        x, y = user_units(self.get("x"), self, "x"), user_units(self.get("y"), self, "y")
        self.update(x=x + dx, y=y + dy)

    def _move_point(self, name: str, value: PointLike) -> None:
        value = convert(value, self.parent)
        here = self._named_point(name)
        self._shift(float(value[0]) - here.x, float(value[1]) - here.y)

    def _edge(self, side: str) -> float:
        box = self.bbox
        if box is None:
            raise unsized_error(self, f", so it has no {side} edge")
        return {"left": box.x, "top": box.y, "right": box.x + box.width, "bottom": box.y + box.height}[side]

    def _move_edge(self, side: str, value: Any) -> None:
        if space_of(value) is not None:
            value = convert_edge(value, self.parent, self._named_point("center"))
        shift = float(value) - self._edge(side)
        self._shift(shift, 0.0) if side in ("left", "right") else self._shift(0.0, shift)

    @overload
    def place(self, point: PointLike, /, *, at: str = "top_left", keep: bool = False) -> Self: ...
    @overload
    def place(self, x: float, y: float, /, *, at: str = "top_left", keep: bool = False) -> Self: ...
    def place(self, x: float | PointLike, y: float | None = None, /, *, at: str = "top_left",
              keep: bool = False) -> Self:
        """Move the viewport so its named point *at* lands on a point.

        Parameters
        ----------
        x, y : float or point
            Target in parent coordinates, or one point in their place.
        at : str, optional
            A named point of :attr:`bbox`. Defaults to ``"top_left"``.
        keep : bool, optional
            Keep following the element the point was read from. Defaults to False.

        Returns
        -------
        Svg
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> view = svg.group(svg.Svg(width=20, height=10))[0]
        >>> view.place(50, 50, at="center").bbox
        BBox(x=40.0, y=45.0, width=20.0, height=10.0)
        """
        point = x if is_point(x) else (x, y)
        origin = getattr(point, "_origin", None) if keep else None
        if not self._keep(keep, None if origin is None else ("place", *origin, at)):
            self._place_at(point, at)
        return self

    def _place_at(self, point: Any, at: str | None) -> None:
        self._move_point(at or "top_left", point)

    def align(self, target: Element | BBox | PointLike, at: str = "center", *, to: str | None = None,
              offset: PointLike = (0.0, 0.0), keep: bool = False) -> Self:
        """Move the viewport so its point *at* meets the point *to* of *target*.

        Parameters
        ----------
        target : Element, BBox or (float, float)
            What to align with.
        at : str, optional
            Named point of this viewport. Defaults to ``"center"``.
        to : str, optional
            Named point of the target. Defaults to `at`.
        offset : (float, float), optional
            Extra shift after aligning. Defaults to ``(0, 0)``.
        keep : bool, optional
            Keep following `target` (an element). Defaults to False.

        Returns
        -------
        Svg
            This element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> scene = svg.group(svg.rect(0, 0, 40, 10), svg.Svg(width=10, height=10))
        >>> scene[1].align(scene[0], "top", to="bottom", offset=(0, 2)).bbox
        BBox(x=15.0, y=12.0, width=10.0, height=10.0)
        """
        held = (weakref.ref(target), at, to, offset) if keep and isinstance(target, Points) else None
        if not self._keep(keep, None if held is None else ("align", *held)):
            self._align_to(target, at, to, offset)
        return self

    def _align_to(self, target: Any, at: str, to: str | None, offset: Any) -> None:
        name = to or at
        if isinstance(target, BBox):
            goal = target.point(name)
        elif isinstance(target, Points):
            goal = target._read_point(name)
        else:
            goal = target
        goal = convert(goal, self.parent)
        self._move_point(at, (float(goal[0]) + float(offset[0]), float(goal[1]) + float(offset[1])))
