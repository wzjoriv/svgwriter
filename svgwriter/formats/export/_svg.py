"""
SVG and gzip-compressed SVGZ, out and in.
"""

from __future__ import annotations

import gzip
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from .._constants import PRIORITY_MARKUP, PRIORITY_MARKUP_DIALECT, SVG_ROOT_RE
from .._format import Format
from .._sniff import gunzip_head, text_head
from ._constants import (
    GZIP_MAGIC,
    ID_ATTRIBUTE_RE,
    SERIALIZE_OPTIONS,
    SPRITE_ID,
    SPRITE_ID_RE,
    SPRITE_PARTS,
    SVG_READ_OPTIONS,
    XML_TAG_RE,
)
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


def sprite(documents: Document | Sequence[Document], *, names: Sequence[str] | None = None, **options: Any) -> str:
    """One SVG holding each document as a ``<symbol>``: an icon sprite for ``<use href="sprite.svg#name"/>``.

    Every id in the sprite is unique: an id inside a symbol that another symbol's name or an id in an earlier
    symbol holds is renamed ``<id>-2``, ``<id>-3``, ..., and the references to it inside that symbol follow
    (``url(#id)``, ``href="#id"``, ``begin="id.click"``, ``aria-labelledby``).

    Parameters
    ----------
    documents : Document or sequence of Document
        The icons; each keeps its view box.
    names : sequence of str, optional
        The symbol name of each document, in order. Defaults to each document's root ``id``, and
        ``symbol-1``, ``symbol-2``, ... for documents without one.
    **options
        Serialization options, as for the ``svg`` format.

    Returns
    -------
    str
        The sprite's SVG source, styled by the first document's theme (one sheet for every symbol).

    Raises
    ------
    ValueError
        If *names* holds a different number of names than there are documents, or two symbols share a name.

    See Also
    --------
    svg_text : One document as SVG.

    Notes
    -----
    A project whose entry is a dict of page functions names each page, so ``formats = ["svg", "sprite"]``
    writes every icon on its own and the sprite with one symbol per name; the icon files stay as drawn.

    Examples
    --------
    >>> import svgwriter as svg
    >>> icon = svg.Document(24, 24)
    >>> _ = icon.circle(12, 12, 8, id="dot")
    >>> text = svg.Document.export_all([icon], "sprite", names=["dot"])
    >>> '<symbol id="dot" viewBox="0 0 24 24">' in text, 'id="dot-2"' in text
    (True, True)
    """
    from ...document import Document
    from ...model.elements.core import rename_ids
    from ...model.elements.structure import Symbol
    from ...model.theme.sheet import STYLE_ID

    pages = [documents] if isinstance(documents, Document) else list(documents)
    if names is not None and len(names) != len(pages):
        raise ValueError(f"sprite() takes one name per document: {len(pages)} documents, {len(names)} names")
    given = [str(name) for name in names] if names is not None else [str(page.root.get("id") or "") for page in pages]
    labels = _symbol_names(given)
    taken = set(labels)
    sheet = Document(theme=pages[0].theme if pages else None)
    sheet.root.set("width", None)
    sheet.root.set("height", None)
    for page, label in zip(pages, labels, strict=True):
        copy = Document.from_string(page.to_string(), "svg")
        content = [child.clone() for child in copy.root.children
                   if not isinstance(child, str) and child.get("id") != STYLE_ID]
        symbol = Symbol(*content, view_box=copy.root.get("viewBox"))
        nodes = [node for node in symbol.iter() if node is not symbol]
        rename_ids(symbol, nodes, taken)
        taken.update(str(node.get("id")) for node in nodes if node.get("id") is not None)
        symbol.set("id", label)
        sheet.add(symbol)
    return sheet.to_string(**options)


def read_sprite(data: bytes, *, page: int | None = 0, **options: Any) -> Document | list[Document]:
    """The icons of a sprite: each ``<symbol>`` as a document sized to its view box.

    Parameters
    ----------
    data : bytes
        The sprite's SVG.
    page : int, optional
        Zero-based index of the one symbol to read. Defaults to 0, the first; None reads every symbol.
    **options
        Passed to :meth:`~svgwriter.Document.from_string`.

    Returns
    -------
    Document or list of Document
        One document per symbol, its root ``id`` the symbol's (names :func:`sprite` made up are left out),
        holding the sprite's style sheet and definitions, when *page* is None; else the one document.

    Raises
    ------
    ValueError
        If the sprite has no ``<symbol>`` or no symbol *page*.

    See Also
    --------
    sprite : Write a sprite.

    Examples
    --------
    >>> import svgwriter as svg
    >>> icon = svg.Document(24, 24)
    >>> _ = icon.circle(12, 12, 8)
    >>> _ = icon.root.set("id", "dot")
    >>> [doc.root.get("id") for doc in read_sprite(svg.Document.export_all([icon], "sprite").encode(), page=None)]
    ['dot']
    """
    from ...model.elements.structure import Symbol

    sheet = read_svg(data, **options)
    symbols = [child for child in sheet.root.children if isinstance(child, Symbol)]
    shared = [child for child in sheet.root.children if not isinstance(child, (str, Symbol))]
    if not symbols:
        raise ValueError("the sprite has no <symbol>")
    chosen = symbols if page is None else symbols[page:page + 1] if 0 <= page < len(symbols) else []
    if not chosen:
        raise ValueError(f"symbol {page} out of range: the sprite has {len(symbols)}")
    icons = [_icon(symbol, shared, type(sheet)) for symbol in chosen]
    return icons if page is None else icons[0]



