"""
draw.io diagrams in: every page a document of native shapes, text, pictures and connectors.
"""

from __future__ import annotations

import contextlib
import re
from typing import TYPE_CHECKING, Any

from ...._internal._losses import lost
from ._codec import diagram_models
from ._constants import CELL_ID_PREFIX, HOST, PAGE_NAME_RE, STENCIL_PREFIX
from ._edges import edge_element, edge_label, edge_text
from ._model import Cell, absolute_box, page_cells
from ._paint import label_texts, paints
from ._shapes import shape_outline
from ._stencil import stencil_parts

if TYPE_CHECKING:
    from xml.etree import ElementTree

    from ....document import Document
    from ....model.elements.core import Element

__all__ = ["read_drawio"]

_NAMED = ("ellipse", "rhombus", "triangle", "image", "line", "text", "swimlane", "label", "icon", "group",
          "edgeLabel", "doubleEllipse", "cloud", "hexagon", "cylinder", "actor")
_RICH_RE = re.compile(r"<(?:b|i|u|font|strong|em|span\s+style)\b", re.IGNORECASE)
_SWIMLANE_HEADER = 23.0
_ROUNDING = 0.15
_ARC_SIZE = 20.0


def _shape_name(style: dict[str, str]) -> str:
    if "shape" in style:
        return style["shape"]
    return next((name for name in style if name in _NAMED and style[name] == ""), "rect")


def _translated(d: str, x: float, y: float, attributes: dict[str, Any]) -> Element:
    from ....model.elements.shapes import Path

    path = Path(d, **attributes)
    if x or y:
        path.set("transform", f"translate({x:g} {y:g})")
    return path


def _parts(cell: Cell, box: tuple[float, float, float, float]) -> list[Element]:
    """The shapes drawing a vertex's box (none for text, groups and labels-only cells)."""
    from ....model.elements.shapes import Ellipse, Rect
    from ....model.elements.structure import Image

    style, (x, y, w, h) = cell.style, box
    name = _shape_name(style)
    attributes = paints(style, box)
    if name in ("text", "edgeLabel", "group") or "group" in style:
        if attributes["fill"] == "none" and attributes["stroke"] == "none":
            return []
        name = "rect"
    if name == "image":
        source = style.get("image", "")
        if source.startswith("data:") and ";base64," not in source:
            kind, _, data = source.partition(",")
            source = f"{kind};base64,{data}"
        image = Image(None, x, y, w, h, preserve_aspect_ratio="none" if style.get("imageAspect") == "0" else None)
        image.set("xlink:href", source)
        return [image]
    if name == "ellipse":
        return [Ellipse(x + w / 2, y + h / 2, w / 2, h / 2, **attributes)]
    if name in ("rect", "label", "icon"):
        radius = None
        if style.get("rounded") == "1":
            arc = float(style.get("arcSize") or (_ARC_SIZE if style.get("absoluteArcSize") == "1" else _ROUNDING * 100))
            radius = arc / 2 if style.get("absoluteArcSize") == "1" else min(w, h) * arc / 100
        return [Rect(x, y, w, h, rx=radius, **attributes)]
    if name == "swimlane":
        header = float(style.get("startSize") or _SWIMLANE_HEADER)
        line = {**attributes, "fill": "none"}
        return [Rect(x, y, w, h, **attributes), _translated(f"M0 {header:g} H{w:g}", x, y, line)]
    if name.startswith(STENCIL_PREFIX):
        try:
            pieces = [(part.d, part.fill, part.stroke) for part in stencil_parts(name, w, h)]
        except ValueError:
            lost("unreadable draw.io stencil drawn as its box", "unreadable draw.io stencils drawn as their boxes")
            return [Rect(x, y, w, h, **attributes)]
    else:
        outline = shape_outline(name, w, h, style)
        if outline is None:
            lost("draw.io shape drawn as its box", "draw.io shapes drawn as their boxes", details=[name])
            return [Rect(x, y, w, h, **attributes)]
        pieces = [(d, filled, True) for d, filled in outline]
    return [_translated(d, x, y, {**attributes, **({} if filled else {"fill": "none"}),
                                  **({} if stroked else {"stroke": "none"})}) for d, filled, stroked in pieces]


