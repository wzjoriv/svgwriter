"""
Constants for ``svgwriter.model.pathdata``: defaults, tables and patterns.
"""

from __future__ import annotations

import math
from typing import Final

__all__ = [
    "ARC_FLAG_POSITIONS",
    "ARC_SAMPLES",
    "ARC_TURN_SPAN",
    "ARITY",
    "BOX_POINTS",
    "CURVE_EPSILON",
    "CURVE_SAMPLES",
    "FULL_CIRCLE",
    "FULL_TURN",
    "IMPLIED",
    "NORMALIZED",
    "QUARTER_TURN",
    "SEPARATORS",
    "TEXTS",
]

FULL_TURN: Final = 2.0 * math.pi

FULL_CIRCLE: Final = 360.0
QUARTER_TURN: Final = 90.0

NORMALIZED: Final = "_normalized"
"""The instance field keeping a path's :meth:`~svgwriter.model.pathdata.PathData.normalize` result (paths never change)."""
TEXTS: Final = "_texts"
"""The instance field keeping a path's :meth:`~svgwriter.model.pathdata.PathData.svg_value` texts by ``(precision, compact)``."""

CURVE_SAMPLES: Final = 16
ARC_SAMPLES: Final = 32
ARC_TURN_SPAN: Final = 4
"""Half-turns either side of an extreme angle searched for its repeats inside an arc's sweep."""
CURVE_EPSILON: Final = 1e-12
"""Below this a curve coefficient counts as zero (the curve is of lower degree along that axis)."""
IMPLIED: Final = {"M": "L", "m": "l"}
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


def point_name(name: str) -> str:
    """*name* with ``centre`` and ``middle`` spelled ``center``, as :data:`BOX_POINTS` names it.

    Examples
    --------
    >>> from svgwriter.model.pathdata._constants import point_name
    >>> point_name("centre"), point_name("top_middle"), point_name("left")
    ('center', 'top_center', 'left')
    """
    return "_".join("center" if part in CENTER_SPELLINGS else part for part in name.split("_"))

SEPARATORS: Final = " \t\r\n,"
ARITY: Final = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
ARC_FLAG_POSITIONS: Final = (3, 4)
