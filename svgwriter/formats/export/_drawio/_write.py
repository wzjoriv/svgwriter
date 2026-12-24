"""
draw.io diagrams out: each drawing a page of editable cells, connectors glued to the shapes they join.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import TYPE_CHECKING, Any, cast
from xml.etree import ElementTree

from ...._internal._losses import lost
from ....model.attributes.connectors import drawn_ids, head_kind
from .._fallback import FALLBACK_DPI, Fallback, effect_scale, every_text
from .._nodes import centered_on, connector_labels, is_wire, outline_points, wire_ends, wire_of
from ._cells import Cell, font_style, image_cell, item_cell, paint_style, text_cell
from ._codec import clipboard_text, compress, format_style, png_with_diagram, svg_with_diagram
from ._constants import (
    ARROWS,
    CELL_ID,
    HOST,
    LABEL_TOLERANCE,
    LAYER_ID,
    PAGE_NAME,
    RESERVED_IDS,
    ROOT_ID,
    SHAPE_ELLIPSE,
    SHAPE_RECT,
    SHAPE_RHOMBUS,
    SHAPE_STENCIL,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ...._internal._flat._flatten import Item, Point, Scene
    from ...._internal._flat._text_runs import TextRun
    from ....document import Document
    from ....model.elements.core import Element

__all__ = ["drawio_model", "to_drawio"]

_LABELLED = (SHAPE_RECT, SHAPE_ELLIPSE, SHAPE_RHOMBUS, SHAPE_STENCIL)
_MARKER_ENDS = {"marker-start": "startArrow", "marker-end": "endArrow"}


def _edge(item: Item) -> Cell:
    """A draw.io edge for a connector, glued to the cells of its ends once they are known."""
    _, points = outline_points(item)
    source = item.source
    assert source is not None
    kind = getattr(source, "kind", "straight")
    style: dict[str, Any] = {"html": 1, "rounded": 0, "endArrow": "none", "startArrow": "none",
                             **paint_style(item, closed=False)}
    style.pop("fillColor", None)
    if kind == "elbow":
        style["edgeStyle"] = "orthogonalEdgeStyle"
    elif kind == "curved":
        style.update(edgeStyle="orthogonalEdgeStyle", curved=1)
    return Cell("edge", style, points=points if kind == "elbow" else [points[0], points[-1]], element=source,
                link=item.link, ends=wire_ends(source))


def _arrow(cell: Cell, name: str, marker: Element) -> None:
    found = head_kind(marker, name)
    if found not in ARROWS:
        lost("marker drawn as a draw.io arrowhead", "markers drawn as draw.io arrowheads")
    key = _MARKER_ENDS.get(name)
    if key is not None:
        cell.style[key] = ARROWS.get(found or "", "block")
        cell.style[key.replace("Arrow", "Fill")] = 0 if found == "arrow" else 1


def _label(cell: Cell | None, run: TextRun, single: bool) -> bool:
    """Make *run* the label of *cell* when it is a one-run text centered on that shape; whether it did."""
    if cell is None or cell.kind not in _LABELLED or cell.value or cell.box is None or not single:
        return False
    if run.source is None or cell.element is None or run.source.parent is not cell.element.parent:
        return False
    if not centered_on(run, cell.box, LABEL_TOLERANCE):
        return False
    cell.value = run.text
    cell.style.update(font_style(run, run.size * math.sqrt(abs(run.matrix.determinant))))
    return True


def _edge_label(cell: Cell, run: TextRun) -> None:
    """Make a connector's one-run label the value of its edge, offset from the edge's middle to where it sits."""
    size = run.size * math.sqrt(abs(run.matrix.determinant))
    width = run.width * math.sqrt(abs(run.matrix.determinant))
    center = (run.matrix.e + width / 2, run.matrix.f - size * 0.35)
    middle = _middle(cell.points)
    cell.value = run.text
    cell.style.update(font_style(run, size), labelBackgroundColor="none")
    cell.offset = (center[0] - middle[0], center[1] - middle[1])


def _middle(points: list[Point]) -> Point:
    """The point halfway along the polyline through *points*."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:], strict=False)]
    goal = sum(lengths) / 2
    for (a, b), length in zip(zip(points, points[1:], strict=False), lengths, strict=True):
        if goal <= length and length > 0:
            t = goal / length
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        goal -= length
    return points[-1]


