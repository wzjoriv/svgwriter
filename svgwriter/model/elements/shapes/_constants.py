"""
Constants for the shape elements: the empty point list, and regular-polygon defaults.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from ...._internal._lazy import lazy_numpy

if TYPE_CHECKING:
    import numpy as np
else:
    np = lazy_numpy(globals())

__all__ = ["DEFAULT_SIDES", "FULL_CIRCLE", "empty_points"]

DEFAULT_SIDES: Final = 6
FULL_CIRCLE: Final = 360.0


def empty_points() -> np.ndarray:
    """A read-only ``(0, 2)`` array: the points of a shape with none."""
    points = np.zeros((0, 2))
    points.flags.writeable = False
    return points
