"""
Routes along streets: waypoints snapped to the nearest point of the nearest street, joined by the shortest paths
between them.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Sequence
from typing import Any, NamedTuple

import numpy as np

from ._constants import LENGTH_KEY, ROUTE_SNAP_TOLERANCE

__all__ = ["StreetPath", "street_path"]

PageOf = Callable[[np.ndarray], np.ndarray]
"""Turns ``(N, 2)`` coordinates in the graph's CRS into ``(N, 2)`` page points."""


class StreetPath(NamedTuple):
    """A walk through a street graph: the graph nodes it passes and its points on the page, joints once."""

    nodes: list[Hashable]
    points: np.ndarray


def street_path(graph: Any, waypoints: np.ndarray, page_of: PageOf, meters_per_unit: float,
                names: Sequence[str]) -> StreetPath:
    """The shortest walk through *graph* by its waypoints, on the page, reaching each waypoint.

    Each waypoint snaps to the nearest point on the page of the nearest street (every edge that close, so both
    directions of a two-way street), which splits that street there; consecutive snapped points join by the
    path of least total edge ``length`` (meters, as osmnx sets it, shared out along a split street; the drawn
    length for edges without one), following the graph's directions. An edge's ``geometry`` is drawn when
    present, so curved streets stay curved. A waypoint off the street joins its snapped point by a straight
    piece, out and back for the waypoints between the ends.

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
        The graph nodes passed and the page points, ``(M, 2)``.

    Raises
    ------
    ValueError
        If the graph has no edges, or no path joins two consecutive waypoints.
    """
    import networkx as nx

    multi = graph.is_multigraph()
    edges = list(graph.edges(keys=True, data=True)) if multi else [(u, v, 0, d) for u, v, d in graph.edges(data=True)]
    edges = [edge for edge in edges if edge[0] != edge[1]]
    if not edges:
        raise ValueError("the street graph has no streets to route along")
    nodes = list(graph.nodes)
    positions = page_of(np.array([(float(graph.nodes[n]["x"]), float(graph.nodes[n]["y"])) for n in nodes]))
    where = {node: positions[index] for index, node in enumerate(nodes)}
    lines = [_edge_points(data, where[u], where[v], page_of) for u, v, _, data in edges]
    work = nx.MultiDiGraph() if graph.is_directed() else nx.MultiGraph()
    work.add_nodes_from((node, {"at": at}) for node, at in where.items())
    for (u, v, _, data), line in zip(edges, lines, strict=True):
        work.add_edge(u, v, line=line, length=_length(data, line, meters_per_unit))
    stops = _snap(work, edges, lines, waypoints, meters_per_unit)
    points: list[np.ndarray] = [waypoints[:1]]
    visited: list[Hashable] = []
    for index, (start, end) in enumerate(zip(stops, stops[1:], strict=False)):
        try:
            path = nx.shortest_path(work, start, end, weight=_weight)
        except nx.NetworkXNoPath:
            raise ValueError(f"no street path joins {names[index]} to {names[index + 1]}: the graph does not "
                             f"connect the streets nearest them") from None
        points.append(_at(work, start)[None, :])
        for u, v in zip(path, path[1:], strict=False):
            line = min(work.get_edge_data(u, v).values(), key=lambda edge: edge["length"])["line"]
            points.append(line[1:] if np.allclose(line[0], _at(work, u)) else line[::-1][1:])
            if not isinstance(v, _Snap):
                visited.append(v)
        points.append(waypoints[index + 1][None, :])
    return StreetPath(visited, _joined(np.concatenate(points)))


def _snap(work: Any, edges: list[tuple[Any, Any, Any, dict[str, Any]]], lines: list[np.ndarray],
          waypoints: np.ndarray, meters_per_unit: float) -> list[_Snap]:
    """Split *work*'s streets at the points nearest the waypoints; the new nodes, one per waypoint."""
    starts = np.concatenate([line[:-1] for line in lines])
    ends = np.concatenate([line[1:] for line in lines])
    owner = np.repeat(np.arange(len(lines)), [len(line) - 1 for line in lines])
    first = np.concatenate([[0], np.cumsum([len(line) - 1 for line in lines])[:-1]])
    step = ends - starts
    span = np.maximum((step ** 2).sum(axis=1), 1e-18)
    splits: dict[int, list[tuple[int, float, _Snap]]] = {}
    stops = []
    for index, point in enumerate(waypoints):
        share = np.clip(((point - starts) * step).sum(axis=1) / span, 0.0, 1.0)
        foot = starts + share[:, None] * step
        distance = np.hypot(*(foot - point).T)
        best = float(distance.min())
        stop = _Snap(index)
        work.add_node(stop, at=foot[int(np.argmin(distance))])
        stops.append(stop)
        for edge in sorted(set(owner[distance <= best + ROUTE_SNAP_TOLERANCE].tolist())):
            segment = int(np.argmin(np.where(owner == edge, distance, np.inf)))
            splits.setdefault(edge, []).append((segment - int(first[edge]), float(share[segment]), stop))
    for edge, cuts in splits.items():
        u, v, _, data = edges[edge]
        line = lines[edge]
        drawn = float(np.hypot(*np.diff(line, axis=0).T).sum())
        scale = _length(data, line, meters_per_unit) / drawn if drawn > 0 else 0.0
        _remove(work, u, v, line)
        previous, start, cursor = u, line[0], 1
        for segment, share, stop in sorted(cuts, key=lambda cut: (cut[0], cut[1])):
            foot = line[segment] + share * (line[segment + 1] - line[segment])
            _add_piece(work, previous, stop, np.vstack([start, line[cursor:segment + 1], foot]), scale)
            previous, start, cursor = stop, foot, segment + 1
        _add_piece(work, previous, v, np.vstack([start, line[cursor:]]), scale)
    return stops


def _weight(u: Hashable, v: Hashable, data: dict[Any, Any]) -> float:
    return min(edge["length"] for edge in data.values())


def _at(work: Any, node: Hashable) -> np.ndarray:
    return work.nodes[node]["at"]


def _length(data: dict[str, Any], line: np.ndarray, meters_per_unit: float) -> float:
    """An edge's length in meters: its ``length``, else its drawn length."""
    value = data.get(LENGTH_KEY)
    if isinstance(value, (int, float)) and value >= 0:
        return float(value)
    return float(np.hypot(*np.diff(line, axis=0).T).sum()) * meters_per_unit


def _remove(work: Any, u: Hashable, v: Hashable, line: np.ndarray) -> None:
    """Take the edge from *u* to *v* drawn as *line* out of *work*."""
    for key, data in list(work.get_edge_data(u, v, default={}).items()):
        if data["line"] is line:
            work.remove_edge(u, v, key)
            return


def _add_piece(work: Any, u: Hashable, v: Hashable, line: np.ndarray, scale: float) -> None:
    """Add the piece *line* of a split street from *u* to *v*, its length its share of the street's."""
    drawn = float(np.hypot(*np.diff(line, axis=0).T).sum())
    work.add_edge(u, v, line=line, length=drawn * scale)


def _joined(points: np.ndarray) -> np.ndarray:
    """*points* without the ones on top of the point before them."""
    keep = np.ones(len(points), dtype=bool)
    keep[1:] = np.hypot(*np.diff(points, axis=0).T) > ROUTE_SNAP_TOLERANCE
    return points[keep]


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


class _Snap(NamedTuple):
    """The node a waypoint adds to the graph where it meets its street."""

    index: int
