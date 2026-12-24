"""
Vector page formats: PDF (via skia), TikZ and EPS, out and in.
"""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import nullcontext
from typing import TYPE_CHECKING, Any

from ...._internal._backend import lazy_backend, require
from ...._internal._constants import PX_PER_INCH, PX_PER_PT
from ..._constants import (
    PDF_MAGIC,
    PDF_WINDOW,
    POSTSCRIPT_MAGIC,
    PRIORITY_BINARY,
    PRIORITY_TEX,
    TIKZ_RE,
    TIKZ_SNIFF_SIZE,
)
from ..._format import Format
from ..._sniff import text_head
from .._fallback import FALLBACK_DPI, Fallback
from ._constants import PDF_DESTINATION_KEY, PDF_FEATURE, PDF_INSTEAD, PDF_JUMP_KEY, PDF_LINK_KEY

if TYPE_CHECKING:
    import skia
    import skia as sk

    from ...._internal._color._icc_output import IccLike, RenderingIntent
    from ....document import Document
    from ._pdf_layers import Segment
    from ._pdf_x import PdfStandard
else:
    sk = lazy_backend(globals(), "PDF export")


def pdf(document: Document | Sequence[Document], *, title: str | None = None, author: str | None = None,
        text: bool = True, units_per_inch: float = PX_PER_INCH, icc: IccLike | None = None,
        intent: RenderingIntent | None = None, standard: PdfStandard | None = None) -> bytes:
    """Vector PDF drawn by skia: shapes stay vector, text stays selectable, images are embedded.

    Pages have the document's physical size: a user unit (CSS pixel) is 3/4 of a point, 96 per
    inch, so a ``210mm`` by ``297mm`` document prints as an A4 page.

    Text painted with plain colors is written as real text in an embedded font subset, so it can
    be selected, searched and copied. Links (``<a href>``) become clickable areas. Text with a gradient or pattern paint, a filter or a mask,
    and characters that need a shaper (Devanagari, Arabic, ...), are drawn as exact glyph outlines.

    Parameters
    ----------
    document : Document or sequence of Document
        The document to draw, or several documents for one page each; every
        page has its own document's size.
    title : str, optional
        PDF title metadata. Defaults to None, the first document's ``<title>`` (``accessible_title``);
        its ``<desc>`` becomes the PDF subject.
    author : str, optional
        PDF author metadata. Defaults to None.
    text : bool, optional
        Keep text as text where possible; False draws every glyph as an outline. Defaults to True.
    units_per_inch : float, optional
        User units per inch of a document sized in pixels or plain numbers: 72 prints one unit as
        one point. Sizes in ``mm``, ``cm``, ``in``, ``pt`` or ``pc`` are kept. Defaults to 96 (CSS).
    icc : {"srgb"} or bytes, optional
        The color of the pages. ``"srgb"`` keeps sRGB colors and declares them (as PDF/A
        expects). The bytes of a CMYK printing profile (from your print shop, or a standard such as
        FOGRA39 or GRACoL) make a print-ready file: every fill, stroke, gradient and image is
        converted to the CMYK ink of that press, and the profile is attached as the output intent
        (as PDF/X expects). Text stays text and links stay links. Other RGB profiles are refused.
        Defaults to None, untagged sRGB.
    intent : {"relative-colorimetric", "perceptual", "saturation", "absolute-colorimetric"}, optional
        How colors the press cannot print are brought into its range, for a CMYK `icc`.
        Defaults to None, relative colorimetric with black point compensation: printable
        colors stay exact and the darkest black becomes the press's darkest ink.
    standard : {"pdf/x-4"}, optional
        Write a file that conforms to a print standard; needs a CMYK `icc`. ``"pdf/x-4"`` adds
        the version keys, XMP metadata, a trim and bleed box on every page (the page itself) and
        a file identifier, and keeps transparency live, as PDF/X-4 allows. PDF/X requires a
        title: `title` defaults to ``"Untitled"``. Dates are ``SOURCE_DATE_EPOCH`` when set, so
        two builds are identical. Defaults to None, a plain PDF.

    Returns
    -------
    bytes
        The PDF file.

    Raises
    ------
    ValueError
        If `units_per_inch` is not above 0, `icc` is not sRGB or a CMYK profile, `intent`
        is unknown, or `standard` is unknown or given without a CMYK `icc`.

    Notes
    -----
    An image opened from a CMYK JPEG and left unedited is embedded as that file, so its ink
    values reach the press unchanged; an unedited JPEG with its own RGB profile is converted
    from that profile, not through sRGB.

    See Also
    --------
    eps : Encapsulated PostScript output.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Document(4, 4).export("pdf", title="demo")[:5]
    b'%PDF-'

    A print-ready CMYK file (here with a generated profile; use your printer's):

    >>> from lcms2 import Profile, spaces
    >>> press = Profile.from_space(spaces.cmyk).to_bytes()
    >>> doc = svg.Document("50mm", "30mm")
    >>> _ = doc.rect(0, 0, "50mm", "30mm", fill="teal")
    >>> b"/GTS_PDFX" in doc.export("pdf", icc=press, intent="perceptual")
    True

    The same file as PDF/X-4, the standard most print shops accept:

    >>> data = doc.export("pdf", icc=press, title="Card", standard="pdf/x-4")
    >>> b"/GTS_PDFXVersion (PDF/X-4)" in data
    True
    """
    from ...._internal._color._icc_output import output_profile, print_intent
    from ...._internal._color._sentinels import device_sentinels
    from ._pdf_boxes import exact_media_boxes

    print_intent(intent)
    target = output_profile(icc) if icc is not None else None
    if standard is not None:
        from ._pdf_x import check_standard

        check_standard(standard, target.space if target is not None else None)
    require(PDF_FEATURE, "PDF export", instead=PDF_INSTEAD)
    from .._metadata import description_of, title_of

    stream = sk.DynamicMemoryWStream()
    metadata = sk.PDF.Metadata()
    pages = document if isinstance(document, Sequence) else [document]
    title = title if title is not None or not pages else title_of(pages[0])
    subject = description_of(pages[0]) if pages else None
    if title:
        metadata.fTitle = title
    if subject:
        metadata.fSubject = subject
    if author:
        metadata.fAuthor = author
    pdf_document = sk.PDF.MakeDocument(stream, metadata)
    sizes: list[tuple[float, float]] = []
    with device_sentinels(page.root for page in pages) as table:
        plans = _draw_pages(pdf_document, pages, sizes, units_per_inch, text)
    data = exact_media_boxes(bytes(stream.detachAsData()), sizes)
    if any(plans):
        from ._pdf_layers import merged_layers

        data = merged_layers(data, plans)
    from ._pdf_sampling import image_sampling, with_sampling

    data = with_sampling(data, image_sampling(pages))
    from ._pdf_cmyk import kept_images

    press = target is not None and target.space == "CMYK"
    kept = kept_images(pages, ink_only=not press)
    if table is not None or (kept and not press):
        from ._pdf_device import device_pdf

        data = device_pdf(data, table, spot_only=press, kept=kept)
    if target is None:
        return data
    from ._pdf_intent import with_output_intent

    if press:
        from ._pdf_cmyk import to_cmyk

        data = to_cmyk(data, target, intent=intent, kept=kept, device=table)
    data = with_output_intent(data, target)
    if standard is None:
        return data
    from ...._internal._stamp import build_time
    from ._pdf_x import with_standard

    return with_standard(data, standard, title=title, author=author,
                         moment=build_time().strftime("%Y-%m-%dT%H:%M:%SZ"))


