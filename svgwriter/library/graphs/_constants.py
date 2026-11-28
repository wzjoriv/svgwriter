"""
Constants for ``svgwriter.library.graphs``: drawing defaults and per-library layout tables.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ARROW_LENGTH",
    "ARROW_SPREAD",
    "EDGE_STROKE",
    "EDGE_WIDTH",
    "GRAPH_LAYOUTS",
    "GRAPH_SIZE",
    "GRAPH_TYPES",
    "IGRAPH_LAYOUT_NAMES",
    "LABEL_BASELINE",
    "LABEL_SIZE",
    "MARGIN",
    "MUTUAL_BEND",
    "NODE_FILL",
    "NODE_RADIUS",
    "NODE_STROKE",
    "SEEDED_LAYOUTS",
]

GRAPH_SIZE: Final = 400.0
MARGIN: Final = 30.0
NODE_RADIUS: Final = 12.0
NODE_FILL: Final = "#4c9be8"
NODE_STROKE: Final = "#1e1e1e"
EDGE_STROKE: Final = "#555555"
EDGE_WIDTH: Final = 1.5
LABEL_SIZE: Final = 11.0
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
