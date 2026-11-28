"""
Node-link diagrams from networkx, igraph and rustworkx graphs, drawn as editable SVG.

Nodes are circles, edges are lines (arcs when a directed edge runs both ways) with arrowheads for
directed graphs, and labels are ``<text>``. ``doc.add(G)`` draws a graph with the defaults;
``draw_graph`` takes the options.

Examples
--------
>>> import svgwriter as svg
>>> svg.graphs.is_graph({"a": ["b"]})
False
"""

from __future__ import annotations

from ._draw import draw_graph, is_graph

__all__ = ["draw_graph", "is_graph"]
