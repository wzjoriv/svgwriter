"""
Constants for batches: the matrix layout and the attributes whose values are lists.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "CHANNEL_MAX",
    "COLOR_ATTRIBUTES",
    "DEFAULT_DOT_SIZE",
    "EXACT_INTEGER",
    "HALF",
    "IDENTITY_ROW",
    "LIST_VALUED",
    "MATRIX_SIZE",
    "OPACITY_FOR",
    "RGB",
    "RGBA",
]

CHANNEL_MAX: Final = 255
RGB: Final = 3
RGBA: Final = 4
HALF: Final = 0.5
MATRIX_SIZE: Final = 6
IDENTITY_ROW: Final = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
DEFAULT_DOT_SIZE: Final = 2.0
EXACT_INTEGER: Final = 2.0**53
"""Floats below this are written as integers through int64 without loss."""

COLOR_ATTRIBUTES: Final = frozenset({"fill", "stroke", "stop-color", "flood-color", "lighting-color", "color"})
OPACITY_FOR: Final = {"fill": "fill-opacity", "stroke": "stroke-opacity"}
"""Where the alpha of an RGBA color column goes."""

LIST_VALUED: Final = frozenset({"stroke-dasharray", "points", "values", "keyTimes", "keySplines", "rotate", "dx", "dy",
                                "x", "y", "kernelMatrix", "tableValues", "filterRes"})
"""Attributes whose scalar value is itself a list, so a list there is one value for every item."""
