"""
The ``Shape`` base class and shared helpers.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

from ...._internal._tree import replace_in_parent
from ...pathdata.data import BBox, PathData
from .._behavior import GraphicsElement, PathOperand, user_units
from ..core import Category

if TYPE_CHECKING:
    from ._path import Path

__all__ = ["UNSET", "Shape", "parse_points", "require_sizes", "user_units"]


class _Unset(int):
    """The default of a position that was not passed: equal to 0, so ``rect(5, 0)`` and ``rect(5)`` differ."""

    def __repr__(self) -> str:
        return "0"


UNSET = _Unset(0)


def require_sizes(tag: str, forms: str = "", **sizes: object) -> None:
    """Raise TypeError naming the sizes of a ``<tag>`` that were not given, such as ``circle needs r``.

    *forms* lists the accepted calls (``"circle(r), circle(cx, cy, r) or circle(point, r)"``) and ends the message.
    """
    missing = [name for name, value in sizes.items() if value is None]
    if missing:
        give = ", ".join(f"{name}=" for name in missing)
        raise TypeError(f"{tag} needs {' and '.join(missing)}: give {give}" + (f"; accepted forms: {forms}" if forms else ""))


def parse_points(text: str) -> list[tuple[float, float]]:
    """Parse the text of a ``points`` attribute into coordinate pairs.

    Commas and whitespace both separate numbers.

    Parameters
    ----------
    text : str
        SVG points text such as ``"0,0 10,5"``.

    Returns
    -------
    list of tuple of float
        The ``(x, y)`` pairs in order.

    Raises
    ------
    ValueError
        If `text` contains an odd number of coordinates.

    Examples
    --------
    >>> from svgwriter.model.elements.shapes._base import parse_points
    >>> parse_points("0,0 10,5")
    [(0.0, 0.0), (10.0, 5.0)]
    """
    numbers = [float(n) for n in text.replace(",", " ").split()]
    if len(numbers) % 2:
        raise ValueError(f"points need an even number of coordinates, got {len(numbers)}")
    return list(zip(numbers[::2], numbers[1::2], strict=False))


class Shape(PathOperand, GraphicsElement, ABC, category=Category.SHAPE):
    """Base class for the basic shapes and paths.

    Every shape converts to a ``<path>`` (:meth:`to_path`) and supports the
    geometric operators of :class:`~svgwriter.model.elements.PathOperand`.
    ``shape + shape`` joins both outlines into one ``<path>`` (subpaths, not a
    boolean union) that keeps the left operand's attributes; ``shape + (dx, dy)``
    still moves, and ``shape + other_element`` still groups.

    Parameters
    ----------
    **kwargs
        Presentation, core and other SVG attributes in Python spelling.

    See Also
    --------
    Path : The general shape, built from path data.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.Rect(0, 0, 10, 5).to_path())
    '<path d="M0 0 H10 V5 H0 Z"/>'
    >>> str(svg.rect(0, 0, 4, 4, fill="red") + svg.circle(10, 2, 2))
    '<path d="M0 0 H4 V4 H0 Z M12 2 A2 2 0 0 1 8 2 A2 2 0 0 1 12 2 Z" fill="red"/>'
    """

    def _joinable(self, other: Shape) -> PathData:
        """*other*'s outline as drawn, in this shape's own coordinates, to append as subpaths."""
        data = other.outline()
        return data if self.matrix.is_identity else data.transformed(self.matrix.inverse())

    def _joined(self, other: Shape) -> Path:
        from ._path import Path

        result = self.clone() if isinstance(self, Path) else self.to_path()
        result.d = result.d + result._joinable(other)
        return result

    def __add__(self, other: Any) -> Any:
        """``a + b`` for two shapes: one ``<path>`` with both outlines; otherwise moves or groups as for elements."""
        return self._joined(other) if isinstance(other, Shape) else super().__add__(other)

    def __iadd__(self, other: Any) -> Any:
        """``a += b`` for two shapes: the joined ``<path>`` takes *a*'s place in its parent."""
        if not isinstance(other, Shape):
            return super().__iadd__(other)
        joined = self._joined(other)
        if self.parent is not None:
            replace_in_parent(self, joined)
        return joined

    @abstractmethod
    def _local_bbox(self) -> BBox | None:
        """Geometric bounding box in user units, ignoring stroke and transform.

        Returns
        -------
        BBox or None
            The box, or None when there is no geometry to measure (a path
            with no segments, a polyline with no points).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Circle(5, 5, 3).local_bbox
        BBox(x=2.0, y=2.0, width=6.0, height=6.0)
        """
