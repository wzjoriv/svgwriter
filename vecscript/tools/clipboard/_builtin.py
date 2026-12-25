"""
The built-in clipboard entries: SVG, Office drawing data, PDF, EMF, PNG and the other pictures, HTML, text, and
the Excalidraw and draw.io data.

Entries for file formats name only their slots; the Formats write and read them. Excalidraw's clipboard JSON
wraps the Excalidraw export, draw.io's clipboard text is the draw.io export with ``container="clipboard"``, and
HTML, text and the Office drawing data have writers of their own.
"""

from __future__ import annotations

import base64
import html
import json
from typing import Any

from ...document import Document
from ...model.elements.structure import Title
from ._constants import (
    DRAWIO_MIME,
    EMF_LINUX,
    EMF_MIME,
    EXCALIDRAW_CLIPBOARD,
    EXCALIDRAW_FILE_MIME,
    EXCALIDRAW_MIME,
    GVML_FORMAT,
    HTML_FORMAT,
    INKSCAPE_MACOS,
    INKSCAPE_MIME,
    RANK_EMF,
    RANK_HTML,
    RANK_INKSCAPE,
    RANK_OFFICE,
    RANK_PDF,
    RANK_PICTURE,
    RANK_PNG,
    RANK_SCENE,
    RANK_SVG,
    RANK_TEXT,
    TEXT_NAMES,
)
from ._format import CLIPBOARD_FORMATS, ClipboardFormat

__all__ = ["OFFICE_MIME"]

OFFICE_MIME = "application/x-office-drawing"
"""The MIME type vecscript gives Office drawing data (Office has none; Windows calls it ``Art::GVML ClipFormat``)."""


def _office(source: Any) -> bytes | None:
    """PowerPoint's drawing data for a document, which pastes as editable shapes."""
    from ._gvml import gvml

    return gvml(source) if isinstance(source, Document) else None


def _html(source: Any) -> bytes | None:
    """An ``<img>`` holding the PNG, which rich-text editors and mail clients paste as a picture."""
    if not isinstance(source, Document):
        return None
    picture = base64.b64encode(source.export("png")).decode("ascii")  # type: ignore[arg-type]
    titles = [child for child in source.root.children if isinstance(child, Title)]
    words = "".join(part for part in titles[0].children if isinstance(part, str)) if titles else ""
    alt = html.escape(words.strip() or "drawing", quote=True)
    width, height = source.root.width, source.root.height
    size = f' width="{float(width):g}" height="{float(height):g}"' if width and height else ""
    return f'<img src="data:image/png;base64,{picture}" alt="{alt}"{size}>'.encode()


def _text(source: Any) -> bytes:
    """The text itself, or a document's SVG markup."""
    return (source if isinstance(source, str) else source.to_string()).encode("utf-8")


def _excalidraw(data: bytes) -> bytes:
    """Excalidraw's clipboard JSON around the scene's elements and image files, which it pastes as its own shapes."""
    scene = json.loads(data)
    payload: dict[str, Any] = {"type": EXCALIDRAW_CLIPBOARD, "elements": scene["elements"]}
    if scene.get("files"):
        payload["files"] = scene["files"]
    return json.dumps(payload).encode("utf-8")


def _register(entry: ClipboardFormat) -> None:
    CLIPBOARD_FORMATS._add_builtin(entry.mime, entry)


_TEXT_SLOT = {"windows": TEXT_NAMES["windows"], "macos": TEXT_NAMES["macos"], "linux": TEXT_NAMES["linux"]}

_register(ClipboardFormat("image/svg+xml", macos=("public.svg-image",), rank=RANK_SVG))
_register(ClipboardFormat(INKSCAPE_MIME, windows=(INKSCAPE_MIME,), macos=(INKSCAPE_MACOS,), rank=RANK_INKSCAPE,
                          platforms=()))
_register(ClipboardFormat(OFFICE_MIME, windows=(GVML_FORMAT,), linux=(), write=_office, rank=RANK_OFFICE,
                          platforms=("windows",)))
_register(ClipboardFormat("application/pdf", windows=("PDF", "Portable Document Format"), macos=("com.adobe.pdf",),
                          rank=RANK_PDF, platforms=("macos",)))
_register(ClipboardFormat(EMF_MIME, windows=("CF_ENHMETAFILE",), linux=EMF_LINUX, rank=RANK_EMF, platforms=()))
_register(ClipboardFormat("image/png", windows=("PNG", "CF_DIBV5"), macos=("public.png",), rank=RANK_PNG))
for _mime, _windows, _macos in (("image/jpeg", ("JFIF", "image/jpeg"), ("public.jpeg",)),
                                ("image/tiff", ("CF_TIFF", "TIFF", "image/tiff"), ("public.tiff",)),
                                ("image/gif", ("GIF", "image/gif"), ("com.compuserve.gif",)),
                                ("image/webp", ("image/webp",), ("org.webmproject.webp",))):
    _register(ClipboardFormat(_mime, windows=_windows, macos=_macos, rank=RANK_PICTURE, platforms=()))
_register(ClipboardFormat("text/html", windows=(HTML_FORMAT,), macos=("public.html",), write=_html, rank=RANK_HTML))
_register(ClipboardFormat("text/plain", **_TEXT_SLOT, write=_text, rank=RANK_TEXT))
_register(ClipboardFormat(EXCALIDRAW_MIME, **_TEXT_SLOT, format=EXCALIDRAW_FILE_MIME, wrap=_excalidraw,
                          rank=RANK_SCENE, platforms=()))
_register(ClipboardFormat(DRAWIO_MIME, **_TEXT_SLOT, options={"container": "clipboard"}, rank=RANK_SCENE,
                          platforms=()))
