"""
Constants for ``svgwriter.library.graphs``: drawing defaults and per-library layout tables.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ARROW_LENGTH",
    "ARROW_ROLE",
    "ARROW_SPREAD",
    "EDGE_LABEL_ROLE",
    "EDGE_ROLE",
    "GRAPH_LAYOUTS",
    "GRAPH_SIZE",
    "GRAPH_TYPES",
    "IGRAPH_LAYOUT_NAMES",
    "LABEL_BASELINE",
    "LABEL_ROLE",
    "MARGIN",
    "MUTUAL_BEND",
    "NODE_RADIUS",
    "NODE_ROLE",
    "SEEDED_LAYOUTS",
]

GRAPH_SIZE: Final = 400.0
MARGIN: Final = 30.0
NODE_RADIUS: Final = 12.0
NODE_ROLE: Final = "graph.node"
"""The theme role of the nodes (their fill and outline); the roles are declared in ``theme.toml`` here."""
EDGE_ROLE: Final = "graph.edge"
"""The theme role of the edges (their stroke and width)."""
ARROW_ROLE: Final = "graph.arrow"
"""The theme role of a directed edge's arrowhead."""
LABEL_ROLE: Final = "graph.label"
"""The theme role of the node labels, set on the nodes."""
EDGE_LABEL_ROLE: Final = "graph.edge.label"
"""The theme role of the edge labels."""
ARROW_LENGTH: Final = 9.0
ARROW_SPREAD: Final = 25.0
GRAPH_LAYOUTS: Final = {
    "networkx": ("spring", "kamada_kawai", "circular", "shell", "spectral", "planar", "random", "spiral"),
    "igraph": ("spring", "circular", "kamada_kawai", "fruchterman_reingold", "drl", "graphopt", "grid", "random",
               "reingold_tilford", "reingold_tilford_circular", "star", "sugiyama", "mds", "lgl", "davidson_harel"),
    "rustworkx": ("spring", "kamada_kawai", "circular", "shell", "spiral", "random"),
}
GRAPH_TYPES: Final = {"networkx": ("adj", "nodes"), "igraph": ("vs", "es"), "rustworkx": ("node_indices", "weighted_edge_list")}
IGRAPH_LAYOUT_NAMES: Final = {"spring": "fruchterman_reingold", "circular": "circle"}
SEEDED_LAYOUTS: Final = ("spring", "random")
LABEL_BASELINE: Final = 0.35
MUTUAL_BEND: Final = 0.15
