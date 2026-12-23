"""
Constants for the draw.io (diagrams.net) writer and reader.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "ARROWS", "ARROW_SIZE", "CELL_ID", "CELL_ID_PREFIX", "CONTAINERS", "DEFAULT_FONT", "DEFAULT_FONT_SIZE", "DEFAULT_STROKE", "DRAWIO_RE",
    "EDGE_LABEL", "GEOMETRY_TOLERANCE", "HOST", "HTML_BREAK_RE", "HTML_TAG_RE", "LABEL_HEIGHT", "LABEL_TOLERANCE",
    "LINE_HEIGHT", "MIN_EXTENT", "MXFILE_RE", "PAGE_NAME", "PAGE_NAME_RE", "PERCENT", "RESERVED_IDS", "PNG_KEYWORD", "ROOT_ID", "LAYER_ID",
    "SHAPE_ELLIPSE", "SHAPE_IMAGE", "SHAPE_RHOMBUS", "SHAPE_RECT", "SHAPE_STENCIL", "SHAPE_TEXT", "TEXT_ASCENT", "URI_SAFE",
    "ENCODED_MODEL", "STENCIL_PREFIX",
]

HOST: Final = "svgwriter"
"""The ``host`` attribute of written ``<mxfile>`` elements."""
PAGE_NAME: Final = "Page-{number}"
"""The name of a written page whose document has no title."""
PAGE_NAME_RE: Final = re.compile(r"Page-\d+")
"""Page names draw.io and svgwriter make up, which reading does not turn into titles."""
ROOT_ID: Final = "0"
LAYER_ID: Final = "1"
"""The ids draw.io gives the root cell and the default layer."""
RESERVED_IDS: Final = (ROOT_ID, LAYER_ID)
"""Cell ids a written shape never takes, even when its element has one of them."""
CELL_ID: Final = "svgw-{number}"
"""The id of a written cell whose element has none of its own; reading leaves these ids out."""
CELL_ID_PREFIX: Final = CELL_ID.split("{")[0]
URI_SAFE: Final = "-_.!~*'()"
"""Characters JavaScript's ``encodeURIComponent`` leaves alone, which draw.io's compression and clipboard use."""
ENCODED_MODEL: Final = "%3CmxGraphModel%3E"
"""How draw.io's clipboard text starts: a URL-encoded ``<mxGraphModel>`` with no attributes."""
STENCIL_PREFIX: Final = "stencil("
PNG_KEYWORD: Final = "mxfile"
"""The PNG text chunk keyword under which draw.io keeps the diagram of a ``.drawio.png``."""
CONTAINERS: Final = ("xml", "svg", "png", "clipboard")
"""What a diagram is written as: a ``.drawio`` file, an SVG or a PNG holding it, or the text draw.io pastes."""

SHAPE_RECT: Final = "rect"
SHAPE_ELLIPSE: Final = "ellipse"
SHAPE_RHOMBUS: Final = "rhombus"
SHAPE_TEXT: Final = "text"
SHAPE_IMAGE: Final = "image"
SHAPE_STENCIL: Final = "stencil"

PERCENT: Final = 100.0
"""draw.io opacities run from 0 to 100."""
MIN_EXTENT: Final = 1.0
"""Smallest side of a written shape's box: draw.io skips stencils with an empty box."""
GEOMETRY_TOLERANCE: Final = 1e-3
"""Largest gap, in page units, between an outline's points and the rectangle or ellipse it is written as."""
LABEL_TOLERANCE: Final = 0.2
"""Largest offset of a text's center from a shape's center, as a share of the shape's box, to become its label."""
DEFAULT_FONT_SIZE: Final = 12.0
DEFAULT_FONT: Final = "Helvetica"
DEFAULT_STROKE: Final = "#000000"
LINE_HEIGHT: Final = 1.2
"""draw.io's line height, in font sizes."""
TEXT_ASCENT: Final = 0.9
"""Where draw.io sets the first baseline of a top-aligned label below its top, in font sizes."""
LABEL_HEIGHT: Final = LINE_HEIGHT
EDGE_LABEL: Final = "edgeLabel"
ARROW_SIZE: Final = 6.0
"""draw.io's default arrowhead size (``endSize``), in page units."""
ARROWS: Final = {"triangle": "block", "arrow": "open", "diamond": "diamond", "oval": "oval"}
"""draw.io arrowheads for the line ends a connector's markers are read as."""

DRAWIO_RE: Final = re.compile(r"\A(?:\s|<\?xml[^>]*\?>|<!--.*?-->)*<(?:mxfile|mxGraphModel)[\s>/]", re.DOTALL)
"""A draw.io file: an ``<mxfile>`` or a bare ``<mxGraphModel>`` (what draw.io copies)."""
MXFILE_RE: Final = re.compile(r"""\scontent\s*=\s*(["'])\s*(?:&lt;|<|%3C)(?:mxfile|mxGraphModel)""", re.IGNORECASE)
"""An SVG root carrying a draw.io diagram in its ``content`` attribute (a ``.drawio.svg``)."""
HTML_TAG_RE: Final = re.compile(r"<[^>]+>")
HTML_BREAK_RE: Final = re.compile(r"<br\s*/?>|</div>\s*<div[^>]*>|</p>\s*<p[^>]*>", re.IGNORECASE)
