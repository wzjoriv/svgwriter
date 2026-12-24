"""
SVG and gzip-compressed SVGZ, out and in.
"""

from __future__ import annotations

import gzip
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from .._constants import PRIORITY_MARKUP, SVG_ROOT_RE
from .._format import Format
from .._sniff import gunzip_head, text_head
from ._constants import GZIP_MAGIC, SERIALIZE_OPTIONS, SPRITE_ID, SVG_READ_OPTIONS
from ._cutter import cutter_svg, wants_cutter

if TYPE_CHECKING:
    from ...document import Document


def svg_text(document: Document, **options: Any) -> str:
    """SVG 1.1 text (links, ``<a>`` and ids preserved); options as :class:`~svgwriter.formats.io.SerializeOptions`.

    Parameters
    ----------
    document : Document
        The document to serialize.
    **options
        Serialization options.

    Returns
    -------
    str
        The SVG source.

    See Also
    --------
    svgz : The gzip-compressed form.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Document(4, 4).export("svg").startswith("<?xml")
    True
    """
    if wants_cutter(options):
        return cutter_svg(document, **options)
    return document.to_string(**options)


def svgz(document: Document, **options: Any) -> bytes:
    """Gzip-compressed SVG.

    Parameters
    ----------
    document : Document
        The document to serialize.
    **options
        Serialization options, as for the ``svg`` format.

    Returns
    -------
    bytes
        A gzip stream (with a zero timestamp, so output is reproducible).

    See Also
    --------
    svg_text : The uncompressed form.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Document(4, 4).export("svgz")[:2] == bytes.fromhex("1f8b")
    True
    """
    return gzip.compress(svg_text(document, **options).encode("utf-8"), mtime=0)


def sprite(documents: Document | Sequence[Document], **options: Any) -> str:
    """One SVG holding each document as a ``<symbol>``: an icon sprite for ``<use href="sprite.svg#name"/>``.

    Parameters
    ----------
    documents : Document or sequence of Document
        The icons; each keeps its view box, and its root ``id`` names the symbol (``symbol-1``,
        ``symbol-2``, ... for documents without one).
    **options
        Serialization options, as for the ``svg`` format.

    Returns
    -------
    str
        The sprite's SVG source, styled by the first document's theme (one sheet for every symbol).

    See Also
    --------
    svg_text : One document as SVG.

    Notes
    -----
    A project whose entry is a dict of page functions names each page, so ``formats = ["svg", "sprite"]``
    writes every icon on its own and the sprite with one symbol per name.

    Examples
    --------
    >>> import svgwriter as svg
    >>> icon = svg.Document(24, 24)
    >>> _ = icon.circle(12, 12, 8)
    >>> _ = icon.root.set("id", "dot")
    >>> '<symbol id="dot" viewBox="0 0 24 24">' in svg.Document.export_all([icon], "sprite")
    True
    """
    from ...document import Document
    from ...model.elements.structure import Symbol
    from ...model.theme.sheet import STYLE_ID

    pages = [documents] if isinstance(documents, Document) else list(documents)
    sheet = Document(theme=pages[0].theme if pages else None)
    sheet.root.set("width", None)
    sheet.root.set("height", None)
    for index, page in enumerate(pages, 1):
        copy = Document.from_string(page.to_string())
        content = [child.clone() for child in copy.root.children
                   if not isinstance(child, str) and child.get("id") != STYLE_ID]
        name = page.root.get("id") or SPRITE_ID.format(index)
        sheet.add(Symbol(*content, id=name, view_box=copy.root.get("viewBox")))
    return sheet.to_string(**options)


def read_svg(data: bytes, **options: Any) -> Document:
    """SVG or gzip-compressed SVG.

    Parameters
    ----------
    data : bytes
        The file contents; gzip data is detected and decompressed.
    **options
        Passed to :meth:`~svgwriter.Document.from_string`.

    Returns
    -------
    Document
        The parsed document.

    See Also
    --------
    svg_text : Write SVG.

    Examples
    --------
    >>> import svgwriter as svg
    >>> data = svg.Document(4, 4).export("svgz")
    >>> svg.formats.reader(".svgz").read(data).root.tag
    'svg'
    """
    from ...document import Document

    if data[:2] == GZIP_MAGIC:
        data = gzip.decompress(data)
    return Document.from_string(data, **options)


class SvgFormat(Format, name="svg", mime="image/svg+xml", mimes=("image/x-inkscape-svg",), extensions=(".svg",), read_extensions=(".svgz",), binary=False,
                interactive=True, animated=True, links=True, priority=PRIORITY_MARKUP,
                write_options=SERIALIZE_OPTIONS, read_options=SVG_READ_OPTIONS):
    def write(self, document: Document, **options: Any) -> str:
        """SVG 1.1 text (links, ``<a>`` and ids preserved); options as :class:`~svgwriter.formats.io.SerializeOptions`."""
        return svg_text(document, **options)

    def read(self, data: bytes, **options: Any) -> Document:
        """SVG or gzip-compressed SVG."""
        return read_svg(data, **options)

    def recognizes(self, data: bytes) -> bool:
        """An ``<svg>`` root after the XML prolog, plain or gzip-compressed (SVGZ)."""
        head = gunzip_head(data)
        text = text_head(data if head is None else head)
        return text is not None and SVG_ROOT_RE.match(text) is not None


class SpriteFormat(Format, name="sprite", extensions=(".sprite.svg",), binary=False, multipage=True,
                   interactive=True, animated=True, links=True, write_options=SERIALIZE_OPTIONS):
    def write(self, documents: Document | Sequence[Document], **options: Any) -> str:
        """One SVG holding each document as a ``<symbol>``: an icon sprite for ``<use href="sprite.svg#name"/>``."""
        return sprite(documents, **options)


class SvgzFormat(Format, name="svgz", extensions=(".svgz",), interactive=True, animated=True,
                 links=True, write_options=SERIALIZE_OPTIONS):
    def write(self, document: Document, **options: Any) -> bytes:
        """Gzip-compressed SVG."""
        return svgz(document, **options)

