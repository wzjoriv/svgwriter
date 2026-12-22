"""
draw.io edges read as connectors (both ends on shapes) or paths through their waypoints, with their labels.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ._constants import ARROW_SIZE, GEOMETRY_TOLERANCE
from ._model import absolute_box
from ._paint import label_texts, marker, paints

if TYPE_CHECKING:
    from ....model.elements.core import Element
    from ._model import Box, Cell, Point

__all__ = ["edge_element", "edge_label", "edge_text", "port_name"]

_ORTHOGONAL = frozenset({"orthogonalEdgeStyle", "elbowEdgeStyle", "entityRelationEdgeStyle", "isometricEdgeStyle"})


def port_name(x: float, y: float) -> str | None:
    """The connector end name (``"right"``, ``"top_left"``, ...) at fractions *x*, *y* of a box, or None.

    Examples
    --------
    >>> port_name(1, 0.5), port_name(0, 0), port_name(0.3, 0)
    ('center_right', 'top_left', None)
    """
    from ....model.pathdata.data import BBox

    unit = BBox(0, 0, 1, 1)
    for name in BBox.point_names():
        point = unit.point(name)
        if math.isclose(point[0], x, abs_tol=GEOMETRY_TOLERANCE) and math.isclose(point[1], y, abs_tol=GEOMETRY_TOLERANCE):
            return name
    return None


def _border(box: Box, toward: Point) -> Point:
    """Where the line from *box*'s center toward *toward* leaves the box."""
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    if abs(dx) < GEOMETRY_TOLERANCE and abs(dy) < GEOMETRY_TOLERANCE:
        return cx, cy
    scale = min(w / 2 / abs(dx) if dx else math.inf, h / 2 / abs(dy) if dy else math.inf)
    return cx + dx * scale, cy + dy * scale


def _fixed(style: dict[str, str], prefix: str, box: Box) -> Point | None:
    if f"{prefix}X" not in style or f"{prefix}Y" not in style:
        return None
    x, y, w, h = box
    return (x + float(style[f"{prefix}X"]) * w + float(style.get(f"{prefix}Dx") or 0),
            y + float(style[f"{prefix}Y"]) * h + float(style.get(f"{prefix}Dy") or 0))


def _elbows(points: list[Point]) -> list[Point]:
    """*points* with a corner between each pair that is neither level nor plumb (horizontal first)."""
    out = points[:1]
    for point in points[1:]:
        last = out[-1]
        if abs(point[0] - last[0]) > GEOMETRY_TOLERANCE and abs(point[1] - last[1]) > GEOMETRY_TOLERANCE:
            out.append((point[0], last[1]))
        out.append(point)
    return out


def _markers(style: dict[str, str], width: float) -> dict[str, Any]:
    from ....library import markers

    found: dict[str, Any] = {}
    for end, attribute, size_key in (("end", "marker_end", "endSize"), ("start", "marker_start", "startSize")):
        name = marker(style, end)
        if name is not None:
            size = float(style.get(size_key) or ARROW_SIZE) / max(width, GEOMETRY_TOLERANCE)
            stroke = paints(style, edge=True)["stroke"]
            found[attribute] = getattr(markers, name)(size, color=None if stroke == "none" else stroke)
    return found


