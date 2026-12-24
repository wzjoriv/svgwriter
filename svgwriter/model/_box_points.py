"""
Named points, edges, insets and margins shared by every axis-aligned box: :class:`BBox` and :class:`~svgwriter.ViewBox`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from .transform.matrix import Point

if TYPE_CHECKING:
    from .._internal._typing import Self
    from ..types import PaddingLike

__all__ = ["AXIS_SIDES", "BOX_POINTS", "CENTER_SPELLINGS", "BoxPoints", "point_name", "side_choice"]

BOX_POINTS: Final[dict[str, tuple[float, float]]] = {
    "center": (0.5, 0.5),
    "top_left": (0.0, 0.0), "top_center": (0.5, 0.0), "top_right": (1.0, 0.0),
    "center_left": (0.0, 0.5), "center_right": (1.0, 0.5),
    "bottom_left": (0.0, 1.0), "bottom_center": (0.5, 1.0), "bottom_right": (1.0, 1.0),
    "top": (0.5, 0.0), "bottom": (0.5, 1.0), "left": (0.0, 0.5), "right": (1.0, 0.5),
}
"""Named points of a box as fractions of its width and height, from the top-left corner."""

CENTER_SPELLINGS: Final = frozenset({"centre", "middle"})
"""Other spellings of ``center`` in a point name (``"centre"``, ``"top_middle"``)."""

AXIS_SIDES: Final = (("left", "right"), ("top", "bottom"))
"""The sides at the start and the end of each axis: x runs from left to right, y from top to bottom."""


def point_name(name: str) -> str:
    """*name* with ``centre`` and ``middle`` spelled ``center``, as :data:`BOX_POINTS` names it.

    Examples
    --------
    >>> from svgwriter.model._box_points import point_name
    >>> point_name("centre"), point_name("top_middle"), point_name("left")
    ('center', 'top_center', 'left')
    """
    return "_".join("center" if part in CENTER_SPELLINGS else part for part in name.split("_"))


def side_choice(value: str, axis: int, choices: tuple[str, ...], owner: str, keyword: str = "align") -> str:
    """*value* spelled as *choices* spells it, where ``"start"`` and ``"end"`` and the sides of *axis* are one word.

    So ``"left"`` and ``"start"`` name the same edge of x, ``"top"`` and ``"start"`` of y; hyphens read as
    underscores, and ``"middle"`` and ``"centre"`` read as ``"center"``. The error names every choice with its other spelling, and says when the word belongs to the
    other axis.

    Parameters
    ----------
    value : str
        The word given.
    axis : int
        0 for x (left to right), 1 for y (top to bottom).
    choices : tuple of str
        The accepted words in their stored spelling.
    owner : str
        What takes the word, for the message (``"VStack"``, ``"right_of()"``).
    keyword : str, optional
        The keyword, for the message. Defaults to ``"align"``.

    Returns
    -------
    str
        The word from *choices*.

    Raises
    ------
    ValueError
        If the word is none of the choices or their other spellings.

    Examples
    --------
    >>> from svgwriter.model._box_points import side_choice
    >>> side_choice("left", 0, ("start", "center", "end"), "VStack")
    'start'
    >>> side_choice("end", 1, ("center", "top", "bottom"), "right_of()")
    'bottom'
    >>> side_choice("middle", 1, ("center", "top", "bottom"), "right_of()")
    'center'
    >>> side_choice("top", 0, ("start", "center", "end"), "VStack")
    Traceback (most recent call last):
    ...
    ValueError: VStack takes align='start' (or 'left'), 'center', 'end' (or 'right'), not 'top', which is a vertical side
    """
    word = value.replace("-", "_") if isinstance(value, str) else value
    if word in CENTER_SPELLINGS:
        word = "center"
    start, end = AXIS_SIDES[axis]
    other = {"start": start, start: "start", "end": end, end: "end"}
    if word in choices:
        return word
    if other.get(word) in choices:
        return other[word]
    listing = ", ".join(f"{choice!r} (or {other[choice]!r})" if choice in other else repr(choice) for choice in choices)
    why = f", which is {_ACROSS[1 - axis]}" if word in AXIS_SIDES[1 - axis] else ""
    raise ValueError(f"{owner} takes {keyword}={listing}, not {value!r}{why}")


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
        @property
        def width(self) -> float: ...
        @property
        def height(self) -> float: ...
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

    def inset(self, by: PaddingLike) -> Self:
        """The box with its edges moved inwards, as CSS ``padding`` makes a content box.

        Parameters
        ----------
        by : float, str, Length or sequence of them
            One distance for every side, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``, in user
            units (a length with a unit, ``"2mm"``, counts in CSS pixels). A negative distance moves that edge
            outwards.

        Returns
        -------
        BBox or ViewBox
            A new box of the same kind. A side inset by more than the box holds shrinks to nothing, midway
            between the moved edges.

        Raises
        ------
        ValueError
            If `by` is a sequence of other than two or four distances, or holds a percentage.

        See Also
        --------
        grow : The same outwards.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.BBox(0, 0, 100, 60).inset(10)
        BBox(x=10.0, y=10.0, width=80.0, height=40.0)
        >>> svg.BBox(0, 0, 100, 60).inset((5, 20))
        BBox(x=20.0, y=5.0, width=60.0, height=50.0)
        >>> doc = svg.Document(200, 100)
        >>> doc.view_box.inset(20)
        ViewBox(min_x=20.0, min_y=20.0, width=160.0, height=60.0)
        """
        return self._moved(*_sides(by))

    def grow(self, by: PaddingLike) -> Self:
        """The box with its edges moved outwards, for a margin or a highlight around something.

        Parameters
        ----------
        by : float, str, Length or sequence of them
            One distance for every side, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``, as
            :meth:`inset` takes them. A negative distance moves that edge inwards.

        Returns
        -------
        BBox or ViewBox
            A new box of the same kind.

        Raises
        ------
        ValueError
            If `by` is a sequence of other than two or four distances, or holds a percentage.

        See Also
        --------
        inset : The same inwards.

        Examples
        --------
        >>> import svgwriter as svg
        >>> label = svg.text("Sale", x=10, y=30, font_size=16)
        >>> halo = svg.rect(*label.bbox.grow((2, 6)), rx=4, fill="gold")
        >>> halo.width == label.bbox.width + 12
        True
        >>> svg.BBox(10, 10, 20, 20).grow(5)
        BBox(x=5.0, y=5.0, width=30.0, height=30.0)
        """
        top, right, bottom, left = _sides(by)
        return self._moved(-top, -right, -bottom, -left)

    def _moved(self, top: float, right: float, bottom: float, left: float) -> Self:
        """The box with each edge moved inwards by its distance (negative: outwards), never below zero size."""
        x, y = self[0] + left, self[1] + top
        width, height = self[2] - left - right, self[3] - top - bottom
        if width < 0:
            x, width = x + width / 2.0, 0.0
        if height < 0:
            y, height = y + height / 2.0, 0.0
        return type(self)(x, y, width, height)  # type: ignore[call-arg]


_ACROSS: Final = ("a horizontal side", "a vertical side")


def _sides(by: PaddingLike) -> tuple[float, float, float, float]:
    """*by* as ``(top, right, bottom, left)`` in user units, read like CSS ``padding``."""
    from collections.abc import Sequence

    from .units.lengths import Length, Unit

    def units(value: object) -> float:
        length = Length.from_string(value)  # type: ignore[arg-type]
        if length.unit is Unit.PERCENT:
            raise ValueError(f"a box moves its edges by lengths, not percentages ({value!r}); multiply its "
                             "width or height instead")
        return length.value if length.unit is Unit.NONE else length.to_user_units()

    if isinstance(by, (str, Length)) or not isinstance(by, Sequence):
        side = units(by)
        return side, side, side, side
    sides = [units(part) for part in by]
    if len(sides) == 2:  # noqa: PLR2004
        return sides[0], sides[1], sides[0], sides[1]
    if len(sides) == 4:  # noqa: PLR2004
        return sides[0], sides[1], sides[2], sides[3]
    raise ValueError(f"padding is one length, (vertical, horizontal) or (top, right, bottom, left), not "
                     f"{len(sides)} values")
