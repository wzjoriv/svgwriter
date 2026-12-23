"""
Office files through the optional ``pysvgwriter[office]`` extra: PowerPoint and Word shapes and text out and in, Excel pictures out.
"""

from __future__ import annotations

import importlib
import io
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ...._internal._constants import PX_PER_INCH
from ...._internal._platform import missing
from ....errors import OfficeExtraError
from ..._constants import DOCX_PART, PPTX_PART, PRIORITY_BINARY, XLSX_PART
from ..._format import Format
from ..._sniff import zip_names
from .._fallback import FALLBACK_DPI, Fallback, effect_scale
from ._constants import PICTURE_SCALE

if TYPE_CHECKING:
    from ....document import Document
    from ....types import View3DExport

__all__: list[str] = []


def require(module: str) -> Any:
    """Import *module* from the office extra, or explain how to install it."""
    try:
        return importlib.import_module(module)
    except ImportError as error:
        raise missing("office", f"{module.split('.')[0]} for this format", OfficeExtraError) from error


def pptx(document: Document | Sequence[Document], *, fallback: Fallback = "image", dpi: float = FALLBACK_DPI,
         view3d: View3DExport = "picture") -> bytes:
    """A PowerPoint deck with one slide per drawing, as editable shapes.

    Every painted outline becomes a freeform shape with its curves, solid
    fill, outline and transparency; embedded images become pictures, and
    formulas made by :func:`svgwriter.latex` become editable equations
    (outlines when the LaTeX has no Office equivalent).

    Parameters
    ----------
    document : Document or sequence of Document
        The drawing, or several drawings for one slide each. A deck has a
        single slide size, so it fits the widest and tallest drawing and
        smaller drawings are centered on their slides.
    fallback : {"image", "drop"}, optional
        What happens to filters and masks, which PowerPoint cannot draw: ``"image"`` places a picture of the
        element as it looks, ``"drop"`` keeps it as a shape without the effect. Defaults to "image".
    dpi : float, optional
        Resolution of those pictures and of the pictures of 3D models. Defaults to 192.
    view3d : {"picture", "model"}, optional
        How each :class:`~svgwriter.scene3d.View3D` is written: ``"picture"`` keeps it as its shapes, ``"model"``
        writes a 3D model the reader turns in PowerPoint, with the drawing as its picture. A
        :class:`~svgwriter.Model3D` is a 3D model either way. Defaults to ``"picture"``.

    Returns
    -------
    bytes
        The ``.pptx`` file.

    Raises
    ------
    OfficeExtraError
        If ``python-pptx`` is not installed.
    ValueError
        If `view3d` is not ``"picture"`` or ``"model"``.

    Warns
    -----
    UserWarning
        Once, listing the SMIL animations PowerPoint cannot play.

    Notes
    -----
    Patterns become their tiles, as in the other vector exports; pictures keep
    their place among the shapes. SMIL animations become slide effects that
    start with the slide at their own ``begin``: fades, show and hide, motion
    (translations and paths), rotation, scale and fill or stroke color
    changes, with duration, repeats and an approximated ease. Shapes with an
    entrance effect are drawn visible, as PowerPoint hides them until it plays.
    PowerPoint draws no ligatures, so ``font_variant_ligatures`` has no effect
    there; text keeps its kerning (``font_kerning``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.rect(0, 0, 40, 20, fill="teal")
    >>> doc.export("pptx")[:2]
    b'PK'
    >>> deck = svg.Document.export_all([doc, svg.Document(20, 20)], "pptx")
    >>> len(svg.formats.reader("pptx").read(deck, slide=None))
    2
    """
    from ._pptx import write_pptx

    return write_pptx(list(document) if isinstance(document, Sequence) else [document],
                      effect_scale=effect_scale(fallback, dpi), view3d=view3d)