def edge_element(cell: Cell, glue: dict[str, Element], cells: dict[str, Cell], boxes: dict[str, Box],
                 origin: Point) -> tuple[Element | None, list[Point]]:
    """The element drawing an edge, and the route its labels sit on.

    A connector when both ends are shapes and the edge has no waypoints (or bends at right angles);
    otherwise a path through its points, ends on a shape meeting that shape's border.
    """
    from ....model.elements.shapes import Path
    from ....model.elements.shapes._connector import Connector

    style = cell.style
    attributes = {**paints(style, edge=True), "fill": "none"}
    attributes.update(_markers(style, attributes["stroke_width"]))
    ends = [glue.get(cell.source or ""), glue.get(cell.target or "")]
    shape_boxes = [absolute_box(cells[key], cells, boxes) if key in cells and cells[key].vertex else None
                   for key in (cell.source or "", cell.target or "")]
    orthogonal = style.get("edgeStyle") in _ORTHOGONAL
    waypoints = [(origin[0] + x, origin[1] + y) for x, y in cell.points]
    if ends[0] is not None and ends[1] is not None and (orthogonal or not waypoints):
        kind = "curved" if style.get("curved") == "1" else "elbow" if orthogonal else "straight"
        ports = []
        for prefix in ("exit", "entry"):
            ports.append(port_name(float(style[f"{prefix}X"]), float(style[f"{prefix}Y"]))
                         if f"{prefix}X" in style and f"{prefix}Y" in style else None)
        wire = Connector(ends[0], ends[1], kind=kind, start=ports[0], end=ports[1], **attributes)
        return wire, _route_of(wire)
    first = cell.ends.get("sourcePoint")
    last = cell.ends.get("targetPoint")
    start = (origin[0] + first[0], origin[1] + first[1]) if first else None
    end = (origin[0] + last[0], origin[1] + last[1]) if last else None
    if shape_boxes[0] is not None:
        toward = _aim(waypoints[:1], end, shape_boxes[1], shape_boxes[0])
        start = _fixed(style, "exit", shape_boxes[0]) or _border(shape_boxes[0], toward)
    if shape_boxes[1] is not None:
        toward = _aim(waypoints[-1:], start, shape_boxes[0], shape_boxes[1])
        end = _fixed(style, "entry", shape_boxes[1]) or _border(shape_boxes[1], toward)
    route = [point for point in (start, *waypoints, end) if point is not None]
    if len(route) < 2:
        return None, route
    if orthogonal:
        route = _elbows(route)
    path = Path(**attributes).move_to(*route[0])
    for point in route[1:]:
        path.line_to(*point)
    return path, route


def _center(box: Box) -> Point:
    return box[0] + box[2] / 2, box[1] + box[3] / 2


def _aim(nearest: list[Point], other_end: Point | None, other_box: Box | None, own: Box) -> Point:
    """Where an end on a shape heads: its nearest waypoint, else the other end, else the other shape's center."""
    if nearest:
        return nearest[0]
    if other_end is not None:
        return other_end
    return _center(other_box if other_box is not None else own)


def _route_of(wire: Element) -> list[Point]:
    from ...._internal._flat._flatten import to_cubic

    return [(values[-2], values[-1]) for letter, values in to_cubic(wire.d) if letter != "Z"]  # type: ignore[attr-defined]


def _along(route: list[Point], share: float) -> Point:
    """The point *share* of the way along *route* (0 is its start, 1 its end)."""
    if not route:
        return 0.0, 0.0
    lengths = [math.dist(a, b) for a, b in zip(route, route[1:], strict=False)]
    goal = sum(lengths) * min(max(share, 0.0), 1.0)
    for (a, b), length in zip(zip(route, route[1:], strict=False), lengths, strict=True):
        if goal <= length and length > 0:
            t = goal / length
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        goal -= length
    return route[-1]


def _label_group(value: str, style: dict[str, str], center: Point, size: tuple[float, float]) -> Element | None:
    from ....model.elements.structure import Group

    box = (center[0] - size[0] / 2, center[1] - size[1] / 2, size[0], size[1])
    texts = label_texts(value, {"spacing": "0", **style}, box, edge=True)
    if not texts:
        return None
    return texts[0] if len(texts) == 1 else Group(*texts)


def edge_label(cell: Cell, route: list[Point]) -> Element | None:
    """The text of a label cell sitting on an edge (``edgeLabel`` style), placed along the edge's route."""
    geometry = cell.geometry
    share = (float(geometry.get("x", 0)) + 1) / 2 if geometry.get("relative") else 0.5
    x, y = _along(route, share)
    offset = cell.ends.get("offset", (0.0, 0.0))
    return _label_group(cell.value, cell.style, (x + offset[0], y + offset[1]),
                        (float(geometry.get("width", 0)), float(geometry.get("height", 0))))


def edge_text(cell: Cell, route: list[Point]) -> Element | None:
    """The edge's own label (its ``value``), at the middle of its route moved by the geometry's offset."""
    if not cell.value:
        return None
    share = (float(cell.geometry.get("x", 0)) + 1) / 2 if cell.geometry.get("relative") else 0.5
    x, y = _along(route, share)
    offset = cell.ends.get("offset", (0.0, 0.0))
    return _label_group(cell.value, cell.style, (x + offset[0], y + offset[1]), (0.0, 0.0))