def _cells(scene: Scene) -> list[Cell]:
    """The cells of one page, in paint order, connectors, their labels and marker heads resolved."""
    from ...._internal._flat._text_runs import TextRun
    sources = [entry[0] if isinstance(entry, tuple) else entry.source for entry in scene.painted_with_text()]
    drawn = drawn_ids(sources)
    labels = connector_labels(sources)
    runs = Counter(id(run.source) for run in scene.texts)
    cells: list[Cell] = []
    wires: dict[int, Cell] = {}
    heads: set[tuple[int, str]] = set()
    for entry in scene.painted_with_text():
        if isinstance(entry, tuple):
            cells.append(image_cell(*entry))
            continue
        if isinstance(entry, TextRun):
            wire = wires.get(id(labels.get(id(entry.source))))
            if wire is not None and not wire.value and runs[id(entry.source)] == 1:
                _edge_label(wire, entry)
            elif not _label(cells[-1] if cells else None, entry, runs[id(entry.source)] == 1):
                cells.append(text_cell(entry))
            continue
        owner = wire_of(entry)
        if owner is not None and id(owner[0]) in wires:
            if (id(owner[0]), owner[1]) not in heads:
                heads.add((id(owner[0]), owner[1]))
                _arrow(wires[id(owner[0])], owner[1], owner[2])
            continue
        if is_wire(entry.source, drawn):
            cell = _edge(entry)
            wires[id(entry.source)] = cell
            cells.append(cell)
            continue
        cells.append(item_cell(entry))
    return cells


def _groups(cells: list[Cell], layer_of: dict[int, str]) -> list[Cell]:
    """Group cells for each ``<g>`` holding two or more shapes, members moved inside; the cells in order."""
    def chain(cell: Cell) -> list[Element]:
        found, node = [], cell.element.parent if cell.element is not None else None
        while node is not None and node.parent is not None:
            if node.tag == "g" and node.get("inkscape:groupmode") != "layer":
                found.append(node)
            node = node.parent
        return found[::-1]

    shapes = [cell for cell in cells if cell.box is not None]
    counts = Counter(id(group) for cell in shapes for group in chain(cell))
    made: dict[int, Cell] = {}
    ordered: list[Cell] = []
    for cell in cells:
        parent = layer_of[id(cell)]
        if cell.box is not None:
            for group in chain(cell):
                if counts[id(group)] < 2:
                    continue
                if id(group) not in made:
                    made[id(group)] = Cell("group", {"group": ""}, element=group, id=f"g{id(group)}", parent=parent)
                    ordered.append(made[id(group)])
                parent = made[id(group)].id
        cell.parent = parent
        ordered.append(cell)
    for group in reversed(made.values()):  # inner groups first: an outer group's box holds theirs
        boxes = [cell.box for cell in ordered if cell.parent == group.id and cell.box is not None]
        left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
        group.box = (left, top, max(b[0] + b[2] for b in boxes) - left, max(b[1] + b[3] for b in boxes) - top)
    return ordered


def _geometry(parent: ElementTree.Element, cell: Cell, offset: tuple[float, float]) -> None:
    def number(value: float) -> str:
        return format_style({"v": float(value)})[2:-1]

    if cell.box is not None:
        x, y, w, h = cell.box
        ElementTree.SubElement(parent, "mxGeometry", {"x": number(x - offset[0]), "y": number(y - offset[1]),
                                                       "width": number(w), "height": number(h), "as": "geometry"})
        return
    geometry = ElementTree.SubElement(parent, "mxGeometry", {"relative": "1", "as": "geometry"})
    if cell.offset is not None:
        ElementTree.SubElement(geometry, "mxPoint", {"x": number(cell.offset[0]), "y": number(cell.offset[1]),
                                                     "as": "offset"})
    if not cell.points:
        return
    for point, role in ((cell.points[0], "sourcePoint"), (cell.points[-1], "targetPoint")):
        ElementTree.SubElement(geometry, "mxPoint", {"x": number(point[0]), "y": number(point[1]), "as": role})
    if len(cell.points) > 2:
        array = ElementTree.SubElement(geometry, "Array", {"as": "points"})
        for x, y in cell.points[1:-1]:
            ElementTree.SubElement(array, "mxPoint", {"x": number(x), "y": number(y)})