def read_pptx(data: bytes, *, slide: int | None = 0) -> Document | list[Document]:
    """The slides of a PowerPoint deck as native SVG elements.

    Freeform and preset shapes (rectangles, rounded rectangles, ellipses,
    lines) become paths with their solid fill and outline, pictures become
    images and text boxes become text, and slide effects (fades, appear and
    disappear, motion paths, spins, grow and shrink, color changes) become
    ``element.animate`` presets timed from the start of the slide, click
    steps following one another.

    Parameters
    ----------
    data : bytes
        The ``.pptx`` file.
    slide : int or None, optional
        Zero-based slide number, or None for every slide. Defaults to 0.

    Returns
    -------
    Document or list of Document
        The slide, sized like it; a list with one per slide when *slide* is None.

    Raises
    ------
    OfficeExtraError
        If ``python-pptx`` is not installed.
    IndexError
        If the deck has no such slide.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.circle(20, 10, 8, fill="red")
    >>> back = svg.formats.reader("pptx").read(doc.export("pptx"))
    >>> [e.tag for e in back]
    ['path']
    """
    from ._pptx_read import read_pptx as read

    return read(data, slide)


def _picture(document: Document) -> tuple[bytes, float, float]:
    """The drawing as PNG bytes plus its size in inches at 96 user units per inch."""
    from ....ops._render import page_size

    width, height = page_size(document)
    png = document.export("png", scale=PICTURE_SCALE)
    assert isinstance(png, bytes)
    return png, width / PX_PER_INCH, height / PX_PER_INCH


def docx(document: Document, *, fallback: Fallback = "image", dpi: float = FALLBACK_DPI,
         view3d: View3DExport = "picture") -> bytes:
    """A Word document holding the drawing as native, editable Word shapes at its natural size.

    Every painted outline becomes a floating freeform shape with its curves,
    solid or gradient fill, outline and transparency; images become
    pictures and text runs become borderless text boxes. They float in one
    paragraph whose line is as tall as the drawing, so text after it
    starts below. Formulas made by :func:`svgwriter.latex` become editable
    Word equations where they were drawn, or equation paragraphs when the
    drawing holds nothing else.

    Parameters
    ----------
    document : Document
        The drawing.
    fallback : {"image", "drop"}, optional
        What happens to filters and masks, which Word cannot draw: ``"image"`` places a picture of the element
        as it looks, ``"drop"`` keeps it as a shape without the effect. Defaults to "image".
    dpi : float, optional
        Resolution of those pictures and of the pictures of 3D models. Defaults to 192.
    view3d : {"picture", "model"}, optional
        How each :class:`~svgwriter.scene3d.View3D` is written: ``"picture"`` keeps it as its shapes, ``"model"``
        writes a 3D model the reader turns in Word, with the drawing as its picture. A
        :class:`~svgwriter.Model3D` is a 3D model either way. Defaults to ``"picture"``.

    Returns
    -------
    bytes
        The ``.docx`` file.

    Raises
    ------
    OfficeExtraError
        If ``python-docx`` is not installed.
    ValueError
        If `view3d` is not ``"picture"`` or ``"model"``.

    Notes
    -----
    The drawing is flattened as for PowerPoint: patterns, clipping and
    markers are drawn into the shapes, masks and filters are skipped, and
    pictures are placed by their upright bounding box. Text keeps its
    ``font_kerning`` and ``font_variant_ligatures`` (Word's kerning and
    ligature settings).

    Examples
    --------
    >>> import io, zipfile
    >>> import svgwriter as svg
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.rect(0, 0, 40, 20, fill="teal")
    >>> data = doc.export("docx")
    >>> b"<wps:wsp>" in zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml")
    True
    """
    from ._docx import write_docx

    return write_docx(document, effect_scale=effect_scale(fallback, dpi), view3d=view3d)