def _draw_pages(pdf_document: Any, pages: Sequence[Document], sizes: list[tuple[float, float]],
                units_per_inch: float, text: bool) -> list[list[Segment]]:
    """Draw every page; a page with layers is drawn once per layer (and per run between layers) for merging.

    Reflecting and repeating gradients are unrolled into padded ones, which PDF holds as axial and radial shadings.

    Returns the segments drawn for each page, empty for a page drawn whole.
    """
    from ...._internal._render._rendering import view_matrix
    from ...._internal._typography._font_match import static_fonts
    from ....ops._render import page_size, paint_tree
    from .._units import unit_scale
    from ._pdf_boxes import page_points
    from ._pdf_layers import layer_segments, shown_alone

    plans = []
    for page in pages:
        plan = layer_segments(page)
        plans.append(plan)
        for segment in plan or [None]:
            with page._prepared(), static_fonts(), shown_alone(page, segment) if segment else nullcontext():
                width, height = page_size(page)
                points = PX_PER_PT / unit_scale(page, units_per_inch)
                sizes.append((width / points, height / points))
                canvas = pdf_document.beginPage(*page_points(*sizes[-1]))
                canvas.scale(1 / points, 1 / points)
                paint_tree(canvas, page.root, lambda text: text, width, height,
                           view=view_matrix(page, width, height), viewport=True, native_text=text, pad_spreads=True)
            if segment is None or segment is plan[0]:
                _links(canvas, page, pages)
            pdf_document.endPage()
    pdf_document.close()
    return plans


