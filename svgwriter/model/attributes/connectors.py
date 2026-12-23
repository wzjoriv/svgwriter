"""
Connector ends shared by the exporters: the elements a connector can glue to, and the head a marker draws.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from ..._internal._constants import (
    AUTO_ORIENTS,
    HEAD_ENDS,
    HEAD_OUTLINES,
    HEAD_TOLERANCE,
    MARKER_DEFAULT_SIZE,
    MARKER_PROPERTIES,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ..elements.core import Element

__all__ = ["drawn_ids", "head_kind", "marker_length"]


def drawn_ids(sources: Iterable[Element | None]) -> set[str]:
    """The ids of *sources* and their ancestors: the elements a connector can be glued to.

    Parameters
    ----------
    sources : iterable of Element or None
        The elements drawn on a page or slide.

    Returns
    -------
    set of str
        Every id found on them or above them.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.attributes.connectors import drawn_ids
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


def marker_length(marker: Element, name: str, default: float) -> float:
    """The user-unit length of attribute *name* on *marker*, or *default* when it has none."""
    from ..units.lengths import Length

    value = marker.get(name)
    return float(Length.from_string(value).to_user_units()) if value is not None else default


def head_kind(marker: Element, name: str) -> str | None:
    """The DrawingML line end a ``<marker>`` draws at end *name*, or None when it draws none of them.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.attributes.connectors import head_kind
    >>> head_kind(svg.Marker(svg.Circle(1, 1, 1), marker_width=2, marker_height=2), "marker-end")
    'oval'
    """
    from .viewbox import ViewBox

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
    width = box.width if box is not None else marker_length(marker, "markerWidth", MARKER_DEFAULT_SIZE)
    height = box.height if box is not None else marker_length(marker, "markerHeight", MARKER_DEFAULT_SIZE)
    if not width or not height:
        return None
    orient = str(marker.get("orient") or "0")
    if shape.tag == "circle":
        center = ((float(shape.get("cx") or 0) - left) / width, (float(shape.get("cy") or 0) - top) / height)
        radius = float(shape.get("r") or 0)
        whole = math.isclose(2 * radius, width, rel_tol=HEAD_TOLERANCE) and math.isclose(width, height)
        return "oval" if whole and all(math.isclose(c, 0.5, abs_tol=HEAD_TOLERANCE) for c in center) else None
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
