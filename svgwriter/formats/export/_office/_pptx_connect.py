"""
PowerPoint connectors out: lines glued to the shapes drawn for their ends, with their markers as line ends.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ...._internal._constants import (
    CONNECTION_END,
    CONNECTION_START,
    CONNECTOR_KINDS,
    CONNECTOR_TYPE,
    MARKER_DEFAULT_SIZE,
    PLACED_MARKER,
)
from . import require
from ._constants import (
    HEAD_ENDS,
    HEAD_OUTLINES,
    HEAD_SIZES,
    HEAD_TOLERANCE,
    LINE_END_TAGS,
    MARKER_PROPERTIES,
    P_NS,
    SITE_BOTTOM,
    SITE_LEFT,
    SITE_RIGHT,
    SITE_TOP,
)
from ._drawingml import _a, line_style
from ._pptx_shapes import Place, paint

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ...._internal._flat._flatten import Item
    from ....model.elements.core import Element

AUTO_ORIENTS = frozenset({"auto", "auto-start-reverse"})


def drawn_ids(sources: Iterable[Element | None]) -> set[str]:
    """The ids of *sources* and their ancestors: the elements a connector can be glued to.

    Parameters
    ----------
    sources : iterable of Element or None
        The elements drawn on a slide.

    Returns
    -------
    set of str
        Every id found on them or above them.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._pptx_connect import drawn_ids
    >>> box = svg.group(svg.Rect(0, 0, 5, 5), id="box")
    >>> drawn_ids([box[0], None])
    {'box'}
    """
    found: set[str] = set()
    for source in sources:
        node = source
        while node is not None:
            name = node.attributes.get("id")
            if name is not None:
                found.add(str(name))
            node = node.parent
    return found


def is_wire(source: Element | None, drawn: set[str]) -> bool:
    """Whether *source* is a connector PowerPoint can draw natively: both ends drawn and every marker resolved.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._pptx_connect import is_wire
    >>> doc = svg.Document(100, 20)
    >>> wire = doc.connector(doc.circle(10, 10, 5), doc.circle(90, 10, 5))
    >>> is_wire(wire, {wire.start.id, wire.end.id}), is_wire(wire, {wire.start.id})
    (True, False)
    """
    if source is None or CONNECTOR_TYPE not in source.attributes:
        return False
    ends = [source.attributes.get(name) for name in (CONNECTION_START, CONNECTION_END)]
    if any(end is None or str(end).lstrip("#") not in drawn for end in ends):
        return False
    return not any(source.get(name) not in (None, "none") for name in MARKER_PROPERTIES)


def connector(slide: Any, item: Item, place: Place) -> Any:
    """A native connector along the outline of *item*, with its line; :func:`glue` ties it to its ends.

    Examples
    --------
    >>> import io, pptx
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 40)
    >>> _ = doc.connector(doc.rect(0, 0, 20, 20), doc.rect(80, 0, 20, 20), stroke="black")
    >>> slide = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]
    >>> [shape.shape_type for shape in slide.shapes][-1]
    <MSO_SHAPE_TYPE.LINE: 9>
    """
    shapes_module = require("pptx.enum.shapes")
    from ....ops import to_skia

    source = item.source
    assert source is not None
    outline = to_skia(item.data)
    count = outline.countPoints()
    first, last = outline.getPoint(0), outline.getPoint(max(count - 1, 0))
    x1, y1, _, _ = place.emu(first.x(), first.y(), 0, 0)
    x2, y2, _, _ = place.emu(last.x(), last.y(), 0, 0)
    elbow = source.attributes[CONNECTOR_TYPE] == CONNECTOR_KINDS["elbow"]
    kind = shapes_module.MSO_CONNECTOR.ELBOW if elbow else shapes_module.MSO_CONNECTOR.STRAIGHT
    shape = slide.shapes.add_connector(kind, x1, y1, x2, y2)
    element = shape._element
    style = element.find(f"{{{P_NS}}}style")
    if style is not None:
        element.remove(style)
    if item.stroke is None or item.stroke_width <= 0:
        shape.line.fill.background()
    else:
        paint(shape.line.fill, item.stroke, item.stroke_opacity)
        shape.line.width = round(item.stroke_width * place.scale)
        line_style(element.spPr.find(_a("ln")), item.stroke_width, item.dashes, item.linecap, item.linejoin,
                   item.miter_limit)
    return shape


def glue(shape: Any, item: Item, glued: dict[str, Any]) -> None:
    """Tie connector *shape* to the shapes drawn for the ends of *item*, on the sides facing each other."""
    source = item.source
    assert source is not None
    ends = [glued.get(str(source.attributes[name]).lstrip("#")) for name in (CONNECTION_START, CONNECTION_END)]
    dx, dy = shape.end_x - shape.begin_x, shape.end_y - shape.begin_y
    sites = (SITE_RIGHT, SITE_LEFT) if dx >= 0 else (SITE_LEFT, SITE_RIGHT)
    if abs(dy) > abs(dx):
        sites = (SITE_BOTTOM, SITE_TOP) if dy >= 0 else (SITE_TOP, SITE_BOTTOM)
    if ends[0] is not None:
        shape.begin_connect(ends[0], sites[0])
    if ends[1] is not None:
        shape.end_connect(ends[1], sites[1])


def line_end(item: Item, wires: dict[int, tuple[Any, Item]]) -> bool:
    """Write the marker *item* belongs to as a line end of its connector, if it is one PowerPoint has.

    Parameters
    ----------
    item : Item
        A flattened item, perhaps part of a marker placed on a connector.
    wires : dict of int to (connector shape, Item)
        The native connectors drawn so far, by ``id`` of their source element.

    Returns
    -------
    bool
        Whether the item became a line end (and is not to be drawn).

    Examples
    --------
    >>> import io, pptx
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 40)
    >>> _ = doc.connector(doc.rect(0, 0, 20, 20), doc.rect(80, 0, 20, 20), stroke="black", marker_end="arrow")
    >>> slide = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]
    >>> len(slide.shapes), "tailEnd" in slide.shapes[-1]._element.xml
    (3, True)
    """
    node = item.source
    while node is not None and PLACED_MARKER not in node.__dict__:
        node = node.parent
    if node is None:
        return False
    owner, name, marker = node.__dict__[PLACED_MARKER]
    wire = wires.get(id(owner))
    tag = LINE_END_TAGS.get(name)
    if wire is None or tag is None:
        return False
    shape, line = wire
    if line.stroke is None or item.fill is None or item.fill.hex != line.stroke.hex:
        return False
    if not math.isclose(item.fill_opacity, line.stroke_opacity) or (item.stroke is not None and item.stroke_width > 0):
        return False
    kind = _head_kind(marker, name)
    if kind is None:
        return False
    outline = shape._element.spPr.find(_a("ln"))
    end = outline.makeelement(_a(tag), {"type": kind, "w": _head_size(marker, "markerHeight"),
                                       "len": _head_size(marker, "markerWidth")})
    tail = outline.find(_a("tailEnd"))
    if tail is not None and tag == "headEnd":
        tail.addprevious(end)
    else:
        outline.append(end)
    return True


def _length(marker: Element, name: str, default: float) -> float:
    from ....model.units.lengths import Length

    value = marker.get(name)
    return float(Length.from_string(value).to_user_units()) if value is not None else default


def _head_size(marker: Element, name: str) -> str:
    """The DrawingML size nearest the marker's extent along *name*, in line widths."""
    extent = _length(marker, name, MARKER_DEFAULT_SIZE)
    return HEAD_SIZES[min(HEAD_SIZES, key=lambda size: abs(size - extent))]


