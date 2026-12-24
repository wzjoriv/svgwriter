"""
Constants of the format registry.
"""

from __future__ import annotations

import re
import zlib
from typing import Final

__all__ = [
    "BLOCK_COMMENT_RE",
    "BMP_HEADER_SIZES",
    "BMP_SNIFF_SIZE",
    "D2_LINE_RE",
    "D2_SNIFF_LINES",
    "DEFAULT_PAGE_OPTION",
    "DEFAULT_PRIORITY",
    "DOCX_PART",
    "DOT_RE",
    "DXF_COMMENT_CODE",
    "EPS_DOS_MAGIC",
    "EXCALIDRAW_RE",
    "EXTENSION_DOT",
    "FRONT_MATTER_RE",
    "GCODE_MODES",
    "GCODE_RE",
    "GEOJSON_RE",
    "GIF_MAGICS",
    "GZIP_WINDOW",
    "HPGL_RE",
    "HTML_RE",
    "ICNS_MAGIC",
    "MP4_BOX",
    "QUICKTIME_BRAND",
    "STILL_BRANDS",
    "DOCUMENT_MODULE",
    "VIDEO_IMPORTS",
    "WEBM_MAGIC",
    "ICO_HEADER_SIZE",
    "ICO_MAGIC",
    "JPEG_MAGIC",
    "MARKDOWN_RE",
    "MERMAID_DIRECTED",
    "MERMAID_DIRECTIONS",
    "MERMAID_KEYWORDS",
    "OPTION_REFERENCE",
    "READ_REPORT",
    "PDF_MAGIC",
    "PDF_WINDOW",
    "PLANTUML_RE",
    "PNM_RE",
    "POSTSCRIPT_MAGIC",
    "PPTX_PART",
    "PRIORITY_BINARY",
    "PRIORITY_DIAGRAM",
    "PRIORITY_FALLBACK",
    "PRIORITY_MARKUP",
    "PRIORITY_MARKUP_DIALECT",
    "PRIORITY_TEX",
    "PRIORITY_WEAK",
    "SNIFF_PREVIEW",
    "SNIFF_SIZE",
    "SVG_ROOT_RE",
    "TIFF_MAGICS",
    "TIKZ_RE",
    "TIKZ_SNIFF_SIZE",
    "WEBP_MAGIC",
    "WAYS",
    "WKT_RE",
    "XLSX_PART",
    "ZIP_MAGIC",
]

DEFAULT_PAGE_OPTION: Final = "page"
WAYS: Final = ("write", "read")
"""The methods of a format whose options are checked."""
OPTION_REFERENCE: Final = ":"
"""Separates module and object in a declared option reference (``"package.module:function"``)."""
READ_REPORT: Final = "reading {name}"
"""How the one report of what reading a file could not keep names the format."""
EXTENSION_DOT: Final = "."

# Detection priorities: higher is consulted first, so the most specific signature wins.
DEFAULT_PRIORITY: Final = 0
PRIORITY_BINARY: Final = 100
PRIORITY_MARKUP_DIALECT: Final = 90
"""Markup that is also valid in a general format (an icon sprite is SVG), asked before that format."""
PRIORITY_MARKUP: Final = 80
PRIORITY_TEX: Final = 60
PRIORITY_DIAGRAM: Final = 40
PRIORITY_WEAK: Final = -10
PRIORITY_FALLBACK: Final = -100

TIKZ_SNIFF_SIZE: Final = 65536
"""Bytes a TeX file is searched for TikZ: a preamble can be long."""
BMP_SNIFF_SIZE: Final = 26
ICO_HEADER_SIZE: Final = 6
D2_SNIFF_LINES: Final = 50
DXF_COMMENT_CODE: Final = "999"
PPTX_PART: Final = "ppt/presentation.xml"
DOCX_PART: Final = "word/document.xml"
XLSX_PART: Final = "xl/workbook.xml"
SNIFF_PREVIEW: Final = 24
"""Bytes of unrecognized data an error message quotes."""
SNIFF_SIZE: Final = 8192
"""Bytes of the head the text sniffers look at."""

JPEG_MAGIC: Final = b"\xff\xd8\xff"
GIF_MAGICS: Final = (b"GIF87a", b"GIF89a")
WEBP_MAGIC: Final = (b"RIFF", b"WEBP")
BMP_HEADER_SIZES: Final = frozenset({12, 40, 52, 56, 64, 108, 124})
TIFF_MAGICS: Final = (b"II*\x00", b"MM\x00*")
ICO_MAGIC: Final = b"\x00\x00\x01\x00"
ICNS_MAGIC: Final = b"icns"
MP4_BOX: Final = b"ftyp"
QUICKTIME_BRAND: Final = b"qt  "
STILL_BRANDS: Final = frozenset({b"heic", b"heix", b"heim", b"heis", b"mif1", b"msf1", b"avif", b"avis"})
"""``ftyp`` brands of still images (HEIF, AVIF) that share the MP4 container but are not video."""
WEBM_MAGIC: Final = b"\x1a\x45\xdf\xa3"
DOCUMENT_MODULE: Final = "svgwriter.document"
"""The module of ``Document``, which format checks look up rather than import (it sits a layer above)."""
VIDEO_IMPORTS: Final = "video-imports"
"""The folder in svgwriter's cache that holds video read from bytes."""
PDF_MAGIC: Final = b"%PDF-"
PDF_WINDOW: Final = 1024
POSTSCRIPT_MAGIC: Final = b"%!PS"
EPS_DOS_MAGIC: Final = b"\xc5\xd0\xd3\xc6"
ZIP_MAGIC: Final = b"PK\x03\x04"
GZIP_WINDOW: Final = 16 + zlib.MAX_WBITS
"""zlib window bits that read a gzip stream."""

