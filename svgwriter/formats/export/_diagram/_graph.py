"""
The graph a drawing holds: shapes joined by connectors as nodes with their labels, connectors as edges,
groups as clusters; what the diagram languages write.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ...._internal._constants import NOT_RENDERED
from ...._internal._losses import lost
from ._constants import DRAWN_TAGS, IDENTIFIER_RE

if TYPE_CHECKING:
    from collections.abc import Container, Iterator, Sequence

    from ....document import Document
    from ....model.elements.core import Element
    from ....model.pathdata.data import BBox

__all__ = ["Graph", "GraphEdge", "GraphNode", "graph_of", "quoted"]


@dataclass
class GraphNode:
    """A shape a connector joins (or a shape with a label of its own) and how it looks.

    Attributes
    ----------
    id : str
        A name the diagram languages take: the element's id made safe, else ``n1``, ``n2``, ...
    label : str
        The text centered on the shape; its id when it has none.
    shape : {"rect", "rounded", "ellipse", "circle", "diamond"}
        The outline it is closest to.
    box : BBox
        Where it is on the page.
    fill, stroke : str or None
        Its colors as written, None when unset or not a plain color.
    group : str or None
        The cluster it is in.
    """

    id: str
    label: str
    shape: str
    box: BBox
    fill: str | None = None
    stroke: str | None = None
    group: str | None = None


@dataclass
class GraphEdge:
    """A connector between two nodes: its label, arrowheads, dashes and color."""

    source: str
    target: str
    label: str = ""
    head: bool = False
    tail: bool = False
    dashed: bool = False
    stroke: str | None = None


@dataclass
class Graph:
    """Nodes in drawing order, edges, and clusters (each with its label, members and enclosing cluster).

    Attributes
    ----------
    nodes : dict of str to GraphNode
    edges : list of GraphEdge
    clusters : dict of str to tuple
        ``(label, parent cluster or None)`` of each cluster, outermost first.
    direction : {"LR", "TB"}
        Which way the edges mostly run.
    """

    nodes: dict[str, GraphNode] = field(default_factory=dict)
    edges: list[GraphEdge] = field(default_factory=list)
    clusters: dict[str, tuple[str, str | None]] = field(default_factory=dict)
    direction: str = "TB"


def graph_of(document: Document, language: str) -> Graph:
    """The graph *document* draws, reporting (as *language*) the drawing that is not part of it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(200, 60)
    >>> ask = doc.rect(0, 10, 60, 40, id="ask")
    >>> _ = doc.text("Ask", x=30, y=35, text_anchor="middle")
    >>> _ = doc.line(ask, doc.circle(170, 30, 20, id="done"), marker_end="arrow", label="yes")
    >>> graph = graph_of(doc, "dot")
    >>> [(n.id, n.label, n.shape) for n in graph.nodes.values()], graph.edges[0].label, graph.direction
    ([('ask', 'Ask', 'rect'), ('done', 'done', 'circle')], 'yes', 'LR')
    """
    from ....model.elements.shapes import Connector
    from ....model.elements.text import Text

    elements = list(_drawn(document.root))
    wires = [e for e in elements if isinstance(e, Connector) and e.source is not None and e.target is not None]
    labels = {id(wire.label) for wire in wires if wire.label is not None}
    texts = [e for e in elements if isinstance(e, Text) and id(e) not in labels and e.text_content.strip()]
    ends = {id(end): end for wire in wires for end in (wire.source, wire.target) if end is not None}
    graph = Graph()
    used: set[int] = set(labels) | {id(wire) for wire in wires}
    names: dict[int, str] = {}
    for element in elements:
        if element.tag not in DRAWN_TAGS or isinstance(element, Connector):
            continue
        label = _centered(element, texts)
        if id(element) not in ends and label is None:
            continue
        name = _name(element, len(graph.nodes) + 1, graph.nodes)
        names[id(element)] = name
        used.add(id(element))
        if label is not None:
            used.add(id(label))
        graph.nodes[name] = GraphNode(name, label.text_content.strip() if label is not None else name,
                                      _shape(element), element.bbox, _color(element, "fill"),
                                      _color(element, "stroke"))
    for wire in wires:
        start, end = names.get(id(wire.source)), names.get(id(wire.target))
        if start is None or end is None:
            continue
        graph.edges.append(GraphEdge(start, end, wire.label.text_content.strip() if wire.label is not None else "",
                                     wire.get("marker-end") is not None, wire.get("marker-start") is not None,
                                     wire.get("stroke-dasharray") not in (None, "none"), _color(wire, "stroke")))
    _clusters(graph, elements, names)
    across = sum(abs(graph.nodes[e.target].box.center.x - graph.nodes[e.source].box.center.x) for e in graph.edges)
    down = sum(abs(graph.nodes[e.target].box.center.y - graph.nodes[e.source].box.center.y) for e in graph.edges)
    graph.direction = "LR" if across > down else "TB"
    left = sum(e.tag in DRAWN_TAGS or e.tag in ("text", "image") for e in elements if id(e) not in used)
    lost(f"shape that is not part of the graph dropped ({language} keeps nodes and edges)",
         f"shapes that are not part of the graph dropped ({language} keeps nodes and edges)", left)
    return graph


def quoted(text: str) -> str:
    """*text* in double quotes, its quotes and backslashes escaped and its line breaks as ``\\n``."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def _drawn(parent: Element) -> Iterator[Element]:
    """Every element under *parent* that is drawn where it stands: not definitions, markers or clip paths."""
    for child in parent.children:
        if not isinstance(child, str) and child.tag not in NOT_RENDERED:
            yield child
            yield from _drawn(child)


