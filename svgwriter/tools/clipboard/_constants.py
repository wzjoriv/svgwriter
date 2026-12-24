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
"""Standard formats whose data is a GDI handle rather than memory; listed, and read as nothing except
``CF_ENHMETAFILE``, whose metafile the Windows backend reads as EMF bytes."""

SYNTHESIZED: Final = frozenset({"CF_TEXT", "CF_OEMTEXT", "CF_LOCALE", "CF_BITMAP", "CF_DIB"})
"""Formats Windows makes up from others (text from Unicode text, bitmaps from ``CF_DIBV5``); not listed."""

HTML_FORMAT: Final = "HTML Format"
TEXT_NAMES: Final = {"windows": ("CF_UNICODETEXT",), "macos": ("public.utf8-plain-text",),
                     "linux": ("text/plain;charset=utf-8", "UTF8_STRING", "text/plain", "STRING")}
"""The plain-text slot on each system, which the Excalidraw and draw.io clipboard data travel in too."""
INKSCAPE_MIME: Final = "image/x-inkscape-svg"
INKSCAPE_MACOS: Final = "org.inkscape.svg"
EXCALIDRAW_MIME: Final = "application/vnd.excalidraw.clipboard+json"
"""Excalidraw's name for its clipboard data; on the system clipboard it travels as plain text."""
EXCALIDRAW_FILE_MIME: Final = "application/vnd.excalidraw+json"
"""The MIME type of the ``.excalidraw`` scene file, whose export the clipboard JSON wraps."""
EXCALIDRAW_CLIPBOARD: Final = "excalidraw/clipboard"
"""The ``type`` of the JSON Excalidraw copies and pastes."""
EMF_MIME: Final = "image/emf"
EMF_LINUX: Final = ("image/x-emf", "image/emf")
"""The names Inkscape and LibreOffice give metafiles on the Linux clipboard."""
RANK_EMF: Final = 75
DRAWIO_MIME: Final = "application/vnd.jgraph.mxfile"
"""draw.io's media type; its clipboard data travels as plain text."""
GVML_FORMAT: Final = "Art::GVML ClipFormat"

OPEN_ATTEMPTS: Final = 20
OPEN_PAUSE: Final = 0.05
"""Retries and the pause between them while another program holds the Windows clipboard (one second in all)."""

TOOL_TIMEOUT: Final = 10
"""Seconds a Linux clipboard program (``wl-copy``, ``xclip``) may take."""

PLATFORMS: Final = ("windows", "macos", "linux", "browser")
"""The systems a clipboard format names itself for; in the browser its name is its MIME type."""

BROWSER_FFI_MODULE: Final = "pyodide.ffi"
BROWSER_TEXT: Final = "text/plain"
BROWSER_WRITABLE: Final = frozenset({BROWSER_TEXT, "text/html", "image/png"})
"""The types every browser with ``ClipboardItem`` writes; others are asked with ``ClipboardItem.supports``."""
PASTE_INSTEAD: Final = "await svg.clipboard.paste_async()"
"""What to call where synchronous pasting cannot wait on the page."""

RANK_SVG: Final = 100
RANK_INKSCAPE: Final = 95
RANK_OFFICE: Final = 90
RANK_PDF: Final = 80
RANK_PNG: Final = 70
RANK_PICTURE: Final = 60
RANK_HTML: Final = 30
RANK_TEXT: Final = 10
RANK_SCENE: Final = 5
"""Below text: the plain-text slot the scene data shares is listed as ``text/plain``, and pasting finds the
format in it."""

TEXT_SUFFIXES: Final = ("+xml", "+json")
"""MIME type endings of text: their bytes also become a ``str``."""
MOVED_KEYWORDS: Final = {
    "converts": "pasting reads an entry through the Format with its MIME type (a Format with mime= and read), "
                "or through read= for content with no file format",
    "opt_in": "platforms=() writes an entry only when copy names it in formats=, and a system name entries share "
              "is read by the format its content shows",
}
"""Keywords ClipboardFormat no longer takes, with where their job went."""

THUMBNAIL: Final = 96
"""Largest side of the picture a pasted clip shows beside its format table."""
