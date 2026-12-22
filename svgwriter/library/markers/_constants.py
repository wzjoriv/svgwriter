"""
Constants for ``svgwriter.library.markers``: the drawing box, default size and shape proportions.
"""

from __future__ import annotations

from typing import Final

from ..._internal._constants import ARROW_HEAD_ROLE, MARKER_STROKES

__all__ = ["BAR_WIDTH", "BOX", "CHEVRON_WIDTH", "FALLBACK_INK", "MARKER_SIZE", "REF_DIGITS", "ROLE"]

BOX: Final = 10.0
MARKER_SIZE: Final = MARKER_STROKES
BAR_WIDTH: Final = 2.0
CHEVRON_WIDTH: Final = 2.5
ROLE: Final = ARROW_HEAD_ROLE
FALLBACK_INK: Final = "black"
REF_DIGITS: Final = 4
"""Decimal places kept for where an arrowhead meets the line's end."""
