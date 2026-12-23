"""
Constants of color glyphs: font tables, COLR paint handling, the emoji component and the fallback emoji font.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BITMAP_TABLES",
    "COLOR_TABLE_CACHE",
    "COLR_TABLE",
    "DRAWING_FACE_CACHE",
    "EMOJI_FONT_FAMILY",
    "EMOJI_FONT_FILE",
    "EMOJI_FONT_FOLDER",
    "EMOJI_FONT_LICENSE",
    "EMOJI_FONT_SHA256",
    "EMOJI_FONT_SIZE",
    "EMOJI_FONT_URL",
    "EMOJI_SIZE",
    "FOREGROUND_INDEX",
    "FREETYPE_FEATURE",
    "FULL_TURN",
    "GLYPH_ID_PREFIX",
    "OUTLINE_CACHE",
    "PNG_GRAPHIC",
    "SPREADS",
    "SVG_GLYPH_ID",
    "SWEEP_WEDGES_PER_TURN",
]

COLOR_TABLE_CACHE: Final = 16
"""Faces whose color tables are kept parsed at once."""
OUTLINE_CACHE: Final = 512
"""Color glyph outlines (union of their layers) kept at once."""
BITMAP_TABLES: Final = ("sbix", "CBDT")
COLR_TABLE: Final = "COLR"
DRAWING_FACE_CACHE: Final = 16
"""COLR faces kept reopened through the FreeType font manager, to draw their color glyphs."""
FREETYPE_FEATURE: Final = "freetype"
"""The backend feature of a FreeType font manager (``skia.FontMgr.New_Custom_Empty``)."""
FOREGROUND_INDEX: Final = 0xFFFF
"""The CPAL palette index that means the text's own color."""
GLYPH_ID_PREFIX: Final = "glyph"
"""Glyph names given to glyph ids when a face's tables are read on their own."""
SVG_GLYPH_ID: Final = "glyph{}"
"""The id of a glyph's element in an OpenType ``SVG `` document."""
PNG_GRAPHIC: Final = "png "
"""The ``sbix`` graphic type of PNG images."""
SPREADS: Final = {0: "pad", 1: "repeat", 2: "reflect"}
"""COLRv1 color line extend modes as SVG ``spreadMethod`` values."""
SWEEP_WEDGES_PER_TURN: Final = 90
"""Wedges a full-turn sweep gradient is cut into (4 degrees each)."""
FULL_TURN: Final = 360.0


EMOJI_SIZE: Final = 64.0
"""The default font size of ``svg.fonts.emoji``."""

EMOJI_FONT_FAMILY: Final = "Noto Color Emoji"
EMOJI_FONT_FILE: Final = "Noto-COLRv1.ttf"
EMOJI_FONT_URL: Final = ("https://raw.githubusercontent.com/googlefonts/noto-emoji/"
                         "e20cbc2bbec1926686be9f9bee7d1d2cfa1fea0e/2D/fonts/Noto-COLRv1.ttf")
"""Noto Color Emoji (COLRv1, release v2026-09-24-unicode18_0), pinned to its commit."""
EMOJI_FONT_SHA256: Final = "b8e25ea68db82f9e4d0aee921f4420be2be39887bd5c893a2ad98710531f9d0c"
EMOJI_FONT_SIZE: Final = 5_038_236
"""The file's size in bytes."""
EMOJI_FONT_FOLDER: Final = "fonts"
"""The folder of the downloaded font in svgwriter's cache."""
EMOJI_FONT_LICENSE: Final = "SIL Open Font License 1.1"
