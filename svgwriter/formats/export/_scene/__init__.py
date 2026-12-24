"""
Excalidraw scenes, out and in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..._constants import EXCALIDRAW_RE, PRIORITY_MARKUP
from ..._format import Format
from ..._sniff import text_head

if TYPE_CHECKING:
    from ....document import Document


def excalidraw(document: Document, **options: Any) -> str:
    """Excalidraw scene JSON: native shapes, arrows bound to them, text, images and links.

    Parameters
    ----------
    document : Document
        The document to convert.
    **options
        Keyword options of :func:`~svgwriter.formats.export._scene._write.to_excalidraw`.

    Returns
    -------
    str
        The scene as JSON text.

    See Also
    --------
    read_excalidraw : Read a scene back.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Document(4, 4).export("excalidraw").count("excalidraw") > 0
    True
    """
    from ._write import to_excalidraw

    return to_excalidraw(document, **options)


def read_excalidraw(data: bytes) -> Document:
    """Excalidraw scene JSON as native SVG shapes, connectors, text, images, groups and frames.

    Parameters
    ----------
    data : bytes
        The scene JSON, UTF-8 encoded.

    Returns
    -------
    Document
        The drawing as a document.

    See Also
    --------
    excalidraw : Write a scene.

    Examples
    --------
    >>> import svgwriter as svg
    >>> data = svg.Document(4, 4).export("excalidraw").encode()
    >>> svg.formats.reader(".excalidraw").read(data).root.tag
    'svg'
    """
    from ._read import read_excalidraw as read

    return read(data.decode("utf-8"))


class ExcalidrawFormat(
    Format, name="excalidraw", mime="application/vnd.excalidraw+json", extensions=(".excalidraw",), read_extensions=(".json",), binary=False,
    links=True, priority=PRIORITY_MARKUP,
    write_options=("svgwriter.formats.export._scene._write:to_excalidraw",),
):
    def write(self, document: Document, **options: Any) -> str:
        """Excalidraw scene JSON: native shapes, arrows bound to them, text, images and links."""
        return excalidraw(document, **options)

    def read(self, data: bytes) -> Document:
        """Excalidraw scene JSON as native SVG shapes, connectors, text, images, groups and frames."""
        return read_excalidraw(data)

    def recognizes(self, data: bytes) -> bool:
        """A JSON object whose ``"type"`` is ``"excalidraw"``."""
        text = text_head(data)
        return text is not None and EXCALIDRAW_RE.match(text) is not None
