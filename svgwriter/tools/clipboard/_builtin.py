"""
The built-in clipboard formats: SVG, Office drawing data, PDF, PNG and the other pictures, HTML and text.

Writers reuse the exporters (``doc.to_string()``, ``doc.export("png")``, the PowerPoint writer) and converters
reuse the readers (:meth:`Document.from_string <svgwriter.Document.from_string>`, the pixel decoder).
"""

from __future__ import annotations

import base64
import html
from typing import Any

from ...document import Document
from ...model.elements.structure import Image, Title
from ._constants import (
    GVML_FORMAT,
    HTML_FORMAT,
    RANK_HTML,
    RANK_OFFICE,
    RANK_PDF,
    RANK_PICTURE,
    RANK_PNG,
    RANK_SVG,
    RANK_TEXT,
)
from ._format import CLIPBOARD_FORMATS, ClipboardFormat

__all__ = ["OFFICE_MIME"]

OFFICE_MIME = "application/x-office-drawing"
"""The MIME type svgwriter gives Office drawing data (Office has none; Windows calls it ``Art::GVML ClipFormat``)."""


def _drawing(write: Any) -> Any:
    """A writer that takes documents only (a ``str`` does not fit the format)."""
    def wrapped(source: Any) -> bytes | None:
        return write(source) if isinstance(source, Document) else None

    return wrapped


def _svg(document: Document) -> bytes:
    return document.to_string().encode("utf-8")


def _office(document: Document) -> bytes:
    from ._gvml import gvml

    return gvml(document)


def _pdf(document: Document) -> bytes:
    return document.export("pdf")  # type: ignore[return-value]


def _png(document: Document) -> bytes:
    return document.export("png")  # type: ignore[return-value]


def _html(document: Document) -> bytes:
    """An ``<img>`` holding the PNG, which rich-text editors and mail clients paste as a picture."""
    picture = base64.b64encode(_png(document)).decode("ascii")
    titles = [child for child in document.root.children if isinstance(child, Title)]
    words = "".join(part for part in titles[0].children if isinstance(part, str)) if titles else ""
    alt = html.escape(words.strip() or "drawing", quote=True)
    width, height = document.root.width, document.root.height
    size = f' width="{float(width):g}" height="{float(height):g}"' if width and height else ""
    return f'<img src="data:image/png;base64,{picture}" alt="{alt}"{size}>'.encode()


def _text(source: Any) -> bytes:
    return (source if isinstance(source, str) else source.to_string()).encode("utf-8")


def _decode(data: bytes) -> str:
    return data.decode("utf-8-sig", "replace").rstrip("\x00")


def _document(format: str | None) -> Any:
    def read(data: bytes) -> Document:
        return Document.from_string(data.rstrip(b"\x00"), format)

    return read


def _image(data: bytes) -> Image:
    return Image._decoded(data)


def _register(entry: ClipboardFormat) -> None:
    CLIPBOARD_FORMATS._add_builtin(entry.mime, entry)


_register(ClipboardFormat("image/svg+xml", macos=("public.svg-image",), write=_drawing(_svg),
                          converts={Document: _document("svg"), str: _decode}, rank=RANK_SVG))
_register(ClipboardFormat(OFFICE_MIME, windows=(GVML_FORMAT,), linux=(), write=_drawing(_office), rank=RANK_OFFICE,
                          platforms=("windows",)))
_register(ClipboardFormat("application/pdf", windows=("PDF", "Portable Document Format"), macos=("com.adobe.pdf",),
                          write=_drawing(_pdf), converts={Document: _document("pdf")}, rank=RANK_PDF,
                          platforms=("macos",)))
_register(ClipboardFormat("image/png", windows=("PNG", "CF_DIBV5"), macos=("public.png",), write=_drawing(_png),
                          converts={Image: _image, Document: _document(None)}, rank=RANK_PNG))
for _mime, _windows, _macos in (("image/jpeg", ("JFIF", "image/jpeg"), ("public.jpeg",)),
                                ("image/tiff", ("CF_TIFF", "TIFF", "image/tiff"), ("public.tiff",)),
                                ("image/gif", ("GIF", "image/gif"), ("com.compuserve.gif",)),
                                ("image/webp", ("image/webp",), ("org.webmproject.webp",))):
    _register(ClipboardFormat(_mime, windows=_windows, macos=_macos,
                              converts={Image: _image, Document: _document(None)}, rank=RANK_PICTURE))
_register(ClipboardFormat("text/html", windows=(HTML_FORMAT,), macos=("public.html",), write=_drawing(_html),
                          converts={str: _decode}, rank=RANK_HTML))
_register(ClipboardFormat("text/plain", windows=("CF_UNICODETEXT",), macos=("public.utf8-plain-text",),
                          linux=("text/plain;charset=utf-8", "UTF8_STRING", "text/plain", "STRING"), write=_text,
                          converts={str: _decode, Document: _document(None)}, rank=RANK_TEXT))
