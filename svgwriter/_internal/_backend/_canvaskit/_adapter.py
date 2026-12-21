"""
The few CanvasKit calls the wrapper makes, on plain Python data, so a stand-in can replace CanvasKit in tests.

Paths cross as CanvasKit's flat command lists (``[verb, x, y, ...]``, see :data:`VERB_SIZES`) plus a fill type,
0 for winding and 1 for even-odd. Everything else about paths lives on the Python side.
"""

from __future__ import annotations

from typing import Final, Protocol

__all__ = ["CLOSE", "CONIC", "CUBIC", "LINE", "MOVE", "QUAD", "VERB_SIZES", "Adapter", "Commands", "Contour", "Shape"]

MOVE: Final = 0
LINE: Final = 1
QUAD: Final = 2
CONIC: Final = 3
CUBIC: Final = 4
CLOSE: Final = 5
VERB_SIZES: Final = {MOVE: 2, LINE: 2, QUAD: 4, CONIC: 5, CUBIC: 6, CLOSE: 0}
"""How many numbers follow each verb in a command list; a conic's weight comes last."""

Commands = list[float]
Shape = tuple[Commands, int]
"""A path's commands and its fill type."""


class Contour(Protocol):
    """One measured contour of a path."""

    def length(self) -> float:
        """The contour's length."""
        ...

    def is_closed(self) -> bool:
        """Whether the contour ends with a close."""
        ...

    def pos_tan(self, distance: float) -> tuple[float, float, float, float]:
        """The point and unit tangent at *distance*, clamped to the contour."""
        ...

    def segment(self, start: float, stop: float) -> Commands:
        """The piece from *start* to *stop*, starting with a move."""
        ...


class Adapter(Protocol):
    """The CanvasKit operations the wrapper delegates."""

    def arc(self, start: tuple[float, float], rx: float, ry: float, rotation: float, large: bool, sweep: bool,
            end: tuple[float, float]) -> Commands:
        """The commands an SVG arc from *start* to *end* adds after the current point."""
        ...

    def combine(self, first: Shape, second: Shape, operation: int) -> Shape | None:
        """The boolean *operation* (in ``PathOp`` order) of two shapes, or None when it fails."""
        ...

    def simplify(self, shape: Shape) -> Shape | None:
        """The shape as non-overlapping contours, or None when it fails."""
        ...

    def as_winding(self, shape: Shape) -> Shape | None:
        """The shape rewritten to fill the same area with the winding rule, or None when it fails."""
        ...

    def tight_bounds(self, shape: Shape) -> tuple[float, float, float, float]:
        """The left, top, right and bottom of the curves themselves."""
        ...

    def contains(self, shape: Shape, x: float, y: float) -> bool:
        """Whether ``(x, y)`` is filled."""
        ...

    def stroke(self, shape: Shape, width: float, cap: int, join: int, miter: float,
               precision: float) -> Commands | None:
        """The outline a stroke paints (caps and joins in ``Paint`` order), or None when it fails."""
        ...

    def contours(self, shape: Shape, force_closed: bool, precision: float) -> list[Contour]:
        """The contours with a length, in order."""
        ...
