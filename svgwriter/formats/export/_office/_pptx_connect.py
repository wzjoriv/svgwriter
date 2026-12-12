"""
PowerPoint connectors out: lines glued to the shapes drawn for their ends.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ...._internal._constants import CONNECTION_END, CONNECTION_START, CONNECTOR_KINDS, CONNECTOR_TYPE
from . import require
from ._constants import MARKER_PROPERTIES, P_NS, SITE_BOTTOM, SITE_LEFT, SITE_RIGHT, SITE_TOP
from ._drawingml import _a, line_style
from ._pptx_shapes import Place, freeform, paint

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item
    from ....model.elements.core import Element


def is_wire(source: Element | None) -> bool:
    """Whether *source* is a connector PowerPoint can draw natively: two ends and no markers."""
    if source is None or CONNECTOR_TYPE not in source.attributes:
        return False
    if not (CONNECTION_START in source.attributes and CONNECTION_END in source.attributes):
        return False
    return not any(source.get(name) not in (None, "none") for name in MARKER_PROPERTIES)


def connector(slide: Any, item: Item, place: Place, glued: dict[str, Any]) -> Any:
    """A connector glued to the shapes drawn for its ends; a freeform when an end was not drawn."""
    shapes_module = require("pptx.enum.shapes")
    from ....ops import to_skia

    source = item.source
    assert source is not None
    ends = [glued.get(str(source.attributes[name]).lstrip("#")) for name in (CONNECTION_START, CONNECTION_END)]
    outline = to_skia(item.data)
    if ends[0] is None or ends[1] is None or outline.countPoints() < 2:
        return freeform(slide, item, place)
    first, last = outline.getPoint(0), outline.getPoint(outline.countPoints() - 1)
    x1, y1, _, _ = place.emu(first.x(), first.y(), 0, 0)
    x2, y2, _, _ = place.emu(last.x(), last.y(), 0, 0)
    elbow = source.attributes[CONNECTOR_TYPE] == CONNECTOR_KINDS["elbow"]
    kind = shapes_module.MSO_CONNECTOR.ELBOW if elbow else shapes_module.MSO_CONNECTOR.STRAIGHT
    connector = slide.shapes.add_connector(kind, x1, y1, x2, y2)
    dx, dy = x2 - x1, y2 - y1
    sites = (SITE_RIGHT, SITE_LEFT) if dx >= 0 else (SITE_LEFT, SITE_RIGHT)
    if abs(dy) > abs(dx):
        sites = (SITE_BOTTOM, SITE_TOP) if dy >= 0 else (SITE_TOP, SITE_BOTTOM)
    connector.begin_connect(ends[0], sites[0])
    connector.end_connect(ends[1], sites[1])
    element = connector._element
    style = element.find(f"{{{P_NS}}}style")
    if style is not None:
        element.remove(style)
    if item.stroke is None or item.stroke_width <= 0:
        connector.line.fill.background()
    else:
        paint(connector.line.fill, item.stroke, item.stroke_opacity)
        connector.line.width = round(item.stroke_width * place.scale)
        line_style(element.spPr.find(_a("ln")), item.stroke_width, item.dashes, item.linecap, item.linejoin,
                   item.miter_limit)
    return connector
