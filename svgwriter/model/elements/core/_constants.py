"""
Constants for the element base: attribute tables, name checks, suggestions and preview sizes.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "FILTER_INPUTS",
    "COLOR_ATTRIBUTES",
    "COLOR_OPACITY",
    "HREF_ATTRIBUTES",
    "INLINE_STYLE",
    "GEOMETRY_PROPERTIES",
    "CONTAINER_SHORTCUTS",
    "INSTANCE_FIELDS",
    "JOINING",
    "LAZY_TAGS",
    "OPEN_PREFIXES",
    "PREVIEW_MIN_PIXELS",
    "PREVIEW_PADDING",
    "PREVIEW_SCALE",
    "REPR_WIDTH",
    "XML_NAME_RE",
]

CONTAINER_SHORTCUTS: Final = frozenset({"group", "link", "switch"})
"""The shortcuts that make containers, which ``doc.defaults()`` leaves alone so a style is not applied twice."""

JOINING: Final = {"line": None, "path": "elbow"}
"""The shortcuts that join two elements with a connector when given them, and the kind each draws by default
(None: straight only)."""

LAZY_TAGS: Final = {
    **dict.fromkeys(("animate", "animateColor", "animateMotion", "animateTransform", "mpath", "set"),
                    "svgwriter.model.elements.animation"),
    **dict.fromkeys(("altGlyph", "altGlyphDef", "altGlyphItem", "font", "font-face", "font-face-format",
                     "font-face-name", "font-face-src", "font-face-uri", "glyph", "glyphRef", "hkern",
                     "missing-glyph", "text", "textPath", "tref", "tspan", "vkern"),
                    "svgwriter.model.elements.text"),
}
"""Tags whose classes live in a package imported on first use (text and animation), with that package."""
HREF_ATTRIBUTES: Final = frozenset({"xlink:href"})
COLOR_OPACITY: Final = {
    "fill": "fill-opacity",
    "stroke": "stroke-opacity",
    "stop-color": "stop-opacity",
    "flood-color": "flood-opacity",
}
COLOR_ATTRIBUTES: Final = frozenset({*COLOR_OPACITY, "color", "lighting-color"})
XML_NAME_RE: Final = re.compile(r"^[A-Za-z_][\w.\-]*$")
OPEN_PREFIXES: Final = ("data-", "aria-", "inkscape:", "sodipodi:")
INSTANCE_FIELDS: Final = frozenset({"attributes", "children", "parent"})
GEOMETRY_PROPERTIES: Final = frozenset({"bbox"})
"""Measurement properties that are also SVG attribute names; elements without geometry raise for them."""

PREVIEW_PADDING: Final = 2.0
PREVIEW_SCALE: Final = 1.0
PREVIEW_MIN_PIXELS: Final = 200.0
REPR_WIDTH: Final = 120
INLINE_STYLE: Final = "display:inline-block;max-width:100%;overflow:auto;line-height:0"

FILTER_INPUTS: Final = ("in", "in2")
"""Filter primitive attributes that name another primitive's result."""
