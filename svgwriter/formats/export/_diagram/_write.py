"""
Diagram languages out: the graph a drawing holds as Graphviz DOT, Mermaid flowchart and D2 source.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ._constants import D2_SHAPES, DOT_SHAPES, MERMAID_SHAPES, POINTS_PER_UNIT
from ._graph import GraphEdge, graph_of, quoted

if TYPE_CHECKING:
    from ....document import Document

__all__ = ["to_d2", "to_dot", "to_mermaid"]


def to_dot(document: Document) -> str:
    """The shapes joined by connectors as a Graphviz digraph, each node at its place.

    Nodes take the shapes' labels, outlines, colors and positions (``pos``, in points, so ``neato -n``
    keeps the drawing's layout while ``dot`` lays it out anew); edges take the connectors' labels,
    arrowheads, dashes and colors; groups of nodes become clusters.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(200, 60)
    >>> ask = doc.rect(0, 10, 60, 40, id="ask", fill="#a5d8ff")
    >>> _ = doc.line(ask, doc.circle(170, 30, 20, id="done"), marker_end="arrow", label="yes")
    >>> print(to_dot(doc), end="")
    digraph {
      rankdir=LR;
      ask [label="ask", shape=box, style=filled, fillcolor="#a5d8ff", pos="22.5,15!"];
      done [label="done", shape=circle, pos="127.5,15!"];
      ask -> done [label="yes"];
    }
    """
    graph = graph_of(document, "dot")
    height = max((node.box.bottom for node in graph.nodes.values()), default=0.0)
    lines = ["digraph {", f"  rankdir={graph.direction};"]

    def node_line(name: str, indent: str) -> str:
        node = graph.nodes[name]
        attributes = [f"label={quoted(node.label)}", f"shape={DOT_SHAPES[node.shape]}"]
        styles = ["rounded"] if node.shape == "rounded" else []
        if node.fill:
            styles.append("filled")
        if styles:
            attributes.append(f"style={quoted(','.join(styles)) if len(styles) > 1 else styles[0]}")
        if node.fill:
            attributes.append(f"fillcolor={quoted(node.fill)}")
        if node.stroke:
            attributes.append(f"color={quoted(node.stroke)}")
        x, y = node.box.center.x * POINTS_PER_UNIT, (height - node.box.center.y) * POINTS_PER_UNIT
        attributes.append(f'pos="{x:g},{y:g}!"')
        return f"{indent}{name} [{', '.join(attributes)}];"

    def cluster(name: str | None, indent: str) -> None:
        for child, (label, parent) in graph.clusters.items():
            if parent == name:
                lines.append(f"{indent}subgraph {child} {{")
                if label:
                    lines.append(f"{indent}  label={quoted(label)};")
                cluster(child, indent + "  ")
                lines.append(f"{indent}}}")
        lines.extend(node_line(n, indent) for n, node in graph.nodes.items() if node.group == name)

    cluster(None, "  ")
    for edge in graph.edges:
        attributes = []
        if edge.label:
            attributes.append(f"label={quoted(edge.label)}")
        if not edge.head or edge.tail:
            attributes.append(f"dir={'both' if edge.head and edge.tail else 'back' if edge.tail else 'none'}")
        if edge.dashed:
            attributes.append("style=dashed")
        if edge.stroke:
            attributes.append(f"color={quoted(edge.stroke)}")
        lines.append(f"  {edge.source} -> {edge.target}" + (f" [{', '.join(attributes)}];" if attributes else ";"))
    return "\n".join([*lines, "}"]) + "\n"


def to_mermaid(document: Document) -> str:
    """The shapes joined by connectors as a Mermaid flowchart: labelled nodes in their shapes and colors,
    edges with their labels, arrowheads and dashes, groups as subgraphs.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(200, 60)
    >>> ask = doc.rect(0, 10, 60, 40, id="ask", fill="#a5d8ff")
    >>> _ = doc.line(ask, doc.circle(170, 30, 20, id="done"), marker_end="arrow", label="yes")
    >>> print(to_mermaid(doc), end="")
    flowchart LR
      ask["ask"]
      done(("done"))
      ask -->|"yes"| done
      style ask fill:#a5d8ff
    """
    graph = graph_of(document, "mermaid")
    lines = [f"flowchart {graph.direction}"]

    def cluster(name: str | None, indent: str) -> None:
        for child, (label, parent) in graph.clusters.items():
            if parent == name:
                lines.append(f"{indent}subgraph {child} [{_mermaid_text(label or child)}]")
                cluster(child, indent + "  ")
                lines.append(f"{indent}end")
        for node_name, node in graph.nodes.items():
            if node.group == name:
                opening, closing = MERMAID_SHAPES[node.shape]
                lines.append(f"{indent}{node_name}{opening}{_mermaid_text(node.label)}{closing}")

    cluster(None, "  ")
    for edge in graph.edges:
        source, arrow, target = _mermaid_edge(edge)
        label = f"|{_mermaid_text(edge.label)}|" if edge.label else ""
        lines.append(f"  {source} {arrow}{label} {target}")
    for node_name, node in graph.nodes.items():
        styles = [f"fill:{node.fill}"] * bool(node.fill) + [f"stroke:{node.stroke}"] * bool(node.stroke)
        if styles:
            lines.append(f"  style {node_name} {','.join(styles)}")
    return "\n".join(lines) + "\n"


def to_d2(document: Document) -> str:
    """The shapes joined by connectors as a D2 diagram: labelled nodes in their shapes and colors, edges with
    their labels, arrowheads, dashes and colors, groups as containers.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(200, 60)
    >>> ask = doc.rect(0, 10, 60, 40, id="ask", fill="#a5d8ff")
    >>> _ = doc.line(ask, doc.circle(170, 30, 20, id="done"), marker_end="arrow", label="yes")
    >>> print(to_d2(doc), end="")
    direction: right
    ask: "ask" {
      shape: rectangle
      style.fill: "#a5d8ff"
    }
    done: "done" {
      shape: circle
    }
    ask -> done: "yes"
    """
    graph = graph_of(document, "d2")
    lines = [f"direction: {'right' if graph.direction == 'LR' else 'down'}"]
    paths: dict[str, str] = {}

    def cluster(name: str | None, indent: str, prefix: str) -> None:
        for child, (label, parent) in graph.clusters.items():
            if parent == name:
                lines.append(f"{indent}{child}: {quoted(label or child)} {{")
                cluster(child, indent + "  ", f"{prefix}{child}.")
                lines.append(f"{indent}}}")
        for node_name, node in graph.nodes.items():
            if node.group != name:
                continue
            paths[node_name] = prefix + node_name
            lines.append(f"{indent}{node_name}: {quoted(node.label)} {{")
            lines.append(f"{indent}  shape: {D2_SHAPES[node.shape]}")
            if node.shape == "rounded":
                lines.append(f"{indent}  style.border-radius: 8")
            if node.fill:
                lines.append(f"{indent}  style.fill: {quoted(node.fill)}")
            if node.stroke:
                lines.append(f"{indent}  style.stroke: {quoted(node.stroke)}")
            lines.append(f"{indent}}}")

    cluster(None, "", "")
    for edge in graph.edges:
        arrow = {(True, True): "<->", (True, False): "->", (False, True): "<-"}.get((edge.head, edge.tail), "--")
        line = f"{paths[edge.source]} {arrow} {paths[edge.target]}"
        if edge.label:
            line += f": {quoted(edge.label)}"
        styles = ["style.stroke-dash: 4"] * edge.dashed
        if edge.stroke:
            styles.append(f"style.stroke: {quoted(edge.stroke)}")
        if styles:
            line += (" " if edge.label else ": ") + "{ " + "; ".join(styles) + " }"
        lines.append(line)
    return "\n".join(lines) + "\n"


def _mermaid_edge(edge: GraphEdge) -> tuple[str, str, str]:
    """An edge's ends and Mermaid arrow; an arrowhead only at the start turns the edge around."""
    source, target, head, tail = edge.source, edge.target, edge.head, edge.tail
    if tail and not head:
        source, target, head, tail = target, source, True, False
    body = "-.-" if edge.dashed else "--"
    if head:
        return source, ("<" if tail else "") + body + ">", target
    return source, body + ("" if edge.dashed else "-"), target


def _mermaid_text(text: str) -> str:
    """*text* as a quoted Mermaid label: quotes as ``#quot;``, line breaks as ``<br>``."""
    return '"' + text.replace('"', "#quot;").replace("\n", "<br>") + '"'
