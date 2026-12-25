"""
Font faces, font sources, glyph outlines and color glyph shapes behind the typeface and text operations.
"""

from __future__ import annotations

from ._color_glyphs import color_group
from ._emoji_layers import color_glyph_items, emoji_layers
from ._faces import Face, FaceMetrics, css_family
from ._glyphs import GlyphBox, layout_glyphs
from ._sources import family_of, installed_faces, load, load_face

__all__ = [
    "Face",
    "FaceMetrics",
    "GlyphBox",
    "color_glyph_items",
    "color_group",
    "css_family",
    "emoji_layers",
    "family_of",
    "installed_faces",
    "layout_glyphs",
    "load",
    "load_face",
]
