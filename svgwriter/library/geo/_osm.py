"""
OpenStreetMap data on maps: the role a feature's tags give it, road widths, and street graphs as road lines.
"""

from __future__ import annotations

import math
import re
from collections.abc import Hashable, Iterator, Mapping
from typing import Any, NamedTuple

import numpy as np

from ._constants import AREA_ROLE, LINE_ROLE, POINT_ROLE, ROAD_CLASSES, ROAD_ROLES, ROAD_WIDTHS, TAG_KEYS

__all__ = ["Road", "feature_role", "is_osm", "is_street_graph", "road_width", "roads", "tag"]

_NUMBER = re.compile(r"[-+]?\d*\.?\d+")
_WATER_AREAS = {"natural": {"water", "bay", "strait"}, "waterway": {"riverbank", "dock", "boatyard"},
                "landuse": {"reservoir", "basin", "salt_pond"}, "leisure": {"swimming_pool", "marina"},
                "amenity": {"fountain"}, "place": {"sea", "ocean"}}
_WATER_LINES = {"waterway": {"river", "stream", "canal", "drain", "ditch", "brook", "tidal_channel"},
                "natural": {"coastline"}}
_FOREST = {"natural": {"wood"}, "landuse": {"forest"}}
_GREEN = {"leisure": {"park", "garden", "playground", "pitch", "golf_course", "nature_reserve", "recreation_ground",
                      "common", "dog_park"},
          "landuse": {"grass", "meadow", "recreation_ground", "village_green", "allotments", "cemetery", "orchard",
                      "vineyard", "greenfield"},
          "natural": {"scrub", "heath", "grassland", "wetland", "fell"}}
_SAND = {"natural": {"beach", "sand", "dune", "scree", "shingle"}, "leisure": {"beach_resort"}}
_RAILS = {"rail", "light_rail", "subway", "tram", "narrow_gauge", "monorail", "funicular", "preserved"}


class Road(NamedTuple):
    """One road of a street graph: its points in the graph's CRS, ``highway`` value, width tag and name."""

    points: np.ndarray
    highway: str
    width: object
    name: str | None


def tag(tags: Mapping[str, Any], key: str) -> str | None:
    """The first value of tag *key* as text: lists give their first item, NaN and empty values None."""
    value = tags.get(key)
    if isinstance(value, (list, tuple)):
        value = value[0] if value else None
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    return text or None


def feature_role(tags: Mapping[str, Any], kind: str) -> str:
    """The map role of a feature from its OpenStreetMap tags and the kind of its geometry.

    Parameters
    ----------
    tags : mapping
        The feature's tags (other properties are ignored).
    kind : {"area", "line", "point"}
        What its geometry is.

    Returns
    -------
    str
        A ``map.*`` role, or the plain ``geo.area``, ``geo.line`` or ``geo.point`` role when no tag decides.
    """
    values = {key: tag(tags, key) for key in TAG_KEYS}
    building = values["building"] or values["building:part"]
    if building and building != "no" and kind == "area":
        return "map.building"
    if kind == "line":
        highway = values["highway"]
        if highway:
            return ROAD_ROLES[ROAD_CLASSES.get(highway, "minor")]
        if values["railway"] in _RAILS:
            return "map.railway"
        if _matches(values, _WATER_LINES):
            return "map.waterway"
        return LINE_ROLE
    if kind == "point":
        return POINT_ROLE
    for group, role in ((_WATER_AREAS, "map.water"), (_FOREST, "map.forest"), (_GREEN, "map.park"),
                        (_SAND, "map.sand")):
        if _matches(values, group):
            return role
    if values["natural"] == "water" or values["water"]:
        return "map.water"
    if values["landuse"] or values["amenity"] or values["highway"] or values["railway"]:
        return "map.landuse"
    return AREA_ROLE


def road_width(highway: str, width: object = None) -> float:
    """A road's width in meters: its ``width`` tag when it holds a number, else the typical width of *highway*."""
    if isinstance(width, (list, tuple)):
        width = width[0] if width else None
    if isinstance(width, (int, float)) and not (isinstance(width, float) and math.isnan(width)) and width > 0:
        return float(width)
    if isinstance(width, str) and (found := _NUMBER.search(width)) is not None and float(found.group()) > 0:
        return float(found.group())
    return ROAD_WIDTHS.get(highway, 4.0)


def is_street_graph(item: object) -> bool:
    """Whether *item* is a street graph: a networkx graph whose ``graph`` dict names a ``crs`` and whose nodes have
    ``x`` and ``y`` (osmnx makes these)."""
    graph = getattr(item, "graph", None)
    nodes = getattr(item, "nodes", None)
    if not isinstance(graph, dict) or "crs" not in graph or nodes is None or not hasattr(item, "edges"):
        return False
    try:
        first = next(iter(nodes(data=True)), None)
    except TypeError:
        return False
    return first is None or ("x" in first[1] and "y" in first[1])


def is_osm(item: object) -> bool:
    """Whether *item* holds OpenStreetMap data, as osmnx returns it (a street graph, or features indexed by
    OSM element type and id)."""
    graph = getattr(item, "graph", None)
    if isinstance(graph, dict) and str(graph.get("created_with", "")).lower().startswith("osmnx"):
        return True
    index = getattr(item, "index", None)
    names = [str(name) for name in (getattr(index, "names", None) or ())]
    columns = getattr(item, "columns", ())
    return names[:2] == ["element", "id"] or names[:2] == ["element_type", "osmid"] or "osmid" in columns


def roads(graph: Any) -> Iterator[Road]:
    """Every street of an osmnx-style graph once (the two directions of a two-way street are one road)."""
    seen: set[tuple[Hashable, Hashable, Hashable]] = set()
    positions = {node: (float(data["x"]), float(data["y"])) for node, data in graph.nodes(data=True)}
    multi = graph.is_multigraph() if hasattr(graph, "is_multigraph") else False
    edges = graph.edges(keys=True, data=True) if multi else ((u, v, 0, d) for u, v, d in graph.edges(data=True))
    for u, v, key, data in edges:
        ends = (u, v) if _order(u) <= _order(v) else (v, u)
        if (*ends, key) in seen:
            continue
        seen.add((*ends, key))
        geometry = data.get("geometry")
        if geometry is not None:
            points = np.asarray(getattr(geometry, "coords", geometry), dtype=float)[:, :2]
        else:
            points = np.array([positions[u], positions[v]], dtype=float)
        highway = tag(data, "highway") or "road"
        yield Road(points, highway, data.get("width"), tag(data, "name"))


def _matches(values: Mapping[str, str | None], group: Mapping[str, set[str]]) -> bool:
    return any(values.get(key) in wanted for key, wanted in group.items())


def _order(node: Hashable) -> tuple[str, str]:
    return type(node).__name__, str(node)