def _head_kind(marker: Element, name: str) -> str | None:
    """The DrawingML line end a ``<marker>`` draws at end *name*, or None when it draws none of them."""
    from ....model.attributes.viewbox import ViewBox

    shapes = [child for child in marker if not isinstance(child, str)]
    if len(shapes) != 1 or str(marker.get("markerUnits") or "strokeWidth") != "strokeWidth":
        return None
    shape = shapes[0]
    if shape.get("transform") is not None:
        return None
    box = marker.get("viewBox")
    if box is not None and not isinstance(box, ViewBox):
        box = ViewBox.from_string(str(box))
    left, top = (box.min_x, box.min_y) if box is not None else (0.0, 0.0)
    width = box.width if box is not None else _length(marker, "markerWidth", MARKER_DEFAULT_SIZE)
    height = box.height if box is not None else _length(marker, "markerHeight", MARKER_DEFAULT_SIZE)
    if not width or not height:
        return None
    orient = str(marker.get("orient") or "0")
    if shape.tag == "circle":
        centre = ((float(shape.get("cx") or 0) - left) / width, (float(shape.get("cy") or 0) - top) / height)
        radius = float(shape.get("r") or 0)
        whole = math.isclose(2 * radius, width, rel_tol=HEAD_TOLERANCE) and math.isclose(width, height)
        return "oval" if whole and all(math.isclose(c, 0.5, abs_tol=HEAD_TOLERANCE) for c in centre) else None
    if shape.tag != "polygon" or orient not in AUTO_ORIENTS:
        return None
    corners = [((x - left) / width, (y - top) / height) for x, y in shape.points.tolist()]
    for kind, outline in HEAD_OUTLINES.items():
        if len(corners) == len(outline) and all(
                math.dist(corner, want) <= HEAD_TOLERANCE for corner, want in zip(corners, outline, strict=True)):
            if kind in HEAD_ENDS and name == MARKER_PROPERTIES[0] and orient != "auto-start-reverse":
                return None
            return kind
    return None
