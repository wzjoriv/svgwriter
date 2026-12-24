"""
Constants for the export package's shared helpers: flattening, text, HTML and SVG.
"""

from __future__ import annotations

import re
from typing import Final

from ...model.units.lengths import Unit

__all__ = [
    "PHYSICAL_UNITS",
    "QUOTE_RE",
    "BODY_SIZE",
    "BULLET",
    "BULLET_RE",
    "GZIP_MAGIC",
    "HEADING_RE",
    "HEADING_SIZES",
    "INDENT_PER_LEVEL",
    "INLINE_SPAN_RE",
    "INLINE_RE",
    "LINE_HEIGHT",
    "MARGIN",
    "NODE_TOLERANCE",
    "NUMBERED_RE",
    "PAGE",
    "SANS",
    "SCRIPT",
    "SPRITE_ID",
    "SPRITE_ID_RE",
    "SPRITE_PARTS",
    "ID_ATTRIBUTE_RE",
    "SERIALIZE_OPTIONS",
    "SVG_READ_OPTIONS",
    "GEO_MODULE",
    "CNC_MODULE",
    "CNC_READ_MODULE",
    "DXF_READ_MODULE",
    "DXF_WRITE_MODULE",
    "FCM_MODULE",
    "FCM_READ_MODULE",
    "SPACES_PER_LEVEL",
    "SVG_RE",
    "XML_TAG_RE",
]

SERIALIZE_OPTIONS: Final = ("options", "svgwriter.formats.io.options:SerializeOptions")
"""The write options of the SVG formats: a ready ``SerializeOptions`` or its fields."""
SVG_READ_OPTIONS: Final = ("strictness", "plain", "theme")
"""The read options of SVG, as :meth:`Document.from_string <svgwriter.Document.from_string>` takes them."""
NODE_TOLERANCE: Final = 1e-3
"""Largest gap, in page units, between an outline's points and the rectangle, ellipse or diamond it is taken for."""
GEO_MODULE: Final = "svgwriter.library.geo"
CNC_MODULE: Final = "svgwriter.formats.export._plotter._cnc"
CNC_READ_MODULE: Final = "svgwriter.formats.export._plotter._cnc_read"
DXF_READ_MODULE: Final = "svgwriter.formats.export._plotter._dxf_read"
DXF_WRITE_MODULE: Final = "svgwriter.formats.export._plotter._dxf_write"
FCM_MODULE: Final = "svgwriter.formats.export._plotter._fcm"
FCM_READ_MODULE: Final = "svgwriter.formats.export._plotter._fcm_read"

SVG_RE: Final = re.compile(r"<(/?)svg(?=[\s>/])[^>]*?(/?)>", re.I)
"""An ``<svg>`` start tag, end tag (group 1 ``/``) or empty tag (group 2 ``/``), for finding a whole inline SVG."""
PAGE: Final = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{ margin: 0; background: {background}; display: flex; justify-content: center; align-items: center;
  min-height: 100vh; }}
svg {{ max-width: 100vw; max-height: 100vh; height: auto; }}
{css}
</style>
</head>
<body>
{svg}
{script}</body>
</html>
"""
SCRIPT: Final = """<script>
const svgwriterHandlers = {handlers};
for (const [id, events] of Object.entries(svgwriterHandlers)) {{
  const element = document.getElementById(id);
  if (!element) continue;
  element.style.cursor = "pointer";
  for (const [event, code] of Object.entries(events)) {{
    element.addEventListener(event, new Function("event", code));
  }}
}}
</script>
"""
GZIP_MAGIC: Final = b"\x1f\x8b"
BODY_SIZE: Final = 16.0
LINE_HEIGHT: Final = 1.4
MARGIN: Final = 10.0
HEADING_SIZES: Final = {1: 32.0, 2: 26.0, 3: 22.0, 4: 19.0, 5: 17.0, 6: 16.0}
BULLET: Final = "• "
SANS: Final = "sans-serif"
HEADING_RE: Final = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
BULLET_RE: Final = re.compile(r"^(\s*)[-*+]\s+(.*)$")
NUMBERED_RE: Final = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
INLINE_SPAN_RE: Final = re.compile(r"\*\*(.+?)\*\*|__(.+?)__|(?<!!)\[([^\]]*)\]\([^)]*\)")
"""Bold spans (groups 1, 2) and links (group 3: the label) of a Markdown line."""
QUOTE_RE: Final = re.compile(r"^\s*>\s?(.*)$")
INLINE_RE: Final = re.compile(r"`([^`]*)`|\*([^*]+)\*|_([^_]+)_|!?\[([^\]]*)\]\([^)]*\)")
INDENT_PER_LEVEL: Final = 20.0
SPACES_PER_LEVEL: Final = 2

PHYSICAL_UNITS: Final = frozenset({Unit.MM, Unit.CM, Unit.IN, Unit.PT, Unit.PC})
"""Page size units that fix the printed size, so ``units_per_inch`` leaves them alone."""
SPRITE_ID: Final = "symbol-{}"
SPRITE_ID_RE: Final = re.compile(r"symbol-\d+")
"""The symbol names a sprite makes up for documents without a root ``id``."""
XML_TAG_RE: Final = re.compile(
    r"""<!--.*?-->|<!\[CDATA\[.*?\]\]>|<[?!][^>]*>|<(/?)([\w:.-]+)(?:[^>"']|"[^"]*"|'[^']*')*?(/?)>""",
    re.DOTALL)
"""A comment, CDATA section, prolog item or tag: group 1 ``/`` closes, 2 the name, 3 ``/`` self-closes."""
SPRITE_PARTS: Final = frozenset({"symbol", "style", "defs", "title", "desc", "metadata"})
"""What an icon sprite's root holds: its symbols and what they share."""
ID_ATTRIBUTE_RE: Final = re.compile(r"\sid\s*=")
"""An ``id`` attribute in a tag's text."""
