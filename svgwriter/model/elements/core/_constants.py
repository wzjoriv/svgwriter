"""
Constants for the element base: attribute tables, name checks, suggestions and preview sizes.
"""

from __future__ import annotations

import inspect
import re
from typing import Final

__all__ = [
    "FILTER_INPUTS",
    "COLOR_ATTRIBUTES",
    "COLOR_OPACITY",
    "HREF_ATTRIBUTES",
    "ID_LIST_ATTRIBUTES",
    "GEOMETRY_PROPERTIES",
    "CONTAINER_SHORTCUTS",
    "INSTANCE_FIELDS",
    "JOINING",
    "KEYWORD_KINDS",
    "LAZY_TAGS",
    "MOVES",
    "NON_NEGATIVE_ATTRIBUTES",
    "OPEN_PREFIXES",
    "PREVIEW_MIN_PIXELS",
    "PREVIEW_PADDING",
    "PREVIEW_SCALE",
    "REPR_WIDTH",
    "SWITCH_ATTRIBUTES",
    "XML_NAME_RE",
]

NON_NEGATIVE_ATTRIBUTES: Final = frozenset({"width", "height", "r", "rx", "ry"})
"""Sizes and radii, for which SVG makes a negative value an error on every element that has them."""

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
SWITCH_ATTRIBUTES: Final = {"stitchTiles": ("stitch", "noStitch")}
"""Attributes whose two keywords a bool picks: True writes the first, False the second."""
XML_NAME_RE: Final = re.compile(r"^[A-Za-z_][\w.\-]*$")
OPEN_PREFIXES: Final = ("data-", "aria-", "inkscape:", "sodipodi:")
INSTANCE_FIELDS: Final = frozenset({"attributes", "children", "parent"})
MOVES: Final = frozenset({"matrix"})
"""Properties whose writes only move an element: the shape generation stays (shapes keep their own boxes)."""
KEYWORD_KINDS: Final = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
"""The parameter kinds a keyword argument can fill."""
GEOMETRY_PROPERTIES: Final = frozenset({"bbox"})
"""Measurement properties that are also SVG attribute names; elements without geometry raise for them."""

PREVIEW_PADDING: Final = 8.0
PREVIEW_SCALE: Final = 1.0
PREVIEW_MIN_PIXELS: Final = 200.0
REPR_WIDTH: Final = 120

FILTER_INPUTS: Final = ("in", "in2")
"""Filter primitive attributes that name another primitive's result."""

ID_LIST_ATTRIBUTES: Final = frozenset({"aria-activedescendant", "aria-controls", "aria-describedby", "aria-details",
                                       "aria-errormessage", "aria-flowto", "aria-labelledby", "aria-owns"})
"""Attributes holding bare ids (a space-separated list), which follow when those ids are renamed."""