def _links(canvas: skia.Canvas, page: Document, pages: Sequence[Document]) -> None:
    """Clickable areas over the content of every ``<a href>`` of *page*, and the jump targets other links name.

    An ``#id`` link jumps to the named destination written at the top left of that element, on
    whichever page of *pages* holds it; any other link opens its URL.
    """
    from ...._internal._render._rendering import page_box

    def copy(text: str) -> skia.Data:
        # A copy: skia.Data(bytes) borrows the buffer, which is freed before the page is written.
        return sk.Data.MakeWithCopy(text.encode() + b"\0")

    wanted = set()
    for other in pages:
        for anchor in other.root.iter():
            target = _link_target(anchor)
            if target.startswith("#"):
                wanted.add(target[1:])
    for element in page.root.iter():
        box, _ = page_box(page, element) if element.get("id") in wanted else (None, 1.0)
        if box is not None:
            canvas.drawAnnotation(sk.Rect.MakeXYWH(box.x, box.y, 0, 0), PDF_DESTINATION_KEY, copy(str(element.get("id"))))
    for anchor in [element for element in page.root.iter() if element.tag == "a"]:
        target = _link_target(anchor)
        if not target:
            continue
        internal = target.startswith("#")
        if internal and target[1:] not in {e.get("id") for p in pages for e in p.root.iter()}:
            continue
        for child in anchor:
            box, _ = page_box(page, child) if hasattr(child, "local_bbox") else (None, 1.0)
            if box is not None:
                canvas.drawAnnotation(sk.Rect.MakeXYWH(box.x, box.y, box.width, box.height),
                                      PDF_JUMP_KEY if internal else PDF_LINK_KEY, copy(target[1:] if internal else target))


def _link_target(element: Any) -> str:
    """The ``href`` of an ``<a>`` element, empty for any other element."""
    return str(element.get("href") or element.get("xlink:href") or "") if element.tag == "a" else ""


def tikz(document: Document, *, standalone: bool = False, text: bool = True, units_per_inch: float = PX_PER_INCH) -> str:
    """A TikZ picture of the flattened vector content (gradients as shadings; images skipped).

    Parameters
    ----------
    document : Document
        The document to convert.
    standalone : bool, optional
        Wrap the picture in a compilable ``standalone`` LaTeX document. Defaults to False, which writes
        a ``tikzpicture`` to ``\\input`` into a paper; saving as ``.tex`` (or exporting ``"tex"``) turns it on.
    text : bool, optional
        Write text as ``\\node`` commands typeset by LaTeX; False draws the exact glyph outlines.
        Defaults to True.
    units_per_inch : float, optional
        User units per inch of a document sized in pixels; 72 draws one unit as one point. Sizes
        in ``mm``, ``cm``, ``in``, ``pt`` or ``pc`` are kept. Defaults to 96.

    Returns
    -------
    str
        LaTeX source.

    See Also
    --------
    eps : Encapsulated PostScript output.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> "tikzpicture" in doc.export("tikz")
    True
    """
    from ._tikz import to_tikz

    return to_tikz(document, standalone=standalone, text=text, units_per_inch=units_per_inch)


