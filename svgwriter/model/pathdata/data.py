"""
Immutable path data with normalization and bounding boxes.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from functools import cached_property
from typing import TYPE_CHECKING, Any, NamedTuple, cast, overload

from ..._internal._constants import DEFAULT_PRECISION
from ..._internal._numbers import format_number
from ..._internal._pictured import Pictured, box_picture, path_picture
from .._box_points import BoxPoints, point_name
from ..transform.matrix import Matrix, Point
from ._constants import IMPLIED, TEXTS
from ._geometry import PathGeometry
from .commands import (
    PathCommand,
)
from .parser import parse_path

if TYPE_CHECKING:
    from ...types import PointLike, TransformLike
    from ..elements import PathOperand
    from ..units.angles import Angle

__all__ = ["BBox", "PathData", "point_name"]


def _short_number(text: str) -> str:
    if text.startswith("0."):
        return text[1:]
    if text.startswith("-0."):
        return "-" + text[2:]
    return text


class _BBoxFields(NamedTuple):
    """The fields of :class:`BBox`."""

    x: float
    y: float
    width: float
    height: float


class BBox(_BBoxFields, BoxPoints):
    """Axis-aligned bounding box.

    A named tuple, so it unpacks as ``x, y, width, height``. Elements always have one: an element with
    nothing to measure (an empty group or path, text without glyphs) has an *empty* box at its origin,
    with zero width and height, :attr:`empty` true and a false truth value. Unions skip empty boxes.

    Parameters
    ----------
    x, y : float
        Top-left corner.
    width, height : float
        Extent along each axis.

    See Also
    --------
    PathData.bbox : The bounding box of path data.
    empty_at : An empty box at a point.

    Examples
    --------
    >>> from svgwriter.model.pathdata import BBox
    >>> x, y, w, h = BBox(1, 2, 3, 4)
    >>> w, h
    (3, 4)
    >>> import svgwriter as svg
    >>> svg.group().bbox
    BBox.empty_at(0.0, 0.0)
    """

    __slots__ = ()

    _empty = False

    @classmethod
    def empty_at(cls, x: float = 0.0, y: float = 0.0) -> BBox:
        """Return an empty box at a point: what an element with nothing to measure reports.

        Parameters
        ----------
        x, y : float, optional
            Where the box sits, usually the element's origin. Defaults to 0.

        Returns
        -------
        BBox
            A box of zero width and height whose :attr:`empty` is true.

        Examples
        --------
        >>> from svgwriter.model.pathdata import BBox
        >>> box = BBox.empty_at(3, 4)
        >>> box.empty, box.width, bool(box)
        (True, 0.0, False)
        >>> BBox(0, 0, 2, 2).union(box)
        BBox(x=0, y=0, width=2, height=2)
        """
        return _EmptyBBox(float(x), float(y), 0.0, 0.0)

    @property
    def empty(self) -> bool:
        """Whether nothing was measured: the element has no extent, so the box only marks its origin.

        A zero-size box of a real point (a path of one point, a line of zero length) is not empty.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.group().bbox.empty, svg.line(0, 0, 0, 0).bbox.empty
        (True, False)
        """
        return self._empty

    def __bool__(self) -> bool:
        return not self._empty

    @classmethod
    def from_points(cls, points: Iterable[Point | tuple[float, float]]) -> BBox:
        """Return the smallest box containing every point.

        Parameters
        ----------
        points : iterable of Point or tuple of float
            The points to enclose.

        Returns
        -------
        BBox
            The enclosing box; an empty input gives an empty box at the origin.

        Examples
        --------
        >>> from svgwriter.model.pathdata import BBox
        >>> BBox.from_points([(0, 0), (4, 2)])
        BBox(x=0, y=0, width=4, height=2)
        >>> BBox.from_points([]).empty
        True
        """
        pairs = list(points)
        if not pairs:
            return BBox.empty_at()
        xs, ys = zip(*pairs, strict=True)
        return cls(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def __svgwriter__(self) -> Any:
        """The box as a dashed rectangle (``doc.add(box)``, notebook display)."""
        return box_picture(self)

    def _repr_svg_(self) -> str | None:
        return box_picture(self)._repr_svg_()  # type: ignore[no-any-return]

    def union(self, other: BBox) -> BBox:
        """Return the smallest box containing this box and another; an empty box adds nothing.

        Parameters
        ----------
        other : BBox
            The box to merge with.

        Returns
        -------
        BBox
            The combined box; empty only when both are.

        Examples
        --------
        >>> from svgwriter.model.pathdata import BBox
        >>> BBox(0, 0, 4, 2).union(BBox(10, 10, 1, 1))
        BBox(x=0, y=0, width=11, height=11)
        >>> BBox(5, 5, 1, 1).union(BBox.empty_at(0, 0))
        BBox(x=5, y=5, width=1, height=1)
        """
        if other.empty:
            return self
        if self.empty:
            return other
        return BBox.from_points(
            [(self.x, self.y), (self.x + self.width, self.y + self.height),
             (other.x, other.y), (other.x + other.width, other.y + other.height)]
        )

    def _moved(self, top: float, right: float, bottom: float, left: float) -> Any:
        if self._empty:
            return self
        return super()._moved(top, right, bottom, left)


class PathData(PathGeometry, Pictured, Sequence[PathCommand]):
    """A parsed, immutable sequence of path commands.

    Supports indexing, slicing, iteration, concatenation with ``+`` and
    transformation with ``@``. Instances are hashable and compare by their commands.

    Parameters
    ----------
    commands : str, iterable of PathCommand or shape, optional
        Path data text, commands, or a shape, text or group, whose outline it holds (so
        ``svg.path(a | b, fill="gold")`` draws a boolean result). Defaults to an empty path.

    Raises
    ------
    PathSyntaxError
        If `commands` is text that is not valid path data.

    See Also
    --------
    svgwriter.Path : Build path data fluently (``svg.path().move_to(0, 0)``).

    Examples
    --------
    >>> from svgwriter.model.pathdata import PathData
    >>> from svgwriter.model.transform import Matrix
    >>> d = PathData("M0 0 h10 v10 z")
    >>> str(d.to_absolute())
    'M0 0 H10 V10 Z'
    >>> d.bbox
    BBox(x=0.0, y=0.0, width=10.0, height=10.0)
    >>> str(Matrix.translate(5, 0) @ d)
    'M5 0 L15 0 L15 10 Z'
    >>> len((d + "M20 20 h5").subpaths())
    2
    """

    def __init__(self, commands: str | Iterable[PathCommand] | PathOperand = ()) -> None:
        if isinstance(commands, str):
            self._commands: tuple[PathCommand, ...] = tuple(parse_path(commands))
        elif callable(getattr(commands, "outline", None)):
            self._commands = cast("PathOperand", commands).outline()._commands
        else:
            self._commands = tuple(cast("Iterable[PathCommand]", commands))

    @overload
    def __getitem__(self, index: int) -> PathCommand: ...
    @overload
    def __getitem__(self, index: slice) -> PathData: ...
    def __getitem__(self, index: int | slice) -> PathCommand | PathData:
        if isinstance(index, slice):
            return PathData(self._commands[index])
        return self._commands[index]

    def __len__(self) -> int:
        return len(self._commands)

    def __iter__(self) -> Iterator[PathCommand]:
        return iter(self._commands)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, PathData) and self._commands == other._commands

    def __hash__(self) -> int:
        return hash(self._commands)

    def __add__(self, other: PathData | str) -> PathData:
        if isinstance(other, str):
            other = PathData(other)
        if not isinstance(other, PathData):
            return NotImplemented
        return PathData(self._commands + other._commands)

    def __radd__(self, other: PathData | str | int) -> PathData:
        if isinstance(other, int) and other == 0:
            return self
        if isinstance(other, str):
            return PathData(other) + self
        return NotImplemented

    def __matmul__(self, transform: TransformLike) -> PathData:
        """Return the data with coordinates mapped through a transform (``data @ M``)."""
        if not isinstance(transform, (str, Matrix)) and not hasattr(transform, "to_matrix"):
            return NotImplemented
        return self.transformed(transform)

    def __rmatmul__(self, transform: TransformLike) -> PathData:
        return self.__matmul__(transform)

    def __repr__(self) -> str:
        return f"PathData({str(self)!r})"

    @cached_property
    def bbox(self) -> BBox:
        """Exact bounding box; empty data has an empty box at the origin.

        Computed from the segment ends and the analytic extremes of curves and arcs (:meth:`extremes`).

        Returns
        -------
        BBox
            The box around the outline; :attr:`BBox.empty` when there are no points.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> PathData("M0 0 L10 0 L10 10").bbox
        BBox(x=0.0, y=0.0, width=10.0, height=10.0)
        >>> PathData().bbox.empty
        True
        """
        return BBox.from_points(self.extremes())

    def at_angle(self, degrees: float | Angle | str, *, about: PointLike | None = None) -> Point:
        """The point of the outline at an angle from its center: where a ray from there leaves it.

        Parameters
        ----------
        degrees : float, Angle or str
            The ray's direction (numbers are degrees): 0 points along +x, 90 along +y (down the page), as
            :meth:`~svgwriter.model.elements.Transformable.rotate` turns.
        about : (float, float), optional
            Where the ray starts. Defaults to None, the center of :attr:`bbox`.

        Returns
        -------
        Point
            The farthest point of the outline along the ray, so a ray that crosses a wavy or hollow outline
            several times gives the last crossing.

        Raises
        ------
        ValueError
            If the ray misses the outline (an open path, or `about` outside it facing away).

        See Also
        --------
        svgwriter.model.elements.PathOperand.at_angle : The same on a drawn shape, exact for circles and
            ellipses.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> square = PathData("M0 0 H10 V10 H0 Z")
        >>> square.at_angle(0), square.at_angle(45), square.at_angle(-90)
        (Point(x=10.0, y=5.0), Point(x=10.0, y=10.0), Point(x=5.0, y=0.0))
        >>> square.at_angle(180, about=(2, 2))
        Point(x=0.0, y=2.0)
        """
        from ..units.angles import Angle
        from ._rays import farthest_hit, ray_direction

        box = self.bbox
        if box.empty:
            raise ValueError("empty path data has no outline to reach")
        origin = box.center if about is None else Point(float(about[0]), float(about[1]))
        turn = Angle.from_string(degrees).degrees
        hit = farthest_hit(self, origin, ray_direction(turn))
        if hit is None:
            raise ValueError(f"a ray at {turn:g} degrees from ({origin.x:g}, {origin.y:g}) misses the outline")
        return hit

    def __svgwriter__(self) -> Any:
        """The outline as a thin unfilled ``<path>`` (``doc.add(data)``, notebook display)."""
        return path_picture(self)

    def svg_value(self, precision: int = DEFAULT_PRECISION, *, compact: bool = False) -> str:
        """Serialize the path as text for the ``d`` attribute.

        Parameters
        ----------
        precision : int, optional
            Maximum number of decimal places. Defaults to the library default precision.
        compact : bool, optional
            Drop repeated command letters and unneeded spaces. Defaults to False.

        Returns
        -------
        str
            The path data text.

        Examples
        --------
        >>> from svgwriter.model.pathdata import PathData
        >>> d = PathData("M0 0.5 L1.25 -0.5 L3 3")
        >>> d.svg_value()
        'M0 0.5 L1.25 -0.5 L3 3'
        >>> d.svg_value(compact=True)
        'M0 .5 1.25-.5 3 3'
        """
        texts = self.__dict__.setdefault(TEXTS, {})
        text = texts.get((precision, compact))
        if text is None:
            text = texts[precision, compact] = self._text(precision, compact)
        return text  # type: ignore[no-any-return]

    def _text(self, precision: int, compact: bool) -> str:
        """The ``d`` text :meth:`svg_value` returns, written out; the commands never change, so it is kept."""
        if not compact:
            return " ".join(command.svg_value(precision) for command in self._commands)
        out: list[str] = []
        previous = ""
        for command in self._commands:
            letter = command.letter
            needs_separator = letter == IMPLIED.get(previous, previous) and letter not in "Zz"
            if not needs_separator:
                out.append(letter)
            for value in command.arguments:
                text = _short_number(format_number(value, precision))
                if needs_separator and not text.startswith("-"):
                    out.append(" ")
                out.append(text)
                needs_separator = True
            previous = letter
        return "".join(out)

    def __str__(self) -> str:
        return self.svg_value()


class _EmptyBBox(BBox):
    """The box of an element with nothing to measure: zero size at its origin (``BBox.empty_at``)."""

    __slots__ = ()

    _empty = True

    def __repr__(self) -> str:
        return f"BBox.empty_at({self.x!r}, {self.y!r})"

    def __reduce__(self) -> Any:
        return BBox.empty_at, (self.x, self.y)

    def _replace(self, **fields: float) -> BBox:
        return BBox(*self)._replace(**fields)


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())

