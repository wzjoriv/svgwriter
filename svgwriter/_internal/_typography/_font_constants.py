"""
Constants of font faces: CSS matching thresholds, OpenType axis tags, widths and file layout.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "FACES_KEPT",
    "FAMILY_IDENTIFIER",
    "AXIS_OPTICAL",
    "AXIS_SLANT",
    "AXIS_WEIGHT",
    "AXIS_WIDTH",
    "BASE64_MARKER",
    "BIDI_ARABIC_LETTER",
    "BIDI_ARABIC_NUMBER",
    "BIDI_EUROPEAN_NUMBER",
    "BIDI_LEFT",
    "BIDI_RIGHT",
    "BIDI_SPACING_MARK",
    "CFF_TABLES",
    "CHECKSUM_MAGIC",
    "COLLECTION_COUNT",
    "COLLECTION_COUNT_AT",
    "COLLECTION_OFFSETS_AT",
    "COLLECTION_TAG",
    "DATA_URI",
    "WEB_FONT_TAGS",
    "ENGLISH_US",
    "FACE_DESCRIPTOR",
    "FACE_RULE",
    "FACE_SOURCE",
    "FILE_URL",
    "FONT_FILE_SUFFIXES",
    "FONT_MIME",
    "HEAD_ADJUSTMENT",
    "INSTANCE_CACHE_FILES",
    "INSTANCE_DIGEST",
    "INSTANCE_FOLDER",
    "DEFAULT_EM",
    "KERNING_CACHE",
    "KERNING_FEATURES",
    "KERNING_OFF",
    "LIGATURE_FEATURES",
    "LIGATURE_KEYWORDS",
    "HEAD_TABLE",
    "MATCH_WEIGHT_HIGH",
    "MATCH_WEIGHT_LOW",
    "NAME_HEADER",
    "NAME_PAIRS",
    "NAME_PLATFORMS",
    "NAME_RECORD",
    "NAME_TABLE",
    "NORMAL_STRETCH",
    "OUTLINE_CACHE",
    "REGULAR_SUBFAMILY",
    "SFNT_CFF",
    "SFNT_CHECKSUM_MASK",
    "SFNT_HEADER",
    "SFNT_RECORD",
    "SFNT_TRUETYPE",
    "STANDALONE_SUFFIXES",
    "STYLES",
    "STYLE_ORDER",
    "SUBFAMILY_STYLES",
    "SUGGESTIONS",
    "TAG_BYTES",
    "WIDTH_PERCENT",
    "WORD_ALIGN",
]

MATCH_WEIGHT_LOW: Final = 400
MATCH_WEIGHT_HIGH: Final = 500
NORMAL_STRETCH: Final = 100.0
WIDTH_PERCENT: Final = {1: 50.0, 2: 62.5, 3: 75.0, 4: 87.5, 5: 100.0, 6: 112.5, 7: 125.0, 8: 150.0, 9: 200.0}
STYLES: Final = ("normal", "italic", "oblique")
FACES_KEPT: Final = "_document_faces"
"""The root attribute holding its read ``@font-face`` faces with the tree generation they were read at."""
STYLE_ORDER: Final = {
    "normal": ("normal", "oblique", "italic"),
    "italic": ("italic", "oblique", "normal"),
    "oblique": ("oblique", "italic", "normal"),
}
AXIS_WEIGHT: Final = "wght"
AXIS_WIDTH: Final = "wdth"
AXIS_SLANT: Final = "slnt"
AXIS_OPTICAL: Final = "opsz"
INSTANCE_FOLDER: Final = "font-instances"
"""Folder of the user cache holding static instances of variable fonts."""
INSTANCE_DIGEST: Final = 16
"""Bytes of the BLAKE2 digests naming cached instances."""
INSTANCE_CACHE_FILES: Final = 256
"""Instances kept on disk; the least recently used beyond this are removed."""
TAG_BYTES: Final = 4
KERNING_FEATURES: Final = {"liga": False, "clig": False, "dlig": False, "calt": False}
"""HarfBuzz features when reading pair kerning: everything browsers apply except what joins or swaps glyphs."""
KERNING_OFF: Final = "none"
"""The ``font-kerning`` value that turns kerning off (``auto`` and ``normal`` keep it on, as in browsers)."""
LIGATURE_FEATURES: Final = {"liga": True, "clig": True, "calt": True, "dlig": False, "hlig": False}
"""HarfBuzz ligature features of ``font-variant-ligatures: normal``: common and contextual on, the rest off."""
LIGATURE_KEYWORDS: Final = {
    "common-ligatures": {"liga": True, "clig": True}, "no-common-ligatures": {"liga": False, "clig": False},
    "discretionary-ligatures": {"dlig": True}, "no-discretionary-ligatures": {"dlig": False},
    "historical-ligatures": {"hlig": True}, "no-historical-ligatures": {"hlig": False},
    "contextual": {"calt": True}, "no-contextual": {"calt": False},
    "normal": {}, "none": {"liga": False, "clig": False, "calt": False, "dlig": False, "hlig": False},
}
"""What each ``font-variant-ligatures`` keyword changes in :data:`LIGATURE_FEATURES`."""
DEFAULT_EM: Final = 1000.0
"""Font units per em taken for a face that gives none."""
KERNING_CACHE: Final = 65536
"""Character pairs whose kerning is kept per face; the cache starts over when it fills."""
OUTLINE_CACHE: Final = 16384
"""Glyph outlines kept in font units; the cache starts over when it fills."""
FONT_FILE_SUFFIXES: Final = frozenset({".ttf", ".otf", ".ttc", ".otc"})
STANDALONE_SUFFIXES: Final = frozenset({".ttf", ".otf"})
FONT_MIME: Final = {"truetype": "font/ttf", "opentype": "font/otf"}
CFF_TABLES: Final = frozenset({"CFF ", "CFF2"})
HEAD_TABLE: Final = "head"
HEAD_ADJUSTMENT: Final = slice(8, 12)
CHECKSUM_MAGIC: Final = 0xB1B0AFBA
SFNT_TRUETYPE: Final = 0x00010000
SFNT_CFF: Final = b"OTTO"
SFNT_HEADER: Final = ">4sHHHH"
SFNT_RECORD: Final = ">4sIII"
SFNT_CHECKSUM_MASK: Final = 0xFFFFFFFF
WORD_ALIGN: Final = 4
NAME_TABLE: Final = "name"
NAME_HEADER: Final = ">HHH"
NAME_RECORD: Final = ">HHHHHH"
NAME_PAIRS: Final = ((16, 17), (21, 22), (1, 2))
NAME_PLATFORMS: Final = (3, 0, 1)
ENGLISH_US: Final = 0x0409
REGULAR_SUBFAMILY: Final = "Regular"
SUBFAMILY_STYLES: Final = ("italic", "oblique")
COLLECTION_TAG: Final = b"ttcf"
COLLECTION_COUNT: Final = ">I"
COLLECTION_COUNT_AT: Final = 8
COLLECTION_OFFSETS_AT: Final = 12
"""Byte offset of the per-face table-directory offsets in a ``.ttc`` header."""
DATA_URI: Final = "data:"
BASE64_MARKER: Final = ";base64"
WEB_FONT_TAGS: Final = {b"wOFF": "fonttools", b"wOF2": "brotli"}
"""The signature of each web font format skia cannot read, and the capability that unpacks it (fontTools; brotli too for WOFF2)."""
SUGGESTIONS: Final = 3
FACE_RULE: Final = re.compile(r"@font-face\s*\{([^}]*)\}", re.IGNORECASE)
"""An ``@font-face`` block of a style sheet; group 1 is its declarations."""
FACE_DESCRIPTOR: Final = r"(?:^|;)\s*{}\s*:\s*([^;]+)"
"""Pattern of one ``@font-face`` descriptor, formatted with its name."""
FACE_SOURCE: Final = re.compile(r"url\(\s*([\"']?)(.*?)\1\s*\)", re.DOTALL)
"""A ``url(...)`` of an ``src`` descriptor; group 2 is the address."""
FILE_URL: Final = "file:"
BIDI_LEFT: Final = "L"
BIDI_RIGHT: Final = "R"
BIDI_ARABIC_LETTER: Final = "AL"
BIDI_EUROPEAN_NUMBER: Final = "EN"
BIDI_ARABIC_NUMBER: Final = "AN"
BIDI_SPACING_MARK: Final = "NSM"
"""Unicode bidirectional classes (``unicodedata.bidirectional``) the bidi resolution tells apart."""
FAMILY_IDENTIFIER: Final = re.compile(r"[A-Za-z_][\w-]*(?: [A-Za-z_][\w-]*)*")
"""A family name CSS reads without quotes: identifiers separated by single spaces."""
