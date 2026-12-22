"""
Constants for ``svgwriter._document``: defaults, tables and patterns.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "SHARP_RENDERING",
    "BUILTIN_SIZES",
    "CLOSEPOLY",
    "CURVE4",
    "EFFECT_DPI",
    "EFFECT_PIXELS",
    "GRADIENT_PIXELS",
    "GUIDE_HORIZONTAL",
    "GUIDE_VERTICAL",
    "HEADING_LEVELS",
    "IDENTIFIER_SEPARATORS",
    "LANDSCAPE_SUFFIX",
    "LINETO",
    "MATPLOTLIB_CAPS",
    "MATPLOTLIB_FONTS",
    "MATPLOTLIB_JOINS",
    "PAINTS",
    "MOVETO",
    "POINTS_PER_INCH",
    "PORTRAIT_SUFFIX",
    "SVG_SUFFIX",
    "RASTER_REPRS",
    "SVGCANVAS_FEATURE",
]

RASTER_REPRS: Final = ("_repr_png_", "_repr_jpeg_")
HEADING_LEVELS: Final = 6
"""Heading levels ``doc.heading`` takes; the theme roles ``heading.1`` to ``heading.6``."""

MOVETO: Final = 1
LINETO: Final = 2
CURVE4: Final = 4
CLOSEPOLY: Final = 79
"""matplotlib path codes."""
POINTS_PER_INCH: Final = 72.0
"""matplotlib sizes (line widths, font sizes) are in points."""
PAINTS: Final = ("fill", "stroke")
"""The paint properties of a shape, in the order SVG paints them."""

MATPLOTLIB_FONTS: Final = "matplotlib-fonts"
"""Folder of the user cache holding the font files handed to matplotlib."""

MATPLOTLIB_CAPS: Final = {"butt": "butt", "round": "round", "square": "projecting"}
MATPLOTLIB_JOINS: Final = {"miter": "miter", "miter-clip": "miter", "arcs": "miter", "round": "round",
                           "bevel": "bevel"}
GRADIENT_PIXELS: Final = 256
"""Longest side of the image a gradient fill becomes in matplotlib."""
EFFECT_DPI: Final = 192.0
"""Resolution of the pictures filters and masks become in matplotlib."""
EFFECT_PIXELS: Final = 4096
"""Most pixels across the page those pictures may take, whatever the resolution."""

IDENTIFIER_SEPARATORS: Final = re.compile(r"\W+")

LANDSCAPE_SUFFIX: Final = "-landscape"
PORTRAIT_SUFFIX: Final = "-portrait"

BUILTIN_SIZES: Final = {
    "a0": ("841mm", "1189mm"),
    "a1": ("594mm", "841mm"),
    "a2": ("420mm", "594mm"),
    "a3": ("297mm", "420mm"),
    "a4": ("210mm", "297mm"),
    "a5": ("148mm", "210mm"),
    "a6": ("105mm", "148mm"),
    "letter": ("8.5in", "11in"),
    "legal": ("8.5in", "14in"),
    "tabloid": ("11in", "17in"),
    "business-card": ("3.5in", "2in"),
    "slide-16:9": (1280, 720),
    "slide-4:3": (960, 720),
    "video-720p": (1280, 720),
    "video-1080p": (1920, 1080),
    "instagram-post": (1080, 1080),
    "instagram-portrait": (1080, 1350),
    "instagram-story": (1080, 1920),
    "og-image": (1200, 630),
    "youtube-thumbnail": (1280, 720),
    "favicon": (32, 32),
    "apple-touch-icon": (180, 180),
    "icon": (512, 512),
    "phone": (360, 760),
    "desktop": (1280, 800),
    "tablet": (820, 1180),
    "laptop": (1440, 900),
}

GUIDE_HORIZONTAL: Final = 0.0
GUIDE_VERTICAL: Final = 90.0

SVG_SUFFIX: Final = ".svg"
"""The extension ``Document.save`` writes as SVG text without the format registry."""
SHARP_RENDERING: Final = frozenset({"pixelated", "crisp-edges", "optimizeSpeed"})
"""``image-rendering`` values that keep enlarged pixels sharp (nearest sampling)."""
SVGCANVAS_FEATURE: Final = "svgcanvas"
"""The backend feature (``Backend.features``) reading a skia picture back as SVG needs."""
