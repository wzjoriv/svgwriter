"""
The cells of a draw.io page as plain records: style, label, link, parent, ends and geometry on the page.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ._codec import parse_style

if TYPE_CHECKING:
    from xml.etree import ElementTree

__all__ = ["Cell", "absolute_box", "page_cells"]

Point = tuple[float, float]
Box = tuple[float, float, float, float]


@dataclass
class Cell:
    """One ``<mxCell>`` (perhaps inside a ``<UserObject>`` that holds its label and link).

    Attributes
    ----------
    id, parent : str
        The cell's id and its parent's.
    style : dict of str to str
        The parsed style.
    value : str
        The label.
    link : str or None
        Its hyperlink.
    vertex, edge : bool
        What kind of cell it is; layers and the root are neither.
    source, target : str or None
        The cells an edge joins.
    geometry : dict of str to float
        ``x``, ``y``, ``width``, ``height`` and ``relative`` (1 when the geometry is relative to the parent).
    points : list of Point
        An edge's waypoints, in its parent's coordinates.
    ends : dict of str to Point
        ``sourcePoint``, ``targetPoint`` and ``offset`` points of the geometry.
    visible : bool
        Whether the cell (a layer, mostly) is shown.
    """

    id: str
    parent: str | None
    style: dict[str, str]
    value: str = ""
    link: str | None = None
    vertex: bool = False
    edge: bool = False
    source: str | None = None
    target: str | None = None
    geometry: dict[str, float] = field(default_factory=dict)
    points: list[Point] = field(default_factory=list)
    ends: dict[str, Point] = field(default_factory=dict)
    visible: bool = True


def _point(node: ElementTree.Element) -> Point:
    return float(node.get("x") or 0), float(node.get("y") or 0)


def _cell(node: ElementTree.Element, holder: ElementTree.Element | None) -> Cell:
    label = holder.get("label") if holder is not None else node.get("value")
    found = Cell(id=(holder if holder is not None else node).get("id") or "", parent=node.get("parent"),
                 style=parse_style(node.get("style")), value=label or "",
                 link=holder.get("link") if holder is not None else None, vertex=node.get("vertex") == "1",
                 edge=node.get("edge") == "1", source=node.get("source"), target=node.get("target"),
                 visible=node.get("visible") != "0")
    geometry = node.find("mxGeometry")
    if geometry is not None:
        found.geometry = {key: float(geometry.get(key) or 0) for key in ("x", "y", "width", "height", "relative")}
        for point in geometry.findall("mxPoint"):
            found.ends[point.get("as") or ""] = _point(point)
        array = geometry.find("Array")
        if array is not None:
            found.points = [_point(point) for point in array.findall("mxPoint")]
    return found


def page_cells(model: ElementTree.Element) -> list[Cell]:
    """Every cell of an ``<mxGraphModel>`` in paint order.

    Examples
    --------
    >>> from xml.etree import ElementTree
    >>> model = ElementTree.fromstring('<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
    ...     '<UserObject id="2" label="Go" link="https://example.com"><mxCell vertex="1" parent="1">'
    ...     '<mxGeometry x="5" y="5" width="10" height="10" as="geometry"/></mxCell></UserObject></root></mxGraphModel>')
    >>> [(c.id, c.value, c.link, c.vertex) for c in page_cells(model)][-1]
    ('2', 'Go', 'https://example.com', True)
    """
    root = model.find("root")
    cells: list[Cell] = []
    for node in root if root is not None else ():
        if node.tag == "mxCell":
            cells.append(_cell(node, None))
        else:
            inner = node.find("mxCell")
            if inner is not None:
                cells.append(_cell(inner, node))
    return cells


def absolute_box(cell: Cell, cells: dict[str, Cell], memo: dict[str, Box] | None = None) -> Box:
    """A vertex's box on the page: its geometry moved by every vertex it sits in (groups, containers).

    Examples
    --------
    >>> group = Cell("g", "1", {}, vertex=True, geometry={"x": 10, "y": 20, "width": 50, "height": 50})
    >>> child = Cell("c", "g", {}, vertex=True, geometry={"x": 5, "y": 5, "width": 10, "height": 10})
    >>> absolute_box(child, {"g": group, "c": child})
    (15.0, 25.0, 10.0, 10.0)
    """
    memo = {} if memo is None else memo
    if cell.id in memo:
        return memo[cell.id]
    g = cell.geometry
    x, y, w, h = float(g.get("x", 0)), float(g.get("y", 0)), float(g.get("width", 0)), float(g.get("height", 0))
    parent = cells.get(cell.parent or "")
    if parent is not None and parent.vertex and parent.id != cell.id:
        px, py, pw, ph = absolute_box(parent, cells, memo)
        if g.get("relative"):
            x, y = x * pw, y * ph
        offset = cell.ends.get("offset", (0.0, 0.0))
        x, y = px + x + offset[0], py + y + offset[1]
    memo[cell.id] = (x, y, w, h)
    return memo[cell.id]