def eps(document: Document, *, text: bool = True, units_per_inch: float = PX_PER_INCH, fallback: Fallback = "image",
        dpi: float = FALLBACK_DPI) -> bytes:
    """Encapsulated PostScript of the flattened vector content (solid paints, embedded images).

    Parameters
    ----------
    document : Document
        The document to convert.
    text : bool, optional
        Write text with PostScript fonts; False draws the exact glyph outlines. Defaults to True.
    units_per_inch : float, optional
        User units per inch of a document sized in pixels; 72 draws one unit as one point. Sizes
        in ``mm``, ``cm``, ``in``, ``pt`` or ``pc`` are kept. Defaults to 96.
    fallback : {"image", "drop"}, optional
        What happens to elements with filters or masks, which PostScript cannot draw: ``"image"`` embeds a picture
        of the element as it looks, ``"drop"`` keeps it as shapes without the effect. Defaults to "image".
    dpi : float, optional
        Resolution of those pictures. Defaults to 192.

    Returns
    -------
    bytes
        ASCII PostScript source.

    See Also
    --------
    tikz : TikZ output.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.Document(4, 4).export("eps")[:4]
    b'%!PS'
    """
    from ._eps import to_eps

    return to_eps(document, text=text, units_per_inch=units_per_inch, fallback=fallback, dpi=dpi).encode("ascii")


def read_pdf(data: bytes, *, page: int | None = 0) -> Document | list[Document]:
    """The paths, images, clips and text of a PDF page as elements.

    Parameters
    ----------
    data : bytes
        The PDF file.
    page : int or None, optional
        Zero-based index of the page to read, or None for every page. Defaults to 0.

    Returns
    -------
    Document or list of Document
        A document the size of the page in user units (96 per inch, so 4/3 per point), y pointing down; a list
        with one per page when *page* is None.

    Raises
    ------
    ValueError
        If *data* is not a readable PDF or has no page *page*.

    See Also
    --------
    pdf : Write PDF.

    Notes
    -----
    Supported: objects found by scanning (no xref table needed), object
    streams, uncompressed and ``/FlateDecode`` content streams, Form XObjects,
    the path, line-style and color operators and ``gs`` alpha, images,
    clipping, text, shadings and tiling patterns; see
    :func:`~svgwriter.formats.export._vector._pdf_read.read_pdf` for the full subset.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> data = doc.export("pdf")
    >>> svg.formats.reader(".pdf").read(data)[0].get("fill")
    '#ff0000'
    """
    from ._pdf_read import page_count
    from ._pdf_read import read_pdf as read

    if page is None:
        return [read(data, page=index) for index in range(page_count(data))]
    return read(data, page=page)


def read_tikz(data: bytes) -> Document:
    """TikZ ``\\draw``, ``\\fill``, ``\\filldraw`` and ``\\path`` commands as paths.

    Parameters
    ----------
    data : bytes
        The LaTeX source, UTF-8 encoded.

    Returns
    -------
    Document
        The drawing in user units (96 per inch), y pointing down.

    Raises
    ------
    ValueError
        If the source has no TikZ picture or path command.

    See Also
    --------
    tikz : Write TikZ.

    Notes
    -----
    Reads what :func:`tikz` writes and common hand-written pictures: straight
    and Bézier segments, ``cycle``, ``rectangle``, ``circle``, colors with
    ``\\definecolor``, ``draw=``, ``fill=``, ``line width=``, opacity and
    dashes, plus nodes, styles, scopes and ``\\foreach`` loops. Macros are not read; see
    :func:`~svgwriter.formats.export._vector._tikz_read.read_tikz` for the full subset.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> data = doc.export("tikz").encode()
    >>> svg.formats.reader(".tex").read(data)[0].get("fill")
    '#ff0000'
    """
    from ._tikz_read import read_tikz as read

    return read(data.decode("utf-8", "replace"))


