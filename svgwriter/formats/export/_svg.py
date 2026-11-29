"""
SVG and gzip-compressed SVGZ, out and in.
"""

from __future__ import annotations

import gzip
from typing import TYPE_CHECKING, Any

from .._format import Format
from ._constants import GZIP_MAGIC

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
    >>> svg.export.export(svg.Document(4, 4), "svg").startswith("<?xml")
    True
    """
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
    >>> svg.export.export(svg.Document(4, 4), "svgz")[:2] == bytes.fromhex("1f8b")
    True
    """
    return gzip.compress(document.to_string(**options).encode("utf-8"), mtime=0)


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
    >>> data = svg.export.export(svg.Document(4, 4), "svgz")
    >>> svg.formats.reader(".svgz").read(data).root.tag
    'svg'
    """
    from ...document import Document

    if data[:2] == GZIP_MAGIC:
        data = gzip.decompress(data)
    return Document.from_string(data, **options)


class SvgFormat(Format, name="svg", extensions=(".svg",), read_extensions=(".svgz",), binary=False,
                interactive=True, animated=True, links=True):
    write = staticmethod(svg_text)
    read = staticmethod(read_svg)


class SvgzFormat(Format, name="svgz", extensions=(".svgz",), interactive=True, animated=True,
                 links=True):
    write = staticmethod(svgz)
