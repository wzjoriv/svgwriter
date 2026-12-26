"""
The disk cache of map data: one compact JSON file per provider request, in vecscript's user cache, seeded by the
files shipped in ``geo/data``.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from ._constants import (
    CACHE_DIGITS,
    CACHE_FOLDER,
    CACHE_FORMAT,
    CACHE_KEY_LENGTH,
    CACHE_LENGTH_DIGITS,
    CACHE_TAGS,
    LENGTH_KEY,
    LONLAT,
)
from ._providers import SEED_DIR, MapData

if TYPE_CHECKING:
    from collections.abc import Sequence

__all__ = ["cache_key", "cache_path", "encode", "read_cached", "write_cached"]

Request = tuple[Any, float | None, tuple[str, ...], str]
"""A provider request: the place, the distance, the layers and the street network."""
_FEATURE_LAYERS = ("water", "green", "buildings")


def cache_key(provider: str, query: str | tuple[float, float], dist: float | None, layers: Sequence[str],
              network: str) -> str:
    """The name of a request's cache file: a hash of the request, the same however the place is spelled in case."""
    place = (" ".join(query.split()).casefold() if isinstance(query, str)
             else [round(float(value), CACHE_DIGITS) for value in query])
    text = json.dumps([CACHE_FORMAT, provider, place, None if dist is None else float(dist), sorted(layers), network])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:CACHE_KEY_LENGTH]


def cache_path(provider: str, key: str) -> Path:
    """Where the user cache keeps a request's file."""
    from ..._internal._platform import cache_dir

    return cache_dir() / CACHE_FOLDER / provider / f"{key}.json"


def read_cached(provider: str, key: str) -> MapData | None:
    """The cached data of a request, from the user cache or the shipped seeds; None when neither has it."""
    for path in (cache_path(provider, key), SEED_DIR / provider / f"{key}.json"):
        if path.is_file():
            with path.open(encoding="utf-8") as file:
                raw = json.load(file)
            if raw.get("format") == CACHE_FORMAT:
                return decode(raw)
    return None


def write_cached(provider: str, key: str, request: Request, data: MapData) -> Path:
    """Write a request's data into the user cache; the file written."""
    path = cache_path(provider, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".part")
    temporary.write_text(json.dumps(encode(request, data), separators=(",", ":"), ensure_ascii=False),
                         encoding="utf-8")
    temporary.replace(path)
    return path


def encode(request: Request, data: MapData) -> dict[str, Any]:
    """*data* as the cache's JSON: rounded coordinates, the common tags only, two-way streets once."""
    query, dist, layers, network = request
    raw: dict[str, Any] = {"format": CACHE_FORMAT, "request": {"query": query, "dist": dist, "layers": list(layers),
                                                               "network": network},
                           "bounds": [round(float(value), CACHE_DIGITS) for value in data.bounds],
                           "center": None if data.center is None else [round(float(v), CACHE_DIGITS) for v in data.center],
                           "dist": data.dist, "attribution": data.attribution}
    if data.streets is not None:
        raw["streets"] = _encode_streets(data.streets)
    for name in _FEATURE_LAYERS:
        frame = getattr(data, name)
        if frame is not None and len(frame):
            raw[name] = _encode_features(frame, CACHE_TAGS[name])
    return raw


def decode(raw: dict[str, Any]) -> MapData:
    """Cache JSON back as map data: a networkx street graph and GeoDataFrames, credited."""
    import geopandas as gpd

    attribution = str(raw.get("attribution") or "")
    center = raw.get("center")
    data = MapData(tuple(raw["bounds"]), None if center is None else (float(center[0]), float(center[1])),
                   raw.get("dist"), attribution=attribution)
    if "streets" in raw:
        data.streets = _decode_streets(raw["streets"], attribution)
    for name in _FEATURE_LAYERS:
        if name in raw:
            columns = [*CACHE_TAGS[name], "geometry"]
            frame = gpd.GeoDataFrame.from_features(raw[name], crs=LONLAT)
            frame = frame.reindex(columns=columns)
            frame = gpd.GeoDataFrame(frame, geometry="geometry", crs=LONLAT)
            frame.attrs["attribution"] = attribution
            setattr(data, name, frame)
    return data


def _encode_streets(graph: Any) -> dict[str, Any]:
    nodes = [[node, round(float(values["x"]), CACHE_DIGITS), round(float(values["y"]), CACHE_DIGITS)]
             for node, values in graph.nodes(data=True)]
    edges = []
    seen: set[tuple[Any, Any, Any]] = set()
    for u, v, key, values in graph.edges(keys=True, data=True):
        if (v, u, key) in seen:
            continue
        seen.add((u, v, key))
        both = graph.has_edge(v, u, key)
        tags = {tag: _plain(values[tag]) for tag in CACHE_TAGS["streets"] if _present(values.get(tag))}
        length = values.get(LENGTH_KEY)
        geometry = values.get("geometry")
        line = (None if geometry is None
                else np.round(np.asarray(geometry.coords, dtype=float)[:, :2], CACHE_DIGITS).tolist())
        edges.append([u, v, tags, None if length is None else round(float(length), CACHE_LENGTH_DIGITS), line,
                      not both])
    return {"created_with": str(graph.graph.get("created_with", "")), "nodes": nodes, "edges": edges}


def _decode_streets(raw: dict[str, Any], attribution: str) -> Any:
    import networkx as nx
    from shapely.geometry import LineString

    graph = nx.MultiDiGraph(crs=LONLAT, created_with=raw.get("created_with", ""), attribution=attribution)
    for node, x, y in raw["nodes"]:
        graph.add_node(node, x=x, y=y)
    for u, v, tags, length, line, oneway in raw["edges"]:
        values = {**tags, **({} if length is None else {LENGTH_KEY: length})}
        graph.add_edge(u, v, **values, **({} if line is None else {"geometry": LineString(line)}))
        if not oneway:
            graph.add_edge(v, u, **values, **({} if line is None else {"geometry": LineString(line[::-1])}))
    return graph


def _encode_features(frame: Any, tags: Sequence[str]) -> dict[str, Any]:
    import shapely

    kept = frame.reset_index(drop=True)
    columns = [tag for tag in tags if tag in kept.columns]
    geometry = shapely.transform(kept.geometry.to_crs(LONLAT).values, lambda points: np.round(points, CACHE_DIGITS))
    features = []
    for index, shape in enumerate(geometry):
        properties = {tag: _plain(kept[tag].iloc[index]) for tag in columns if _present(kept[tag].iloc[index])}
        features.append({"type": "Feature", "properties": properties, "geometry": shapely.geometry.mapping(shape)})
    return {"type": "FeatureCollection", "features": features}


def _present(value: object) -> bool:
    return value is not None and not (isinstance(value, float) and math.isnan(value)) and value != ""


def _plain(value: object) -> object:
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, np.generic):
        return value.item()
    return value