def is_sprite(data: bytes) -> bool:
    """Whether *data* is an icon sprite: an SVG whose root holds named ``<symbol>`` elements and only what they
    share (style sheets, definitions and the sprite's title), so a drawing that also uses its symbols is not one.

    Parameters
    ----------
    data : bytes
        File contents.

    Returns
    -------
    bool
        True for a sprite such as :func:`sprite` writes.

    Examples
    --------
    >>> is_sprite(b'<svg xmlns="http://www.w3.org/2000/svg"><symbol id="a"/><symbol id="b"/></svg>')
    True
    >>> is_sprite(b'<svg xmlns="http://www.w3.org/2000/svg"><symbol id="a"/><use href="#a"/></svg>')
    False
    """
    text = text_head(data, len(data))
    if text is None or SVG_ROOT_RE.match(text) is None:
        return False
    depth, symbols = 0, 0
    for tag in XML_TAG_RE.finditer(text):
        closing, name, empty = tag.groups()
        if name is None:
            continue
        if closing:
            depth -= 1
            continue
        local = name.rpartition(":")[2]
        if depth == 1:
            if local not in SPRITE_PARTS:
                return False
            symbols += local == "symbol" and ID_ATTRIBUTE_RE.search(tag.group()) is not None
        if not empty:
            depth += 1
    return symbols > 0

def _icon(symbol: Any, shared: list[Any], document: type[Document]) -> Document:
    """A sprite's symbol as its own *document*, with copies of the sprite's sheet and definitions."""
    box = symbol.get("viewBox")
    parts = [float(value) for value in str(box).replace(",", " ").split()] if box is not None else []
    icon = document(*parts[2:4], view_box=tuple(parts)) if len(parts) == 4 else document()
    for element in shared:
        icon.root.add(element.clone())
    for child in list(symbol.children):
        if not isinstance(child, str):
            symbol.remove(child)
            icon.root.add(child)
    name = str(symbol.get("id") or "")
    if name and SPRITE_ID_RE.fullmatch(name) is None:
        icon.root.set("id", name)
    return icon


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
    return Document.from_string(data, "svg", **options)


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


class SpriteFormat(Format, name="sprite", mime="image/x-svg-sprite+xml", extensions=(".sprite.svg",), binary=False, multipage=True,
                   interactive=True, animated=True, links=True, priority=PRIORITY_MARKUP_DIALECT,
                   write_options=SERIALIZE_OPTIONS, read_options=("page", *SVG_READ_OPTIONS)):
    def write(self, documents: Document | Sequence[Document], *, names: Sequence[str] | None = None,
              **options: Any) -> str:
        """One SVG holding each document as a ``<symbol>``: an icon sprite for ``<use href="sprite.svg#name"/>``."""
        return sprite(documents, names=names, **options)

    def read(self, data: bytes, *, page: int | None = 0, **options: Any) -> Document | list[Document]:
        """The icons of a sprite: each ``<symbol>`` as a document sized to its view box."""
        return read_sprite(data, page=page, **options)

    def recognizes(self, data: bytes) -> bool:
        """An SVG whose root holds only named ``<symbol>`` icons and what they share."""
        return is_sprite(data)


class SvgzFormat(Format, name="svgz", extensions=(".svgz",), interactive=True, animated=True,
                 links=True, write_options=SERIALIZE_OPTIONS):
    def write(self, document: Document, **options: Any) -> bytes:
        """Gzip-compressed SVG."""
        return svgz(document, **options)


def _symbol_names(given: Sequence[str]) -> list[str]:
    """The symbol names for *given* names: ``symbol-<position>`` for an empty one; ValueError for a shared name."""
    named = [name for name in given if name]
    shared = sorted({name for name in named if named.count(name) > 1})
    if shared:
        raise ValueError(f"two sprite symbols are named {shared[0]!r}; give each document its own name")
    labels: list[str] = []
    taken = set(named)
    for position, name in enumerate(given, 1):
        if not name:
            number = position
            while SPRITE_ID.format(number) in taken:
                number += len(given)
            name = SPRITE_ID.format(number)
        taken.add(name)
        labels.append(name)
    return labels
