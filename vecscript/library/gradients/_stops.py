"""
The direction of a linear gradient by angle.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ...model.color.color import Color, as_color
from ...model.color.colormap import direction
from ...model.elements import LinearGradient, Stop

if TYPE_CHECKING:
    from ...types import ColorLike

__all__ = ["linear", "palette_color"]


def linear(stops: Sequence[Stop], angle: float, **kwargs: Any) -> LinearGradient:
    """A bounding-box linear gradient running at *angle* degrees (0 left to right, 90 top to bottom)."""
    return LinearGradient(*stops, **{**direction(angle), **kwargs})


def palette_color(color: ColorLike | None, fallback: Color) -> Color:
    """*color*, or *fallback* when it is None."""
    return as_color(color) if color is not None else fallback