def _clusters(graph: Graph, elements: list[Element], names: dict[int, str]) -> None:
    """Each group holding two or more nodes, outermost first, as a cluster of its nodes."""
    from ....model.elements.structure import Group, Layer

    def chain(element: Element) -> list[Element]:
        found, node = [], element.parent
        while node is not None and node.parent is not None:
            if isinstance(node, Group) and not isinstance(node, Layer):
                found.append(node)
            node = node.parent
        return found[::-1]

    nodes = [e for e in elements if id(e) in names]
    counts: dict[int, int] = {}
    for element in nodes:
        for group in chain(element):
            counts[id(group)] = counts.get(id(group), 0) + 1
    named: dict[int, str] = {}
    for element in nodes:
        parent = None
        for group in chain(element):
            if counts[id(group)] < 2:
                continue
            if id(group) not in named:
                name = _name(group, len(graph.clusters) + 1, graph.clusters, prefix="cluster_")
                named[id(group)] = name
                graph.clusters[name] = (group.label or str(group.get("id") or ""), parent)
            parent = named[id(group)]
        graph.nodes[names[id(element)]].group = parent


def _name(element: Element, number: int, taken: Container[str], prefix: str = "n") -> str:
    own = re.sub(r"\W", "_", str(element.get("id") or ""))
    name = own if own and IDENTIFIER_RE.fullmatch(own) and own not in taken else f"{prefix}{number}"
    while name in taken:
        name += "_"
    return name


def _centered(element: Element, texts: Sequence[Element]) -> Element | None:
    """The text whose box center lies in the middle of *element*'s box, if any."""
    box = element.bbox
    if box is None or box.width <= 0 or box.height <= 0:
        return None
    for text in texts:
        own = text.bbox
        if own is None:
            continue
        x, y = own.center
        if abs(x - box.center.x) <= box.width / 4 and abs(y - box.center.y) <= box.height / 4:
            return text
    return None


def _shape(element: Element) -> str:
    if element.tag == "circle":
        return "circle"
    if element.tag == "ellipse":
        return "ellipse"
    if element.tag == "rect":
        return "rounded" if float(element.get("rx") or element.get("ry") or 0) else "rect"
    if element.tag == "polygon" and len(element.points.tolist()) == 4:  # type: ignore[attr-defined]
        return "diamond"
    return "rect"


def _color(element: Element, name: str) -> str | None:
    value = element.get(name)
    if value is None or str(value) in ("none", "currentColor") or str(value).startswith("url("):
        return None
    from ....model.color.color import Color

    try:
        return Color(str(value)).hex
    except ValueError:
        return None