def _layer_element(element: Element | None) -> Element | None:
    """The nearest ``<g>`` around *element* that is a layer, or None."""
    node = element
    while node is not None and node.get("inkscape:groupmode") != "layer":
        node = node.parent
    return node


def _layer_refs(scene: Scene) -> dict[int, Any]:
    """The flattening's layer reference of each layer element, by ``id`` of the element."""
    refs: dict[int, Any] = {}
    for item in scene.items:
        layer = _layer_element(item.source)
        if layer is not None and item.layer is not None:
            refs.setdefault(id(layer), item.layer)
    return refs


def _model(scene: Scene, bare: bool) -> ElementTree.Element:
    cells = _cells(scene)
    model = ElementTree.Element("mxGraphModel", {} if bare else {
        "grid": "1", "gridSize": "10", "guides": "1", "tooltips": "1", "connect": "1", "arrows": "1", "fold": "1",
        "page": "1", "pageScale": "1", "pageWidth": f"{scene.width:g}", "pageHeight": f"{scene.height:g}",
        "math": "0", "shadow": "0"})
    root = ElementTree.SubElement(model, "root")
    ElementTree.SubElement(root, "mxCell", {"id": ROOT_ID})
    layers: dict[Any, str] = {}
    layer_of: dict[int, str] = {}
    refs = _layer_refs(scene)
    for cell in cells:
        ref = refs.get(id(_layer_element(cell.element)))
        if ref not in layers:
            layers[ref] = LAYER_ID if not layers else f"layer-{len(layers)}"
        layer_of[id(cell)] = layers[ref]
    if not layers:
        layers[None] = LAYER_ID
    for ref, layer in layers.items():
        attributes = {"id": layer, "parent": ROOT_ID}
        if ref is not None:
            attributes["value"] = ref.name
            if not ref.visible:
                attributes["visible"] = "0"
            if ref.locked:
                attributes["style"] = "locked=1;"
        ElementTree.SubElement(root, "mxCell", attributes)
    ordered = _groups(cells, layer_of)
    owner: dict[str, str] = {}
    renamed: dict[str, str] = {}
    taken = {*RESERVED_IDS, *layers.values()}
    for number, cell in enumerate(ordered, start=2):
        own = _own_id(cell)
        name = own if own is not None and own not in taken else CELL_ID.format(number=number)
        taken.add(name)
        if cell.id:
            renamed[cell.id] = name
        cell.id = name
    for cell in ordered:
        cell.parent = renamed.get(cell.parent, cell.parent)
    for cell in ordered:
        node = cell.element
        while cell.kind != "edge" and node is not None:
            if node.attributes.get("id") is not None:
                owner.setdefault(str(node.attributes["id"]), cell.id)
            node = node.parent
    boxes = {cell.id: cell.box for cell in ordered}
    for cell in ordered:
        _write_cell(root, cell, owner, boxes)
    return model


def _own_id(cell: Cell) -> str | None:
    """The id of the element a shape or edge cell draws, kept as the cell's id; None for other cells."""
    if cell.kind == "group" or cell.element is None:
        return None
    found = cell.element.attributes.get("id")
    return None if found is None else str(found)


def _write_cell(root: ElementTree.Element, cell: Cell, owner: dict[str, str], boxes: dict[str, Any]) -> None:
    if cell.kind == "edge":
        _pin_ends(cell, owner, boxes)
    attributes = {"id": cell.id, "value": cell.value, "style": format_style(cell.style), "parent": cell.parent}
    if cell.kind == "group":
        attributes.update(vertex="1", connectable="0")
    elif cell.box is not None:
        attributes["vertex"] = "1"
    else:
        attributes["edge"] = "1"
        for name, end in zip(("source", "target"), cell.ends, strict=True):
            if end is not None and end in owner:
                attributes[name] = owner[end]
    holder = root
    if cell.link:
        holder = ElementTree.SubElement(root, "UserObject", {"label": cell.value, "link": cell.link, "id": cell.id})
        del attributes["id"], attributes["value"]
    node = ElementTree.SubElement(holder, "mxCell", attributes)
    parent_box = boxes.get(cell.parent)
    _geometry(node, cell, (parent_box[0], parent_box[1]) if parent_box else (0.0, 0.0))


