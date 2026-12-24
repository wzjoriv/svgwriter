"""
Named points and edges shared by every axis-aligned box: :class:`BBox` and :class:`~svgwriter.ViewBox`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..transform.matrix import Point
from ._constants import BOX_POINTS, point_name

if TYPE_CHECKING:
    from ..._internal._typing import Self

__all__ = ["BoxPoints"]


class BoxPoints:
    """The edges, corners, center and named points of a box stored as ``(x, y, width, height)``.

    Mixed into :class:`BBox` and :class:`~svgwriter.ViewBox`, so a page and an element's bounds are read
    with the same words (``doc.view_box.center``, ``card.bbox.top_left``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.ViewBox(0, 0, 200, 100).center, svg.BBox(0, 0, 200, 100).center
    (Point(x=100.0, y=50.0), Point(x=100.0, y=50.0))
    """

    __slots__ = ()

    if TYPE_CHECKING:
        def __getitem__(self, index: int) -> float: ...
        def _replace(self, **fields: float) -> Self: ...
        _fields: tuple[str, ...]

    @property
    def center(self) -> Point:
        """The center of the box.

        Examples
        --------
        >>> from svgwriter.model.pathdata import BBox
        >>> BBox(0, 0, 4, 2).center
        Point(x=2.0, y=1.0)
        """
        return self.point("center")

    @property
    def left(self) -> float:
        """Smallest x."""
        return self[0]

    @property
    def right(self) -> float:
        """Largest x."""
        return self[0] + self[2]

    @property
    def top(self) -> float:
        """Smallest y (SVG's y axis points down)."""
        return self[1]

    @property
    def bottom(self) -> float:
        """Largest y."""
        return self[1] + self[3]

    @property
    def top_left(self) -> Point:
        """Corner at ``(left, top)``."""
        return self.point("top_left")

    @property
    def top_center(self) -> Point:
        """Middle of the top edge."""
        return self.point("top_center")

    @property
    def top_right(self) -> Point:
        """Corner at ``(right, top)``."""
        return self.point("top_right")

    @property
    def center_left(self) -> Point:
        """Middle of the left edge."""
        return self.point("center_left")

    @property
    def center_right(self) -> Point:
        """Middle of the right edge."""
        return self.point("center_right")

    @property
    def bottom_left(self) -> Point:
        """Corner at ``(left, bottom)``."""
        return self.point("bottom_left")

    @property
    def bottom_center(self) -> Point:
        """Middle of the bottom edge."""
        return self.point("bottom_center")

    @property
    def bottom_right(self) -> Point:
        """Corner at ``(right, bottom)``."""
        return self.point("bottom_right")

    @staticmethod
    def point_names() -> tuple[str, ...]:
        """The names :meth:`point` accepts.

        Returns
        -------
        tuple of str
            Center, corners, edge middles and edge names.

        Examples
        --------
        >>> from svgwriter.model.pathdata import BBox
        >>> BBox.point_names()[:3]
        ('center', 'top_left', 'top_center')
        """
        return tuple(BOX_POINTS)

    def point(self, name: str) -> Point:
        """A named point of the box.

        Parameters
        ----------
        name : str
            ``"center"``, a corner (``"top_left"``, ``"top_right"``,
            ``"bottom_left"``, ``"bottom_right"``), an edge middle
            (``"top_center"``, ``"center_left"``, ...), or an edge name
            (``"top"``, ``"left"``, ...) meaning that edge's middle. ``centre`` and ``middle``
            are read as ``center``.

        Returns
        -------
        Point
            The point in the box's coordinates.

        Raises
        ------
        ValueError
            If the name is unknown.

        Examples
        --------
        >>> import svgwriter as svg
        >>> box = svg.BBox(0, 0, 4, 2)
        >>> box.point("top_right"), box.point("bottom"), box.bottom_left
        (Point(x=4.0, y=0.0), Point(x=2.0, y=2.0), Point(x=0.0, y=2.0))
        >>> box.point("centre")
        Point(x=2.0, y=1.0)
        >>> svg.ViewBox(-50, -50, 100, 100).point("top_right")
        Point(x=50.0, y=-50.0)
        """
        try:
            fx, fy = BOX_POINTS[point_name(name)]
        except KeyError:
            raise ValueError(f"unknown box point {name!r}; choose one of {', '.join(BOX_POINTS)}") from None
        return Point(self[0] + fx * self[2], self[1] + fy * self[3])
