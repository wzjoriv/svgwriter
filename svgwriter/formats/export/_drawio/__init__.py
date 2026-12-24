"""
draw.io (diagrams.net) diagrams, out and in: ``.drawio`` files, and the diagram inside a ``.drawio.svg`` or ``.drawio.png``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Literal

from ..._constants import PRIORITY_MARKUP
from ..._format import Format
from ..._sniff import text_head
from .._fallback import FALLBACK_DPI, Fallback
from ._codec import holds_diagram
from ._constants import CONTAINERS, DRAWIO_RE, ENCODED_MODEL

if TYPE_CHECKING:
    from ....document import Document

__all__: list[str] = []

Container = Literal["xml", "svg", "png", "clipboard"]


def drawio(document: Document | Sequence[Document], *, compressed: bool = False, container: Container = "xml",
           fallback: Fallback = "image", dpi: float = FALLBACK_DPI) -> str | bytes:
    """A draw.io diagram with one page per drawing, every shape, line, text and picture an editable cell.

    Rectangles and ellipses stay draw.io rectangles and ellipses; any other outline becomes a shape of its own
    (an inline stencil) that keeps its curves and still takes draw.io's fill, line and resize; open straight
    lines become lines. A connector joining two drawn shapes (``doc.line(a, b)``) becomes an edge glued to
    them, with its arrowheads; a text centered on a shape becomes that shape's label; groups of shapes become
    draw.io groups, layers layers, links links.

    Parameters
    ----------
    document : Document or sequence of Document
        The drawing, or several (one page each).
    compressed : bool, optional
        Compress each page, as older draw.io versions write. Defaults to False.
    container : {"xml", "svg", "png", "clipboard"}, optional
        A ``.drawio`` file, an SVG or PNG picture of the first page carrying the diagram (which draw.io
        opens for editing and everything else shows as a picture), or the first page as the text draw.io
        pastes. Defaults to "xml"; ``.drawio.svg`` and ``.drawio.png`` choose the pictures.
    fallback : {"image", "drop"}, optional
        What happens to elements with filters or masks: ``"image"`` embeds a picture, ``"drop"`` keeps
        their shapes without the effect. Defaults to "image".
    dpi : float, optional
        Resolution of those pictures. Defaults to 192.

    Returns
    -------
    str or bytes
        The file; bytes for a PNG.

    See Also
    --------
    read_drawio : Read a diagram back.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(120, 50)
    >>> start = doc.rect(5, 10, 40, 30, rx=4, fill="#dae8fc", stroke="#6c8ebf")
    >>> end = doc.circle(start.bbox.right + 50, 25, 15, fill="#d5e8d4", stroke="#82b366")
    >>> _ = doc.line(start, end, stroke="black", marker_end="arrow")
    >>> text = doc.export("drawio")
    >>> "<mxfile" in text, "endArrow=block" in text
    (True, True)
    """
    from ._write import to_drawio

    return to_drawio(document, compressed=compressed, container=container, fallback=fallback, dpi=dpi)


def read_drawio(data: bytes, *, page: int | None = 0) -> Document | list[Document]:
    """A draw.io diagram as native SVG: shapes, text, pictures and connectors glued to their shapes.

    Parameters
    ----------
    data : bytes
        A ``.drawio`` file, a ``.drawio.svg`` or ``.drawio.png``, or draw.io's clipboard text.
    page : int or None, optional
        Zero-based page, or None for every page. Defaults to 0.

    Returns
    -------
    Document or list of Document
        The page, or every page.

    See Also
    --------
    drawio : Write a diagram.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 40)
    >>> _ = doc.line(doc.rect(0, 10, 20, 20), doc.rect(80, 10, 20, 20), stroke="black")
    >>> back = svg.Document.from_string(doc.export("drawio"))
    >>> [type(element).__name__ for element in back]
    ['Rect', 'Rect', 'Connector']
    """
    from ._read import read_drawio as read

    return read(data, page=page)


class DrawioFormat(
    Format, name="drawio", mime="application/vnd.jgraph.mxfile", extensions=(".drawio", ".drawio.svg", ".drawio.png"), read_extensions=(".dio",),
    binary=False, multipage=True, links=True, priority=PRIORITY_MARKUP,
    extension_options={".drawio.svg": {"container": "svg"}, ".drawio.png": {"container": "png"}},
    limits={"container": CONTAINERS},
):
    def write(self, document: Document | Sequence[Document], *, compressed: bool = False,
              container: Container = "xml", fallback: Fallback = "image", dpi: float = FALLBACK_DPI) -> Any:
        """draw.io diagram: editable shapes, connectors glued to them, text, pictures, one page per drawing."""
        return drawio(document, compressed=compressed, container=container, fallback=fallback, dpi=dpi)

    def read(self, data: bytes, *, page: int | None = 0) -> Document | list[Document]:
        """draw.io diagram as native shapes, text, pictures and connectors."""
        return read_drawio(data, page=page)

    def recognizes(self, data: bytes) -> bool:
        """An ``<mxfile>`` or ``<mxGraphModel>`` root, draw.io's URL-encoded clipboard text, or a PNG holding a diagram."""
        if holds_diagram(data):
            return True
        text = text_head(data)
        return text is not None and (DRAWIO_RE.match(text) is not None or text.lstrip().startswith(ENCODED_MODEL))
