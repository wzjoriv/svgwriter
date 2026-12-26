"""
Document fonts: the ``@font-face`` rules of a document's style sheets, resolvable while it is drawn.
"""

from __future__ import annotations

import base64
import hashlib
import io
import re
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .._backend import lazy_backend
from .._constants import FONT_CACHE
from .._generation import shape_generation
from ._font_constants import (
    BASE64_MARKER,
    DATA_URI,
    FACE_DESCRIPTOR,
    FACE_RULE,
    FACE_SOURCE,
    FACES_KEPT,
    FILE_URL,
    STYLES,
    WEB_FONT_TAGS,
)
from ._font_match import FaceStyle, describe

if TYPE_CHECKING:
    import skia as sk

    from ...model.elements.core import Element
else:
    sk = lazy_backend(globals(), "measuring text")

__all__ = ["DocumentFaces", "document_faces", "document_fonts", "face_rules"]


@dataclass(frozen=True)
class DocumentFaces:
    """The faces a document declares, by lowercase family, and a key naming them for caches."""

    key: tuple[str, ...] = ()
    families: dict[str, list[tuple[Any, FaceStyle]]] = field(default_factory=dict)


NO_FACES: DocumentFaces = DocumentFaces()
DOCUMENT_FACES: ContextVar[DocumentFaces | None] = ContextVar("vecscript_document_faces", default=None)
"""The faces of the document being drawn; None outside :func:`document_fonts`."""
FACES_ROOT: ContextVar[Element | None] = ContextVar("vecscript_document_faces_root", default=None)
"""The root whose faces are in effect, so a nested block for it does not read its style sheets again."""


def document_faces() -> DocumentFaces:
    """The faces of the document being drawn."""
    return DOCUMENT_FACES.get() or NO_FACES


def _descriptor(block: str, name: str) -> str | None:
    match = re.search(FACE_DESCRIPTOR.format(re.escape(name)), block, re.IGNORECASE)
    return match.group(1).strip() if match else None


def face_rules(css: str) -> list[tuple[str, list[str], str | None, str | None]]:
    """``(family, urls, weight, style)`` of every ``@font-face`` rule in *css*.

    Parameters
    ----------
    css : str
        A style sheet.

    Returns
    -------
    list of tuple
        The family name, the ``url()`` addresses of ``src`` in order, and the ``font-weight`` and
        ``font-style`` descriptors (None when absent).

    Examples
    --------
    >>> face_rules('@font-face { font-family: "A"; src: url(a.ttf); font-weight: 700 }')
    [('A', ['a.ttf'], '700', None)]
    """
    rules = []
    for match in FACE_RULE.finditer(css):
        block = match.group(1)
        family = _descriptor(block, "font-family")
        if family:
            rules.append((family.strip("'\" "), [found.group(2).strip() for found in FACE_SOURCE.finditer(block)],
                          _descriptor(block, "font-weight"), _descriptor(block, "font-style")))
    return rules


def _weight(value: str | None) -> tuple[float, float] | None:
    if value is None:
        return None
    from ._fonts import font_weight

    numbers = [float(font_weight(part)) for part in value.split()]
    return (min(numbers), max(numbers)) if numbers else None


def _read(address: str, folder: str | None) -> bytes | None:
    """The bytes a font address names: a decoded ``data:`` URL or a local file; None for anything else."""
    import urllib.parse
    import urllib.request

    if address.startswith(DATA_URI):
        header, _, payload = address.partition(",")
        try:
            return base64.b64decode(payload) if header.endswith(BASE64_MARKER) else urllib.parse.unquote_to_bytes(payload)
        except ValueError:
            return None
    if address.startswith(FILE_URL):
        path = Path(urllib.request.url2pathname(urllib.parse.urlparse(address).path))
    elif "://" in address:
        return None
    else:
        path = Path(urllib.parse.unquote(address))
        if not path.is_absolute() and folder is not None:
            path = Path(folder) / path
    return path.read_bytes() if path.is_file() else None


@lru_cache(maxsize=FONT_CACHE)
def _load(address: str, folder: str | None) -> tuple[Any, str] | None:
    """The skia typeface and content digest of a font address, or None when it cannot be read."""
    blob = _read(address, folder)
    if blob and blob[:4] in WEB_FONT_TAGS:
        blob = _unpacked(blob)
    if not blob:
        return None
    typeface = sk.Typeface.MakeFromData(sk.Data.MakeWithCopy(blob))
    if typeface is None:
        return None
    return typeface, hashlib.blake2b(blob, digest_size=16).hexdigest()


def _unpacked(blob: bytes) -> bytes | None:
    """The OpenType font inside a WOFF or WOFF2 file, which skia cannot read; None (with a warning) without fontTools."""
    from .._platform import missing

    try:
        from fontTools.ttLib import TTFont

        font = TTFont(io.BytesIO(blob))
        font.flavor = None
        unpacked = io.BytesIO()
        font.save(unpacked)
    except ImportError:
        warnings.warn(str(missing(WEB_FONT_TAGS[blob[:4]], "reading WOFF and WOFF2 fonts")), stacklevel=2)
        return None
    except Exception:
        return None
    return unpacked.getvalue()


def _faces(root: Element) -> DocumentFaces:
    """The faces of *root*'s style sheets, read again only once the tree has changed."""
    marker = shape_generation()
    kept = root.__dict__.get(FACES_KEPT)
    if kept is not None and kept[0] is marker:
        return kept[1]
    faces = _read_faces(root)
    root.__dict__[FACES_KEPT] = (marker, faces)
    return faces


def _read_faces(root: Element) -> DocumentFaces:
    from ...model.elements.structure import StyleTag

    source = root.__dict__.get("_source_path")
    folder = str(Path(source).parent) if source else None
    key: list[str] = []
    families: dict[str, list[tuple[Any, FaceStyle]]] = {}
    for sheet in root.find_all(StyleTag):
        for family, urls, weight, style in face_rules(sheet.css):
            loaded = next((found for found in (_load(url, folder) for url in urls) if found is not None), None)
            if loaded is None:
                continue
            typeface, digest = loaded
            shown = next((word for word in (style or "").lower().split()[:1] if word in STYLES), None)
            families.setdefault(family.lower(), []).append((typeface, describe(typeface, _weight(weight), shown)))
            key.append(f"{family.lower()}:{digest}:{weight}:{shown}")
    return DocumentFaces(tuple(key), families)


@contextmanager
def document_fonts(root: Element) -> Iterator[None]:
    """Make the ``@font-face`` faces of *root*'s style sheets resolvable for the block.

    ``data:`` URLs, file paths relative to the document's file and ``file:`` URLs are read; other
    addresses are skipped. A document face wins over a registered or installed family of the same
    name, and only while this document is drawn or measured. The faces are in effect even when there are
    none, and a block nested in one for the same root keeps them, so the texts of a document being drawn
    or laid out do not each read its style sheets again.

    Parameters
    ----------
    root : Element
        The document's root.

    Yields
    ------
    None

    Examples
    --------
    >>> import vecscript as vs
    >>> doc = vs.Document(10, 10)
    >>> with document_fonts(doc.root):
    ...     document_faces().families
    {}
    """
    if FACES_ROOT.get() is root:
        yield
        return
    token, held = DOCUMENT_FACES.set(_faces(root)), FACES_ROOT.set(root)
    try:
        yield
    finally:
        FACES_ROOT.reset(held)
        DOCUMENT_FACES.reset(token)