def _pin_ends(cell: Cell, owner: dict[str, str], boxes: dict[str, Any]) -> None:
    """Fix where an elbow connector leaves and meets its shapes, so draw.io routes it as it was drawn."""
    if cell.style.get("edgeStyle") is None or cell.style.get("curved") or len(cell.points) < 2:
        return
    for end, point, prefix in ((cell.ends[0], cell.points[0], "exit"), (cell.ends[1], cell.points[-1], "entry")):
        box = boxes.get(owner.get(end or "", ""))
        if box is None or box[2] <= 0 or box[3] <= 0:
            continue
        cell.style[f"{prefix}X"] = float((point[0] - box[0]) / box[2])
        cell.style[f"{prefix}Y"] = float((point[1] - box[1]) / box[3])
        cell.style[f"{prefix}Dx"] = 0
        cell.style[f"{prefix}Dy"] = 0


def _title(document: Document, number: int) -> str:
    from ....model.elements.structure import Title

    titles = [child for child in document.root.children if isinstance(child, Title)]
    words = "".join(part for part in titles[0].children if isinstance(part, str)).strip() if titles else ""
    return words or PAGE_NAME.format(number=number)


def drawio_model(document: Document, *, fallback: Fallback = "image", dpi: float = FALLBACK_DPI) -> str:
    """A bare ``<mxGraphModel>`` of *document* (no page settings), as draw.io copies and pastes it."""
    from ...._internal._flat._flatten import flatten

    scene = flatten(document, handled=frozenset({"image"}), keep_text=every_text, effect_scale=effect_scale(fallback, dpi))
    return ElementTree.tostring(_model(scene, bare=True), encoding="unicode")


def to_drawio(documents: Document | Sequence[Document], *, compressed: bool = False, container: str = "xml",
              fallback: Fallback = "image", dpi: float = FALLBACK_DPI) -> str | bytes:
    """A draw.io file with one page per drawing, every part an editable cell.

    Parameters
    ----------
    documents : Document or sequence of Document
        The drawings, one page each.
    compressed : bool, optional
        Write each page compressed, as older draw.io versions do. Defaults to False: plain XML.
    container : {"xml", "svg", "png", "clipboard"}, optional
        What to write: a ``.drawio`` file, an SVG of the first page holding the diagram (a ``.drawio.svg``),
        a PNG of it holding the diagram (a ``.drawio.png``), or the first page as draw.io's clipboard text.
        Defaults to "xml"; the extensions choose the files.
    fallback : {"image", "drop"}, optional
        What happens to elements with filters or masks: ``"image"`` embeds a picture of them, ``"drop"``
        keeps their shapes without the effect. Defaults to "image".
    dpi : float, optional
        Resolution of those pictures. Defaults to 192.

    Returns
    -------
    str or bytes
        The file (bytes for a PNG).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._drawio._write import to_drawio
    >>> doc = svg.Document(100, 40)
    >>> wire = doc.line(doc.rect(0, 10, 20, 20, fill="gold"), doc.circle(85, 20, 10, fill="teal"), stroke="black")
    >>> text = to_drawio(doc)
    >>> text.count('vertex="1"'), text.count('edge="1"'), 'source="rect1"' in text
    (2, 1, True)
    """
    from ...._internal._flat._flatten import flatten
    pages = list(documents) if isinstance(documents, (list, tuple)) else [cast("Document", documents)]
    if container == "clipboard":
        return clipboard_text(drawio_model(pages[0], fallback=fallback, dpi=dpi))
    mxfile = ElementTree.Element("mxfile", {"host": HOST, "type": "device", "pages": str(len(pages))})
    scale = effect_scale(fallback, dpi)
    for number, document in enumerate(pages, start=1):
        scene = flatten(document, handled=frozenset({"image"}), keep_text=every_text, effect_scale=scale)
        diagram = ElementTree.SubElement(mxfile, "diagram", {"id": f"page-{number}", "name": _title(document, number)})
        model = _model(scene, bare=False)
        if compressed:
            diagram.text = compress(ElementTree.tostring(model, encoding="unicode"))
        else:
            diagram.append(model)
    ElementTree.indent(mxfile, space=" ")
    text = ElementTree.tostring(mxfile, encoding="unicode")
    if container == "svg":
        return svg_with_diagram(pages[0].to_string(), text)
    if container == "png":
        return png_with_diagram(pages[0].export("png"), text)  # type: ignore[arg-type]
    return text