def xlsx(document: Document) -> bytes:
    """An Excel workbook with the drawing as a picture anchored at cell A1.

    Parameters
    ----------
    document : Document
        The drawing.

    Returns
    -------
    bytes
        The ``.xlsx`` file.

    Raises
    ------
    OfficeExtraError
        If ``openpyxl`` (with Pillow) is not installed.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Document(40, 20).export("xlsx")[:2]
    b'PK'
    """
    workbook_module = require("openpyxl")
    drawing = require("openpyxl.drawing.image")
    png, _, _ = _picture(document)
    book = workbook_module.Workbook()
    picture = drawing.Image(io.BytesIO(png))
    picture.width, picture.height = picture.width / PICTURE_SCALE, picture.height / PICTURE_SCALE
    book.active.add_image(picture, "A1")
    buffer = io.BytesIO()
    from ._stable import stable_zip, stamp_properties

    stamp_properties(book.properties)
    book.save(buffer)
    return stable_zip(buffer.getvalue())


def read_docx(data: bytes) -> Document:
    """A Word document as live text laid out top to bottom, with its pictures and drawn shapes.

    Paragraphs become ``<text>`` lines stacked like the Markdown importer:
    ``Title`` and ``Heading 1``-``6`` paragraphs are bold at the heading
    sizes, bulleted and numbered list paragraphs get a bullet or their
    number indented by list level, and line breaks start new lines. Each
    run's bold, italics, underline, strike-through, size, color and font
    become a styled ``<tspan>``. Inline pictures and shapes take their
    place in the flow; floating (anchored) ones keep their offset, and
    the text of floating text boxes comes back where the box sat.

    Parameters
    ----------
    data : bytes
        The ``.docx`` file.

    Returns
    -------
    Document
        A group of text and inline figures plus the floating items, sized to fit.

    Raises
    ------
    OfficeExtraError
        If ``python-docx`` is not installed.

    Notes
    -----
    Lines are not re-wrapped, and tables are read cell by cell as
    paragraphs. Styles are read from the paragraph's own style name and
    the run's direct formatting, not from the style definitions. A run's
    ligature setting is read back as ``font_variant_ligatures``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.rect(0, 0, 40, 20, fill="teal")
    >>> back = svg.formats.reader("docx").read(doc.export("docx"))
    >>> [e.tag for e in back]
    ['path']
    """
    from ._docx_read import read_docx as read

    return read(data)


class PptxFormat(Format, name="pptx", extensions=(".pptx",), multipage=True, page_option="slide",
                 animated=True, links=True, priority=PRIORITY_BINARY):
    def write(self, document: Document | Sequence[Document], *, fallback: Fallback = "image", dpi: float = FALLBACK_DPI,
              view3d: View3DExport = "picture") -> bytes:
        """A PowerPoint deck with one slide per drawing, as editable shapes."""
        return pptx(document, fallback=fallback, dpi=dpi, view3d=view3d)

    def read(self, data: bytes, *, slide: int | None = 0) -> Document | list[Document]:
        """The slides of a PowerPoint deck as native SVG elements."""
        return read_pptx(data, slide=slide)

    def recognizes(self, data: bytes) -> bool:
        """A ZIP archive holding ``ppt/presentation.xml``."""
        return PPTX_PART in zip_names(data)


class DocxFormat(Format, name="docx", extensions=(".docx",), priority=PRIORITY_BINARY):
    def write(self, document: Document, *, fallback: Fallback = "image", dpi: float = FALLBACK_DPI,
              view3d: View3DExport = "picture") -> bytes:
        """A Word document holding the drawing as native, editable Word shapes at its natural size."""
        return docx(document, fallback=fallback, dpi=dpi, view3d=view3d)

    def read(self, data: bytes) -> Document:
        """A Word document as live text laid out top to bottom, with its pictures and drawn shapes."""
        return read_docx(data)

    def recognizes(self, data: bytes) -> bool:
        """A ZIP archive holding ``word/document.xml``."""
        return DOCX_PART in zip_names(data)


class XlsxFormat(Format, name="xlsx", extensions=(".xlsx",)):
    def write(self, document: Document) -> bytes:
        """An Excel workbook with the drawing as a picture anchored at cell A1."""
        return xlsx(document)

    def recognizes(self, data: bytes) -> bool:
        """A ZIP archive holding ``xl/workbook.xml``, so reading one says the format is write-only."""
        return XLSX_PART in zip_names(data)
