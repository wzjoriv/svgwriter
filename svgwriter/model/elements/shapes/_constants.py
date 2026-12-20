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

__all__ = ["CONNECTOR_LABEL_GAP", "CONNECTOR_LOOP", "CONNECTOR_REACH", "CONNECTOR_REFINE", "CONNECTOR_SAMPLES", "CONNECTOR_SIDES",
           "DEFAULT_SIDES", "FULL_CIRCLE", "empty_points"]

DEFAULT_SIDES: Final = 6
FULL_CIRCLE: Final = 360.0


def empty_points() -> np.ndarray:
    """A read-only ``(0, 2)`` array: the points of a shape with none."""
    points = np.zeros((0, 2))
    points.flags.writeable = False
    return points

CONNECTOR_LABEL_GAP: Final = 4.0
"""Space between a connector and its label."""
CONNECTOR_LOOP: Final = 16.0
"""How far an elbow runs out past both ends when they face the same way."""
CONNECTOR_REACH: Final = 0.5
"""A curved connector's control points lie this fraction of the end-to-end distance out from each end."""
CONNECTOR_SAMPLES: Final = 32
"""Points tried along a ray when finding where it leaves a shape's outline."""
CONNECTOR_REFINE: Final = 8
"""Halvings that settle the outline crossing between two tried points."""
CONNECTOR_SIDES: Final = {"left": (-1.0, 0.0), "center_left": (-1.0, 0.0), "right": (1.0, 0.0),
                          "center_right": (1.0, 0.0), "top": (0.0, -1.0), "top_center": (0.0, -1.0),
                          "bottom": (0.0, 1.0), "bottom_center": (0.0, 1.0)}
"""The way a line leaves each side port."""