PNM_RE: Final = re.compile(rb"\AP[1-6]\s+(?:#[^\n]*\n\s*)*\d+\s+\d+")
SVG_ROOT_RE: Final = re.compile(r"\A(?:\s|<\?xml[^>]*\?>|<!--.*?-->|<!DOCTYPE[^>\[]*(?:\[.*?\])?\s*>)*<(?:\w+:)?svg[\s>/]",
                                re.DOTALL)
HTML_RE: Final = re.compile(r"\A(?:\s|<!--.*?-->)*<(?:!doctype\s+html|html[\s>])", re.DOTALL | re.IGNORECASE)
EXCALIDRAW_RE: Final = re.compile(r'\A\s*\{.*?"type"\s*:\s*"excalidraw(?:/clipboard)?"', re.DOTALL)
"""An Excalidraw scene, or the elements Excalidraw copies (``"type": "excalidraw/clipboard"``)."""
GEOJSON_RE: Final = re.compile(
    r'\A\s*\{.*?"type"\s*:\s*"(?:FeatureCollection|Feature|GeometryCollection|(?:Multi)?(?:Point|LineString|Polygon))"',
    re.DOTALL)
"""A JSON object with a GeoJSON ``"type"``; asked after Excalidraw, whose scenes also hold ``"type"`` keys."""
WKT_RE: Final = re.compile(r"\A\s*(?:SRID=\d+;\s*)?(?:(?:MULTI)?(?:POINT|LINESTRING|POLYGON)|GEOMETRYCOLLECTION|LINEARRING)"
                           r"\s*(?:ZM?\s*|M\s*)?(?:\(|EMPTY\b)", re.IGNORECASE)
"""Well-known text: a geometry keyword, then its coordinates or ``EMPTY``."""
TIKZ_RE: Final = re.compile(r"\\begin\{tikzpicture\}|\\usepackage(?:\[[^\]]*\])?\{[^}]*\btikz\b[^}]*\}|\\tikz\b")
PLANTUML_RE: Final = re.compile(r"\A@start[a-z]+\b")
DOT_RE: Final = re.compile(r"\A(?:strict\s+)?(?:di)?graph\b[^{};]*\{", re.IGNORECASE)
GCODE_MODES: Final = ("mill", "laser")
"""The ``mode`` values of the G-code writer."""
GCODE_RE: Final = re.compile(r"\A(?:N\d+\s*)?[GM]\d+(?:\.\d+)?(?:\s|\(|;|$)", re.IGNORECASE)
HPGL_RE: Final = re.compile(r"\A(?:\x1b[.%E][^A-Z]*[A-Z]?)*(?:IN|DF)\s*;|\A(?:[A-Z]{2}[-\d.,\s]*;){3}")
MARKDOWN_RE: Final = re.compile(r"\A#{1,6}[ \t]+\S")
D2_LINE_RE: Final = re.compile(
    r"""\A(?:[\w."' -]+?(?:\s*(?:<->|->|<-|--)\s*[\w."' -]+?)*(?:\s*:\s*[^{}]*)?\s*\{?|\})\Z""")
MERMAID_KEYWORDS: Final = frozenset({
    "graph", "flowchart", "sequencediagram", "classdiagram", "classdiagram-v2", "statediagram", "statediagram-v2",
    "erdiagram", "journey", "gantt", "pie", "quadrantchart", "requirementdiagram", "gitgraph", "mindmap",
    "timeline", "sankey-beta", "xychart-beta", "block-beta", "packet-beta", "architecture-beta", "kanban",
    "c4context", "c4container", "c4component", "c4dynamic", "c4deployment", "zenuml",
})
MERMAID_DIRECTIONS: Final = frozenset({"TB", "TD", "BT", "RL", "LR"})
BLOCK_COMMENT_RE: Final = re.compile(r"/\*.*?\*/", re.DOTALL)
FRONT_MATTER_RE: Final = re.compile(r"\A\s*---\n.*?\n---[ \t]*\n", re.DOTALL)
MERMAID_DIRECTED: Final = frozenset({"graph", "flowchart"})
"""Mermaid keywords that DOT also starts with; they count only when a direction or nothing follows."""