def _transform(style: dict[str, str], box: tuple[float, float, float, float]) -> str | None:
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    words = []
    rotation = float(style.get("rotation") or 0)
    if rotation:
        words.append(f"rotate({rotation:g} {cx:g} {cy:g})")
    flip_x, flip_y = style.get("flipH") == "1", style.get("flipV") == "1"
    if flip_x or flip_y:
        words.append(f"translate({cx:g} {cy:g}) scale({-1 if flip_x else 1} {-1 if flip_y else 1}) "
                     f"translate({-cx:g} {-cy:g})")
    return " ".join(words) or None


def _vertex(cell: Cell, box: tuple[float, float, float, float]) -> tuple[Element | None, Element | None]:
    """The element drawing a vertex with its label, and the element a connector glues to."""
    from ....model.elements.structure import A, Group

    parts = _parts(cell, box)
    if _RICH_RE.search(cell.value) and cell.style.get("html") == "1":
        lost("rich-text label formatting dropped", "rich-text label formatting dropped")
    header = (box[0], box[1], box[2], float(cell.style.get("startSize") or _SWIMLANE_HEADER))
    texts = label_texts(cell.value, cell.style, header if _shape_name(cell.style) == "swimlane" else box)
    transform = _transform(cell.style, box)
    if not parts and not texts:
        element: Element | None = None
    elif len(parts) + len(texts) == 1 and transform is None:
        element = (parts or texts)[0]
    else:
        element = Group(*parts, *texts, transform=transform)
    if element is not None and cell.link:
        element = A(element, href=cell.link)
    glue = parts[0] if parts else (texts[0] if len(texts) == 1 and transform is None else element)
    return element, glue


def _keep_id(element: Element | None, name: str) -> None:
    """Give *element* the id of the cell it draws, when that is a valid id (draw.io's own ``"2"`` is not) that
    svgwriter did not make up."""
    if element is None or not name or name.startswith(CELL_ID_PREFIX) or element.attributes.get("id") is not None:
        return
    with contextlib.suppress(ValueError):
        element.id = name


def _page(model: ElementTree.Element, sized: bool) -> Document:
    from ....document import Document
    from ....model.elements.shapes import Connector
    from ....model.elements.structure import A, Group, Layer
    from ....model.elements.text import Text

    width, height = float(model.get("pageWidth") or 0), float(model.get("pageHeight") or 0)
    doc = Document(width, height) if sized and width > 0 and height > 0 else Document()
    cells = page_cells(model)
    by_id = {cell.id: cell for cell in cells}
    root_ids = {cell.id for cell in cells if cell.parent is None}
    layers = [cell for cell in cells if cell.parent in root_ids and not cell.vertex and not cell.edge]
    named = len(layers) > 1 or any(layer.value for layer in layers)
    containers: dict[str, Any] = {}
    for layer in layers:
        containers[layer.id] = doc.add(Layer(label=layer.value or None, visible=layer.visible,
                                             locked=layer.style.get("locked") == "1")) if named else doc.root
    nesting = {cell.parent for cell in cells if cell.vertex}
    glue: dict[str, Element] = {}
    boxes: dict[str, tuple[float, float, float, float]] = {}
    pending: list[tuple[Cell, Any, Element]] = []
    for cell in cells:
        if cell.id in containers or cell.id in root_ids:
            continue
        holder = containers.get(cell.parent or "", doc.root)
        if cell.edge or (cell.vertex and by_id.get(cell.parent or "", cell).edge):
            pending.append((cell, holder, holder.add(Group())))
            continue
        if not cell.vertex:
            continue
        box = absolute_box(cell, by_id, boxes)
        element, end = _vertex(cell, box)
        _keep_id(end if end is not None else element, cell.id)
        if "group" in cell.style or _shape_name(cell.style) == "swimlane" or cell.id in nesting:
            group = holder.add(Group(element) if element is not None else Group())
            containers[cell.id] = group
            end = end or group
        elif element is not None:
            holder.add(element)
        if end is not None:
            glue[cell.id] = end
    routes: dict[str, Any] = {}
    for cell, holder, placeholder in pending:
        index = holder.children.index(placeholder)
        holder.remove(placeholder)
        parent = by_id.get(cell.parent or "")
        if cell.edge:
            origin = absolute_box(parent, by_id, boxes)[:2] if parent is not None and parent.vertex else (0.0, 0.0)
            made, route = edge_element(cell, glue, by_id, boxes, origin)
            routes[cell.id] = route
            _keep_id(made, cell.id)
            label = edge_text(cell, route)
            if isinstance(made, Connector) and isinstance(label, Text):
                holder.insert(index, A(made, href=cell.link) if cell.link else made)
                made.label = label
                continue
            if label is not None:
                holder.insert(index, label)
        else:
            made = edge_label(cell, routes.get(cell.parent or "", []))
        if made is not None:
            holder.insert(index, A(made, href=cell.link) if cell.link else made)
    for element in [e for e in doc.root.iter() if e.tag == "g" and not len(e) and e is not doc.root]:
        if element.parent is not None and not element.attributes.get("inkscape:groupmode"):
            element.parent.remove(element)
    return doc if sized and width > 0 and height > 0 else doc.fit_to_content(padding=10)