def read_eps(data: bytes) -> Document:
    """EPS and PostScript drawings as paths, run by a small PostScript interpreter.

    Parameters
    ----------
    data : bytes
        The PostScript program.

    Returns
    -------
    Document
        The drawing in user units (4/3 per point), y pointing down, sized to its bounding box.

    Raises
    ------
    ValueError
        If *data* is not PostScript.

    See Also
    --------
    eps : Write EPS.

    Notes
    -----
    Reads what :func:`eps` writes and simple EPS files: path construction,
    ``arc``, painting, colors, line styles, ``gsave``/``grestore``,
    transforms and procedures defined with ``def``. Unknown operators are
    ignored; text, images, clipping and control flow are not read. See
    :func:`~svgwriter.formats.export._vector._eps_read.read_eps` for the full subset.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> data = doc.export("eps")
    >>> svg.formats.reader(".eps").read(data)[0].get("fill")
    '#ff0000'
    """
    from ._eps_read import read_eps as read

    return read(data)


class PdfFormat(Format, name="pdf", mime="application/pdf", extensions=(".pdf",), multipage=True, links=True, priority=PRIORITY_BINARY):
    def write(self, document: Document | Sequence[Document], *, title: str | None = None, author: str | None = None,
              text: bool = True, units_per_inch: float = PX_PER_INCH, icc: IccLike | None = None,
              intent: RenderingIntent | None = None, standard: PdfStandard | None = None) -> bytes:
        """Vector PDF drawn by skia: shapes stay vector, text stays selectable, images are embedded."""
        return pdf(document, title=title, author=author, text=text, units_per_inch=units_per_inch, icc=icc,
                   intent=intent, standard=standard)

    def read(self, data: bytes, *, page: int | None = 0) -> Document | list[Document]:
        """The paths, images, clips and text of a PDF page as elements."""
        return read_pdf(data, page=page)

    def recognizes(self, data: bytes) -> bool:
        """The ``%PDF-`` header within the first kilobyte."""
        return PDF_MAGIC in data[:PDF_WINDOW]


class TikzFormat(Format, name="tikz", mime="text/x-tex", mimes=("application/x-tex",), extensions=(".tikz", ".tex"), binary=False,
                 extension_options={".tex": {"standalone": True}}, priority=PRIORITY_TEX):
    def write(self, document: Document, *, standalone: bool = False, text: bool = True,
              units_per_inch: float = PX_PER_INCH) -> str:
        """A TikZ picture of the flattened vector content (gradients as shadings; images skipped)."""
        return tikz(document, standalone=standalone, text=text, units_per_inch=units_per_inch)

    def read(self, data: bytes) -> Document:
        r"""TikZ ``\draw``, ``\fill``, ``\filldraw`` and ``\path`` commands as paths."""
        return read_tikz(data)

    def recognizes(self, data: bytes) -> bool:
        """A ``tikzpicture`` environment, ``\\tikz`` command or the ``tikz`` package."""
        text = text_head(data, TIKZ_SNIFF_SIZE)
        return text is not None and TIKZ_RE.search(text) is not None


class EpsFormat(Format, name="eps", mime="application/postscript", mimes=("image/x-eps", "application/eps"), extensions=(".eps", ".ps"), priority=PRIORITY_BINARY):
    def write(self, document: Document, *, text: bool = True, units_per_inch: float = PX_PER_INCH,
              fallback: Fallback = "image", dpi: float = FALLBACK_DPI) -> bytes:
        """Encapsulated PostScript of the flattened vector content (solid paints, embedded images)."""
        return eps(document, text=text, units_per_inch=units_per_inch, fallback=fallback, dpi=dpi)

    def read(self, data: bytes) -> Document:
        """EPS and PostScript drawings as paths, run by a small PostScript interpreter."""
        return read_eps(data)

    def recognizes(self, data: bytes) -> bool:
        """The ``%!PS`` PostScript header (EPS and plain PostScript)."""
        return data.startswith(POSTSCRIPT_MAGIC)
