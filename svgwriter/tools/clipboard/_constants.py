"""
Constants of the clipboard: Windows format numbers, timeouts and the built-in ranks.
"""

from __future__ import annotations

from typing import Final

CF_TEXT: Final = 1
CF_BITMAP: Final = 2
CF_METAFILEPICT: Final = 3
CF_OEMTEXT: Final = 7
CF_DIB: Final = 8
CF_PALETTE: Final = 9
CF_UNICODETEXT: Final = 13
CF_ENHMETAFILE: Final = 14
CF_HDROP: Final = 15
CF_LOCALE: Final = 16
CF_DIBV5: Final = 17

CF_NAMES: Final = {
    CF_TEXT: "CF_TEXT", CF_BITMAP: "CF_BITMAP", CF_METAFILEPICT: "CF_METAFILEPICT", 4: "CF_SYLK", 5: "CF_DIF",
    6: "CF_TIFF", CF_OEMTEXT: "CF_OEMTEXT", CF_DIB: "CF_DIB", CF_PALETTE: "CF_PALETTE", 10: "CF_PENDATA",
    11: "CF_RIFF", 12: "CF_WAVE", CF_UNICODETEXT: "CF_UNICODETEXT", CF_ENHMETAFILE: "CF_ENHMETAFILE",
    CF_HDROP: "CF_HDROP", CF_LOCALE: "CF_LOCALE", CF_DIBV5: "CF_DIBV5",
}
"""The standard Windows clipboard formats by number."""

HANDLE_FORMATS: Final = frozenset({CF_BITMAP, CF_METAFILEPICT, CF_PALETTE, CF_ENHMETAFILE})
"""Standard formats whose data is a GDI handle rather than memory; listed, but read as nothing."""

SYNTHESIZED: Final = frozenset({"CF_TEXT", "CF_OEMTEXT", "CF_LOCALE", "CF_BITMAP", "CF_DIB"})
"""Formats Windows makes up from others (text from Unicode text, bitmaps from ``CF_DIBV5``); not listed."""

HTML_FORMAT: Final = "HTML Format"
GVML_FORMAT: Final = "Art::GVML ClipFormat"

OPEN_ATTEMPTS: Final = 20
OPEN_PAUSE: Final = 0.05
"""Retries and the pause between them while another program holds the Windows clipboard (one second in all)."""

TOOL_TIMEOUT: Final = 10
"""Seconds a Linux clipboard program (``wl-copy``, ``xclip``) may take."""

PLATFORMS: Final = ("windows", "macos", "linux", "browser")
"""The systems a clipboard format names itself for; in the browser its name is its MIME type."""

RANK_SVG: Final = 100
RANK_OFFICE: Final = 90
RANK_PDF: Final = 80
RANK_PNG: Final = 70
RANK_PICTURE: Final = 60
RANK_HTML: Final = 30
RANK_TEXT: Final = 10

THUMBNAIL: Final = 96
"""Largest side of the picture a pasted clip shows beside its format table."""
