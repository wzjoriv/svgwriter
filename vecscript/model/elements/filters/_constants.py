"""
Constants for the filter primitives: color-matrix size, luma weights and the filter operators.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ALPHA_ONLY",
    "COLOR_MATRIX_SIZE",
    "CONVOLVE_ORDER",
    "DEFAULT_BLEND_MODE",
    "DEFAULT_REGION",
    "ELEMENT_HINT",
    "LUMA_BLUE",
    "LUMA_GREEN",
    "LUMA_RED",
    "OPERATOR_HINT",
    "SOURCE_ALPHA",
    "SUBREGION",
]

COLOR_MATRIX_SIZE: Final = 20
CONVOLVE_ORDER: Final = 3
"""SVG's default ``order`` of an ``feConvolveMatrix``."""
LUMA_RED: Final = 0.2126
LUMA_GREEN: Final = 0.7152
LUMA_BLUE: Final = 0.0722
DEFAULT_BLEND_MODE: Final = "screen"
OPERATOR_HINT: Final = "filters combine with >> (chain), + (layer) and | (blend; .blend(mode=) for other modes)"
SUBREGION: Final = ("x", "y", "width", "height")
SOURCE_ALPHA: Final = "SourceAlpha"
ALPHA_ONLY: Final = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0)
"""``feColorMatrix`` values keeping only the alpha channel, in black: ``SourceAlpha`` of any input."""
ELEMENT_HINT: Final = "to draw an element through a filter use el.filtered(f), or el.filter = f"
DEFAULT_REGION: Final = ("-10%", "-10%", "120%", "120%")