def read_drawio(data: bytes, *, page: int | None = 0) -> Document | list[Document]:
    """A draw.io diagram as documents of native SVG elements, one per page.

    Vertices become rectangles, ellipses, built-in shapes (rhombus, triangle, cylinder, document, cloud, ...),
    inline stencils drawn from their paths, and pictures; labels become text placed by their alignment.
    Edges joining two shapes become connectors glued to them (so they follow when the shapes move), other
    edges paths through their waypoints, with arrowheads as markers. Groups and containers become ``<g>``,
    named layers :class:`~svgwriter.Layer`, links ``<a>``.

    Parameters
    ----------
    data : bytes
        A ``.drawio`` file (pages plain or compressed), a ``.drawio.svg`` or ``.drawio.png``, or draw.io's
        clipboard text.
    page : int or None, optional
        Zero-based page to read, or None for every page. Defaults to 0.

    Returns
    -------
    Document or list of Document
        The page; a list of every page when *page* is None. A file svgwriter wrote keeps its page size;
        any other diagram is fitted to its drawing.

    Raises
    ------
    ValueError
        If the data holds no diagram or no page *page*.

    Examples
    --------
    >>> from svgwriter.formats.export._drawio._read import read_drawio
    >>> data = (b'<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
    ...         b'<mxCell id="2" value="Start" style="ellipse;fillColor=#dae8fc;" vertex="1" parent="1">'
    ...         b'<mxGeometry x="20" y="20" width="80" height="40" as="geometry"/></mxCell></root></mxGraphModel>')
    >>> doc = read_drawio(data)
    >>> [element.tag for element in doc.root.iter()][1:]
    ['g', 'ellipse', 'text']
    """
    from xml.etree import ElementTree

    try:
        pages = diagram_models(data)
        sized = any(mark in data for mark in (f'host="{HOST}"'.encode(), f"host=&quot;{HOST}&quot;".encode(),
                                               f"host%3D%22{HOST}%22".encode()))
    except ElementTree.ParseError as error:
        raise ValueError(f"not a readable draw.io diagram ({error})") from error
    if page is None:
        return [_named(_page(model, sized), name) for name, model in pages]
    if not 0 <= page < len(pages):
        raise ValueError(f"the diagram has {len(pages)} page{'s' if len(pages) != 1 else ''}, not a page {page}")
    return _named(_page(pages[page][1], sized), pages[page][0])


def _named(doc: Document, name: str | None) -> Document:
    """*doc* titled with its page's name, unless that is the name draw.io or svgwriter makes up (``Page-1``)."""
    if name and not PAGE_NAME_RE.fullmatch(name):
        doc.accessible_title(name)
    return doc
