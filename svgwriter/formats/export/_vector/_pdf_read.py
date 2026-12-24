"""
Reading the vector paths of a PDF page back into a document.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._constants import PX_PER_PT
from ....model.transform.matrix import Matrix
from .._metadata import described
from ._constants import ENCRYPT_RE, HEADER_WINDOW, LINK_SLACK, PDF_HEADER, TRAILER_INFO_RE
from ._pdf_objects import _content, _inherited, _media_box, _objects, _pages, _resolve
from ._pdf_painter import _Painter
from ._reading import to_document, to_elements

if TYPE_CHECKING:
    from ....document import Document
    from ._pdf_painter import _Painter

__all__ = ["page_count", "read_pdf"]


def read_pdf(data: bytes, *, page: int = 0) -> Document:
    """Read the vector paths of one PDF page as filled and stroked ``<path>`` elements.

    Parameters
    ----------
    data : bytes
        The PDF file.
    page : int, optional
        Zero-based index of the page to read. Defaults to 0.

    Returns
    -------
    Document
        A document the size of the page's ``MediaBox`` in user units, 96 per inch
        (4/3 per point), y pointing down.

    Raises
    ------
    ValueError
        If *data* is not a PDF, is encrypted, has no pages, or has no page *page*.

    See Also
    --------
    svgwriter.formats.export._vector._eps_read.read_eps : Read PostScript.

    Notes
    -----
    Objects are found by scanning for ``N G obj``, so a broken cross-reference
    table does not matter; object streams are unpacked. Supported: content
    streams that are uncompressed or ``/FlateDecode`` (other filters are
    skipped), Form XObjects drawn with ``Do`` (transparency groups take the
    current fill alpha), the path operators ``m l c v y h re`` and
    ``S s f F f* B B* b b* n``, the state operators ``q Q cm w J j M d`` and
    ``gs`` (``CA``, ``ca``, ``LW``, ``LC``, ``LJ``, ``ML``, ``D``), and the
    color operators ``rg RG g G k K`` plus ``cs``/``sc``/``scn`` read by
    operand count as gray, RGB or CMYK. Images (JPEG, or Flate-compressed
    gray/RGB/CMYK samples with soft masks) become ``<image>`` elements,
    clipping paths (``W``, ``W*``) become ``clip-path``, and text
    (``BT``..``ET`` with ``Tf``, ``Td``, ``TD``, ``Tm``, ``T*``, ``Tj``,
    ``TJ``, ``'``, ``"``) becomes ``<text>``: runs on one baseline join one
    element, style changes as ``<tspan>`` children, and the family, weight
    and slant come from the embedded font program (else from the font's
    name, matched against the installed families). Axial and radial shadings (``sh`` and
    shading patterns) become linear and radial gradients, and tiling
    patterns become ``<pattern>`` elements. Soft masks (``/SMask`` in an
    ``/ExtGState``, luminosity or alpha) become ``<mask>`` elements over a
    group, and a gradient faded by a mask of the same geometry comes back
    as one gradient with stop opacities. The ``/Title`` and ``/Subject`` of the document information
    become the document's ``<title>`` and ``<desc>``. Blend modes, mesh shadings and
    ``/Rotate`` are ignored. ``/Link`` annotations with a ``/URI`` action wrap the elements inside their
    rectangle in ``<a>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._pdf_read import read_pdf
    >>> doc = svg.Document(20, 10)
    >>> _ = doc.rect(0, 0, 10, 10, fill="red")
    >>> back = read_pdf(doc.export("pdf"))
    >>> back.root.get("width"), back[0].get("fill")
    (20.0, '#ff0000')
    """
    objects, pages = _document_pages(data)
    if not 0 <= page < len(pages):
        raise ValueError(f"page {page} out of range: the PDF file has {len(pages)} page(s)")
    leaf = pages[page]
    x0, y0, x1, y1 = _media_box(objects, leaf)
    painter = _Painter(objects, Matrix(PX_PER_PT, 0.0, 0.0, -PX_PER_PT, -x0 * PX_PER_PT, y1 * PX_PER_PT))
    width, height = (x1 - x0) * PX_PER_PT, (y1 - y0) * PX_PER_PT
    painter.page = [("M", (0.0, 0.0)), ("L", (width, 0.0)), ("L", (width, height)), ("L", (0.0, height)), ("Z", ())]
    resources = _inherited(objects, leaf, "Resources")
    painter.run(_content(objects, leaf), resources if isinstance(resources, dict) else {})
    document = to_document(_layered(objects, painter), (0.0, 0.0, width, height))
    for target, box in _links(objects, leaf):
        _wrap_link(document, target, ((box[0] - x0) * PX_PER_PT, (y1 - box[3]) * PX_PER_PT,
                                      (box[2] - x0) * PX_PER_PT, (y1 - box[1]) * PX_PER_PT))
    return described(document, *_information(data, objects))


def _information(data: bytes, objects: dict[int, Any]) -> tuple[str | None, str | None]:
    """The ``/Title`` and ``/Subject`` of the file's document information dictionary."""
    from ._pdf_objects import pdf_text

    found = list(TRAILER_INFO_RE.finditer(data))
    info = objects.get(int(found[-1].group(0).split()[1])) if found else None
    if not isinstance(info, dict):
        return None, None
    texts = [_resolve(objects, info.get(key)) for key in ("Title", "Subject")]
    title, subject = (pdf_text(value) if isinstance(value, bytes) else None for value in texts)
    return title, subject


def _layered(objects: dict[int, Any], painter: _Painter) -> list[Any]:
    """The painted items with each optional content group on the page gathered into an ``svg.Layer``.

    A group listed as ``/OFF`` in the document's default configuration becomes a hidden layer.
    """
    from ....model.elements.structure import Layer

    if not painter.layers:
        return painter.shapes
    hidden = _hidden_groups(objects)
    items: list[Any] = []
    position = 0
    for name, number, start, end in sorted(painter.layers, key=lambda layer: layer[2]):
        if start < position:
            continue
        items += painter.shapes[position:start]
        items.append(Layer(*to_elements(painter.shapes[start:end]), label=name, visible=number not in hidden))
        position = end
    return items + painter.shapes[position:]


def _hidden_groups(objects: dict[int, Any]) -> set[int]:
    """Object numbers of the optional content groups the default configuration turns off."""
    catalogs = [v for v in objects.values() if isinstance(v, dict) and v.get("Type") == "Catalog"]
    properties = _resolve(objects, catalogs[-1].get("OCProperties")) if catalogs else None
    default = _resolve(objects, properties.get("D")) if isinstance(properties, dict) else None
    off = _resolve(objects, default.get("OFF")) if isinstance(default, dict) else None
    return {item.number for item in off or [] if hasattr(item, "number")}


def _links(objects: dict[int, Any], leaf: dict[str, Any]) -> list[tuple[str, tuple[float, ...]]]:
    """The URI targets of a page's link annotations with their rectangles in points."""
    found = []
    for annotation in _resolve(objects, leaf.get("Annots")) or []:
        annotation = _resolve(objects, annotation)
        if not isinstance(annotation, dict) or annotation.get("Subtype") != "Link":
            continue
        action = _resolve(objects, annotation.get("A"))
        rect = _resolve(objects, annotation.get("Rect"))
        if not isinstance(action, dict) or action.get("S") != "URI" or not isinstance(rect, list) or len(rect) != 4:
            continue
        target = _resolve(objects, action.get("URI"))
        target = target.decode("latin-1") if isinstance(target, bytes) else str(target)
        x_low, x_high = sorted(float(_resolve(objects, v)) for v in rect[::2])
        y_low, y_high = sorted(float(_resolve(objects, v)) for v in rect[1::2])
        found.append((target, (x_low, y_low, x_high, y_high)))
    return found


def _wrap_link(document: Document, target: str, box: tuple[float, float, float, float]) -> None:
    """Wrap the elements of *document* that lie inside *box* (user units) in one ``<a>``.

    Elements are looked for at the top level and inside top-level layers.
    """
    from ....model.elements.structure import A, Layer

    left, top, right, bottom = box
    for parent in [document.root, *(e for e in document.root if isinstance(e, Layer))]:
        inside = []
        for element in list(parent):
            drawn = getattr(element, "tag", "") not in ("defs", "a") and not isinstance(element, Layer)
            found = getattr(element, "bbox", None) if drawn else None
            if found is None:
                continue
            if min(found.left - left, found.top - top, right - found.right, bottom - found.bottom) >= -LINK_SLACK:
                inside.append(element)
        if not inside:
            continue
        link = A(href=target)
        parent.insert(list(parent).index(inside[0]), link)
        for element in inside:
            parent.remove(element)
            link.add(element)
        return


def page_count(data: bytes) -> int:
    """The number of pages in a PDF file.

    Parameters
    ----------
    data : bytes
        The PDF file.

    Returns
    -------
    int
        How many pages the page tree holds.

    Raises
    ------
    ValueError
        If *data* is not a readable PDF or has no pages.

    See Also
    --------
    read_pdf : Read one page.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._vector._pdf_read import page_count
    >>> page_count(svg.Document.export_all([svg.Document(5, 5)] * 3, "pdf"))
    3
    """
    return len(_document_pages(data)[1])


def _document_pages(data: bytes) -> tuple[dict[int, Any], list[dict[str, Any]]]:
    """The objects of a PDF file and its page leaves, checking that it can be read."""
    if PDF_HEADER not in data[:HEADER_WINDOW]:
        raise ValueError("not a PDF file: no '%PDF-' header")
    if ENCRYPT_RE.search(data):
        raise ValueError("encrypted PDF files are not supported")
    objects = _objects(data)
    pages = _pages(objects)
    if not pages:
        raise ValueError("no pages found in the PDF file")
    return objects, pages
