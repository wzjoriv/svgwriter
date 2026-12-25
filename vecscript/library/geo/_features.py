"""
Geographic data read for maps: features of points, lines and areas as coordinate arrays, projected in one pass.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, Literal, NamedTuple

import numpy as np

from ._constants import COLLECTION_TYPES, GEOMETRY_TYPES, LABEL_PROPERTY, TAG_KEYS
from ._draw import geo_mapping, is_geometry

__all__ = ["Feature", "Part", "bounds", "is_map_data", "project", "read_features"]

Kind = Literal["area", "line", "point"]


class Part(NamedTuple):
    """One drawable piece: an area's rings, a line's points or a point, as ``(N, 2)`` arrays."""

    kind: Kind
    arrays: list[np.ndarray]


class Feature(NamedTuple):
    """The parts of one feature and its properties (OSM tags and the kept columns)."""

    parts: list[Part]
    properties: dict[str, Any]


def is_map_data(item: object) -> bool:
    """Whether a map draws *item* as geographic data: a geometry, a GeoJSON mapping or a geopandas object."""
    if isinstance(item, Mapping):
        return item.get("type") in (*GEOMETRY_TYPES, *COLLECTION_TYPES)
    return is_geometry(item)


def read_features(item: object, keep: Sequence[str] | bool = (LABEL_PROPERTY,)) -> list[Feature]:
    """The features of *item*: a GeoDataFrame row by row, a GeoJSON collection feature by feature, else one.

    Parameters
    ----------
    item : object
        A geopandas GeoDataFrame or GeoSeries, a shapely geometry, anything with ``__geo_interface__`` or a GeoJSON
        mapping.
    keep : sequence of str or bool, optional
        The properties kept besides the OSM tags that set a role: these names, every non-empty one (True) or only
        the tags (False). Defaults to ``("name",)``.

    Returns
    -------
    list of Feature
        In the item's order; features without coordinates are left out.
    """
    columns = getattr(item, "columns", None)
    if columns is not None and hasattr(item, "geometry"):
        return _table_features(item, [str(name) for name in columns], keep)
    mapping = geo_mapping(item)
    kind = mapping.get("type")
    items: Iterable[Mapping[str, Any]] = (mapping.get("features") or ()) if kind == "FeatureCollection" else [mapping]
    found = []
    for entry in items:
        geometry = entry.get("geometry") if entry.get("type") == "Feature" else entry
        properties = dict(entry.get("properties") or {}) if entry.get("type") == "Feature" else {}
        parts = _parts(geometry) if geometry else []
        if parts:
            found.append(Feature(parts, _kept(properties, keep)))
    return found


def project(features: list[Feature], convert: Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]
            ) -> list[Feature]:
    """*features* with every coordinate passed through *convert* (x and y arrays in, x and y arrays out) in one call."""
    arrays = [array for feature in features for part in feature.parts for array in part.arrays]
    if not arrays:
        return features
    stacked = np.concatenate(arrays)
    x, y = convert(stacked[:, 0], stacked[:, 1])
    moved = np.column_stack([x, y])
    ends = np.cumsum([len(array) for array in arrays])
    pieces = iter(np.split(moved, ends[:-1]))
    return [Feature([Part(part.kind, [next(pieces) for _ in part.arrays]) for part in feature.parts],
                    feature.properties) for feature in features]


def bounds(features: list[Feature]) -> tuple[float, float, float, float] | None:
    """``(minx, miny, maxx, maxy)`` of every finite coordinate of *features*; None when there is none."""
    arrays = [array for feature in features for part in feature.parts for array in part.arrays]
    if not arrays:
        return None
    stacked = np.concatenate(arrays)
    stacked = stacked[np.isfinite(stacked).all(axis=1)]
    if not len(stacked):
        return None
    low, high = stacked.min(axis=0), stacked.max(axis=0)
    return float(low[0]), float(low[1]), float(high[0]), float(high[1])


def _table_features(table: Any, columns: list[str], keep: Sequence[str] | bool) -> list[Feature]:
    """Rows of a GeoDataFrame as features, reading only the columns that set roles or are kept."""
    wanted = [name for name in columns if name in TAG_KEYS or keep is True
              or (not isinstance(keep, bool) and name in keep)]
    values = {name: table[name].to_numpy() for name in wanted if name != getattr(table.geometry, "name", None)}
    found = []
    for index, geometry in enumerate(table.geometry.to_numpy()):
        if geometry is None or getattr(geometry, "is_empty", False):
            continue
        parts = _parts(geo_mapping(geometry))
        if not parts:
            continue
        properties = {name: column[index] for name, column in values.items() if _filled(column[index])}
        found.append(Feature(parts, properties))
    return found


def _kept(properties: dict[str, Any], keep: Sequence[str] | bool) -> dict[str, Any]:
    return {key: value for key, value in properties.items() if _filled(value)
            and (key in TAG_KEYS or keep is True or (not isinstance(keep, bool) and key in keep))}


def _filled(value: object) -> bool:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return False
    return not (isinstance(value, str) and not value.strip())


def _parts(geometry: Mapping[str, Any]) -> list[Part]:
    """The parts of a GeoJSON geometry mapping (collections and Multi types flattened)."""
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if kind == "GeometryCollection":
        return [part for member in geometry.get("geometries") or () for part in _parts(member)]
    if kind == "Feature":
        inner = geometry.get("geometry")
        return _parts(inner) if inner else []
    if not coordinates:
        return []
    if kind == "Point":
        return [Part("point", [_array([coordinates])])]
    if kind in ("LineString", "LinearRing"):
        return [Part("line", [_array(coordinates)])]
    if kind == "Polygon":
        rings = [_array(ring) for ring in coordinates if len(ring) >= 3]
        return [Part("area", rings)] if rings else []
    if kind in ("MultiPoint", "MultiLineString", "MultiPolygon"):
        single = kind.removeprefix("Multi")
        return [part for member in coordinates for part in _parts({"type": single, "coordinates": member})]
    raise ValueError(f"not a GeoJSON geometry type: {kind!r} (one of {', '.join(GEOMETRY_TYPES)})")


def _array(positions: Any) -> np.ndarray:
    array = np.asarray(positions, dtype=float)
    return array.reshape(len(array), -1)[:, :2]
