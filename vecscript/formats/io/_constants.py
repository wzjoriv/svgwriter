"""
Constants for ``vecscript.formats.io``: defaults, tables and patterns.
"""

from __future__ import annotations

import re
from typing import Final

from ..._internal._constants import SVG_NS, XLINK_NS, XML_NS

__all__ = [
    "CENTER_TOLERANCE",
    "CENTER_X",
    "CENTER_Y",
    "CHUNKS_PER_YIELD",
    "CSS_TYPE",
    "COMPONENT_SAVED",
    "COMPONENT_TOLERANCE",
    "DEFAULT_ENCODING",
    "DEVICE_MARKERS",
    "INK_SUFFIX",
    "PSEUDO_ATTRIBUTE_RE",
    "STYLESHEET_PI",
    "ICC_MEDIA_TYPE",
    "FOREIGN_PREFIX",
    "LEADING_ATTRIBUTES",
    "NAMESPACE_DECLARATION",
    "RANK",
    "STANDARD_NAMESPACES",
    "STANDARD_PREFIXES",
]

CHUNKS_PER_YIELD: Final = 64

DEFAULT_ENCODING = "utf-8"
DEVICE_MARKERS: Final = ("device-cmyk(", "icc-color(")
INK_SUFFIX: Final = "-ink"
ICC_MEDIA_TYPE: Final = "data:application/vnd.iccprofile"
FOREIGN_PREFIX = "ns"
LEADING_ATTRIBUTES: Final = (
    "id", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "width", "height", "rx", "ry", "fx", "fy",
    "d", "points", "viewBox", "offset",
)
RANK: Final = {name: index for index, name in enumerate(LEADING_ATTRIBUTES)}

CENTER_X: Final = "inkscape:transform-center-x"
CENTER_Y: Final = "inkscape:transform-center-y"
CENTER_TOLERANCE: Final = 1e-9
NAMESPACE_DECLARATION: Final = "xmlns"
COMPONENT_SAVED: Final = "_component_saved"
"""The instance field caching whether a component rebuilt the same, with what it was checked against."""
COMPONENT_TOLERANCE: Final = 0.005
"""How far a number in a rebuilt component may sit from the saved one and still match: half a step at the two
decimals the fingerprint keeps, compared by distance so values either side of a rounding boundary still agree."""
STANDARD_NAMESPACES: Final = (SVG_NS, XLINK_NS, XML_NS)
"""The namespaces a plain SVG keeps; everything else (Inkscape, Sodipodi, any other) is foreign."""
STANDARD_PREFIXES: Final = ("xlink", "xml")
"""The prefixes of the standard namespaces other than SVG itself."""

STYLESHEET_PI: Final = "xml-stylesheet"
"""The processing instruction that links a style sheet to an XML document."""
CSS_TYPE: Final = "text/css"
PSEUDO_ATTRIBUTE_RE: Final = re.compile(r"""([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
"""One pseudo-attribute of a processing instruction (``href="a.css"``)."""
