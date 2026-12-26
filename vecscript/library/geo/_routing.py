"""
Routes along streets: waypoints snapped to a street graph's nodes, joined by the shortest paths between them.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Sequence
from typing import Any, NamedTuple

import numpy as np

from ._constants import LENGTH_KEY

__all__ = ["StreetPath", "street_path"]

PageOf = Callable[[np.ndarray], np.ndarray]
"""Turns ``(N, 2)`` coordinates in the graph's CRS into ``(N, 2)`` page points."""


class StreetPath(NamedTuple):
    """A walk through a street graph: the nodes it visits and its points on the page, joints once."""

    nodes: list[Hashable]
    points: np.ndarray


def street_path(graph: Any, waypoints: np.ndarray, page_of: PageOf, meters_per_unit: float,
                names: Sequence[str]) -> StreetPath:
    """The shortest walk through *graph* by its waypoints, on the page.

    Each waypoint snaps to the graph node nearest to it on the page; consecutive nodes join by the path of least
    total edge ``length`` (meters, as osmnx sets it; the drawn length for edges without one), following the
    graph's directions. An edge's ``geometry`` is drawn when present, so curved streets stay curved.

    Parameters
    ----------
    graph : networkx graph
        A street graph: nodes with ``x`` and ``y``, in the CRS *page_of* reads.
    waypoints : ndarray of shape (N, 2)
        The waypoints on the page.
    page_of : callable
        Graph coordinates to page points.
    meters_per_unit : float
        Meters per page unit, for edges without a ``length``.
    names : sequence of str
        How each waypoint is named in errors.

    Returns
    -------
    StreetPath
        The nodes visited and the page points, ``(M, 2)``.

    Raises
    ------
    ValueError
        If the graph has no nodes, or no path joins two consecutive waypoints.
    """
    import networkx as nx

    nodes = list(graph.nodes)
    if not nodes:
        raise ValueError("the street graph has no nodes to route along")
    positions = page_of(np.array([(float(graph.nodes[n]["x"]), float(graph.nodes[n]["y"])) for n in nodes]))
    where = {node: positions[index] for index, node in enumerate(nodes)}
    nearest = np.argmin(((waypoints[:, None, :] - positions[None, :, :]) ** 2).sum(axis=2), axis=1)
    stops = [nodes[int(index)] for index in nearest]
    multi = graph.is_multigraph()

    def length(data: dict[str, Any], u: Hashable, v: Hashable) -> float:
        value = data.get(LENGTH_KEY)
        if isinstance(value, (int, float)) and value >= 0:
            return float(value)
        return float(np.hypot(*(where[v] - where[u]))) * meters_per_unit

    def weight(u: Hashable, v: Hashable, data: dict[Any, Any]) -> float:
        return min(length(edge, u, v) for edge in data.values()) if multi else length(data, u, v)

    visited: list[Hashable] = [stops[0]]
    points: list[np.ndarray] = [where[stops[0]][None, :]]
    for index, (start, end) in enumerate(zip(stops, stops[1:], strict=False)):
        if start == end:
            continue
        try:
            path = nx.shortest_path(graph, start, end, weight=weight)
        except nx.NetworkXNoPath:
            raise ValueError(f"no street path joins {names[index]} to {names[index + 1]}: they snap to nodes "
                             f"{start!r} and {end!r}, which the graph does not connect") from None
        for u, v in zip(path, path[1:], strict=False):
            edges = graph.get_edge_data(u, v)
            data = min(edges.values(), key=lambda edge: length(edge, u, v)) if multi else edges
            points.append(_edge_points(data, where[u], where[v], page_of)[1:])
            visited.append(v)
    return StreetPath(visited, np.concatenate(points))


def _edge_points(data: dict[str, Any], start: np.ndarray, end: np.ndarray, page_of: PageOf) -> np.ndarray:
    """An edge's page points from *start* to *end*: its geometry, turned to run that way, else the straight line."""
    geometry = data.get("geometry")
    if geometry is None:
        return np.array([start, end])
    line = page_of(np.asarray(getattr(geometry, "coords", geometry), dtype=float)[:, :2])
    if np.hypot(*(line[0] - start)) > np.hypot(*(line[-1] - start)):
        line = line[::-1]
    line[0], line[-1] = start, end
    return line
