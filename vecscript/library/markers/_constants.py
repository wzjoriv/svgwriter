"""
Constants for ``vecscript.library.markers``: the drawing box, default size and shape proportions.
"""

from __future__ import annotations

from typing import Final

from ..._internal._constants import ARROW_HEAD_ROLE, MARKER_STROKES

__all__ = ["BAR_WIDTH", "BOX", "CHEVRON_WIDTH", "CROW_FOOT_LENGTH", "DIAGRAM_SIZE", "FALLBACK_INK", "INSIDE_ROLE",
           "MARKER_SIZE", "OUTLINE_SHARE", "REF_DIGITS", "ROLE", "SWEEP_NOTCH"]

BOX: Final = 10.0
MARKER_SIZE: Final = MARKER_STROKES
DIAGRAM_SIZE: Final = 8.0
"""Default size, in stroke widths, of the markers of diagrams drawn on thin lines (hollow arrow, crow's foot)."""
BAR_WIDTH: Final = 2.0
CHEVRON_WIDTH: Final = 2.5
ROLE: Final = ARROW_HEAD_ROLE
FALLBACK_INK: Final = "black"
REF_DIGITS: Final = 4
"""Decimal places kept for where an arrowhead meets the line's end."""
INSIDE_ROLE: Final = "background"
"""Theme role of the inside of hollow markers: the page color, so the line does not show through."""
OUTLINE_SHARE: Final = 0.75
"""Thickness of a hollow marker's outline, a cross's bars and a crow's foot's prongs, in widths of the line."""
SWEEP_NOTCH: Final = 0.3
"""How far into the drawing box the notch of a swept arrowhead reaches."""
CROW_FOOT_LENGTH: Final = 16.0
"""Length of the crow's-foot drawing box, which is ``BOX`` high."""
