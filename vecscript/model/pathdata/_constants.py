"""
Constants for ``vecscript.model.pathdata``: defaults, tables and patterns.
"""

from __future__ import annotations

import math
from typing import Final

__all__ = [
    "ARC_FLAG_POSITIONS",
    "ARC_SAMPLES",
    "ARC_TURN_SPAN",
    "ARITY",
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
"""The instance field keeping a path's :meth:`~vecscript.model.pathdata.PathData.normalize` result (paths never change)."""
TEXTS: Final = "_texts"
"""The instance field keeping a path's :meth:`~vecscript.model.pathdata.PathData.svg_value` texts by ``(precision, compact)``."""

CURVE_SAMPLES: Final = 16
ARC_SAMPLES: Final = 32
ARC_TURN_SPAN: Final = 4
"""Half-turns either side of an extreme angle searched for its repeats inside an arc's sweep."""
CURVE_EPSILON: Final = 1e-12
"""Below this a curve coefficient counts as zero (the curve is of lower degree along that axis)."""
IMPLIED: Final = {"M": "L", "m": "l"}
SEPARATORS: Final = " \t\r\n,"
ARITY: Final = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
ARC_FLAG_POSITIONS: Final = (3, 4)
