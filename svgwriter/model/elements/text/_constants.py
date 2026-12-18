"""
Constants for the text elements: font defaults, whitespace handling and grapheme clusters.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "QUARTER_TURN",
    "VERTICAL_ASCENT",
    "VERTICAL_CENTER",
    "VERTICAL_MODES",
    "BASELINE",
    "BASELINE_SHIFTS",
    "DEFAULT_FONT_FAMILY",
    "DEFAULT_FONT_SIZE",
    "DECORATION_OFFSETS",
    "DECORATION_THICKNESS",
    "GLYPH_PROPERTIES",
    "JOINING_RANGES",
    "NORMAL_SPACING",
    "PERCENT",
    "POSITION_NAMES",
    "REGIONAL_INDICATORS",
    "SPACING_AND_GLYPHS",
    "WHITESPACE_DEFAULT",
    "WHITESPACE_PRESERVE",
    "WORD_SEPARATOR",
    "ZWJ",
]

PERCENT: Final = 100.0
BASELINE: Final = "baseline"
VERTICAL_MODES: Final = frozenset({"tb", "tb-rl", "tb-lr", "vertical-rl", "vertical-lr"})
"""``writing-mode`` values that set text top to bottom."""
VERTICAL_ASCENT: Final = 0.88
"""Where an upright glyph's baseline sits below the top of its em box in vertical text, in ems."""
VERTICAL_CENTER: Final = 0.35
"""How far a turned glyph's baseline sits left of the column's centre, in ems (half its ascent minus descent)."""
QUARTER_TURN: Final = 90.0
BASELINE_SHIFTS: Final = {BASELINE: 0.0, "sub": -0.3, "super": 0.4}
"""``baseline-shift`` keywords as fractions of the font size (positive raises): the subscript and superscript
offsets common fonts declare."""
POSITION_NAMES: Final = ("x", "y", "dx", "dy", "rotate")
DEFAULT_FONT_FAMILY: Final = "sans-serif"
DEFAULT_FONT_SIZE: Final = 16.0
NORMAL_SPACING: Final = "normal"
WORD_SEPARATOR: Final = " "
SPACING_AND_GLYPHS: Final = "spacingAndGlyphs"
WHITESPACE_PRESERVE: Final = {10: " ", 13: " ", 9: " "}
WHITESPACE_DEFAULT: Final = {10: None, 13: None, 9: " "}
ZWJ: Final = "‍"
JOINING_RANGES: Final = (
    (0xFE00, 0xFE0F), (0xE0100, 0xE01EF),  # variation selectors
    (0x1F3FB, 0x1F3FF),  # emoji skin tones
    (0xE0020, 0xE007F),  # emoji tag sequences
    (0x20E3, 0x20E3),  # combining keycap
)
REGIONAL_INDICATORS: Final = (0x1F1E6, 0x1F1FF)
DECORATION_THICKNESS: Final = 1 / 14
"""Thickness of a ``text-decoration`` line, in em."""
DECORATION_OFFSETS: Final = {"underline": 0.12, "line-through": -0.3, "overline": -0.8}
"""Centre of each ``text-decoration`` line below (positive) or above the baseline, in em."""
GLYPH_PROPERTIES: Final = frozenset({"paint-order"})
"""Properties beyond the SVG 1.1 presentation attributes that text outlines carry from their run."""
