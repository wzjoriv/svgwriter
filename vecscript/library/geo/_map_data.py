"""
What a map is drawn from: data sources with their CRS and credits, and the projection they settle.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np

from ._constants import LABEL_PROPERTY, LONLAT, OSM_CREDIT
from ._crs import crs_of, crs_text, is_lonlat, is_projected, local_crs, transformer
from ._features import Feature, bounds, is_map_data, project, read_features
from ._osm import is_osm, is_street_graph, roads
from ._projection import Projection, fit_projection, square_region

if TYPE_CHECKING:
    from ...model.theme.theme import Theme

__all__ = ["Source", "attribution_text", "credit_of", "projection_for", "is_geographic", "source_of"]

Box = tuple[float, float, float, float]
_EDGE_SAMPLES = 9


def is_geographic(value: object) -> bool:
    """Whether *value* is map data that names its place on Earth: a street graph, or geometries with a CRS.

    ``doc.add(value)`` draws such data as a :class:`~vecscript.geo.Map`; geometries without a CRS keep their
    coordinates (:func:`~vecscript.geo.draw`).

    Parameters
    ----------
    value : object
        Anything.

    Returns
    -------
    bool
        True for osmnx street graphs (networkx graphs with ``graph["crs"]`` and node ``x``, ``y``) and for
        geopandas objects (anything with ``__geo_interface__``) whose ``crs`` is set.

    Examples
    --------
    >>> import vecscript as vs
    >>> vs.geo.is_geographic({"type": "Point", "coordinates": [8.7, 49.4]})
    False
    """
    if is_street_graph(value):
        return True
    return is_map_data(value) and not isinstance(value, dict) and crs_of(value) is not None


@dataclass
class Source:
    """One piece of data for a map: its features (or street graph), its CRS and how it is drawn."""

    features: list[Feature]
    graph: Any
    crs: str
    credit: str | None
    label: str | None = None
    role: str | None = None


def source_of(item: object, *, crs: Any = None, label: str | None = None, role: str | None = None,
              keep: Sequence[str] | bool = (LABEL_PROPERTY,)) -> Source:
    """*item* read as map data, its CRS its own (or *crs*, else lon / lat).

    Raises
    ------
    TypeError
        If *item* is no geographic data.
    """
    declared = crs_text(crs) or crs_of(item)
    if is_street_graph(item):
        return Source([], item, declared or LONLAT, credit_of(item), label, role)
    if is_map_data(item):
        return Source(read_features(item, keep), None, declared or LONLAT, credit_of(item), label, role)
    raise TypeError(f"a map draws geographic data (GeoDataFrame, street graph, shapely geometry, GeoJSON), "
                    f"not {type(item).__name__}")


def projection_for(sources: list[Source], *, crs: str | None, bounds: Box | None, center: tuple[float, float] | None,
                   dist: float | None, size: tuple[float | None, float | None], padding: float,
                   theme: Theme) -> Projection:
    """The projection of a map: its CRS, then the region of *bounds*, *center* and *dist*, or else of *sources*.

    A map given no size is *theme*'s ``map.width`` wide.

    Raises
    ------
    ValueError
        If no region can be found (no options and no coordinates in the data).
    """
    if crs is None:
        crs = next((source.crs for source in sources if is_projected(source.crs)), None)
    if crs is None:
        lon, lat = center if center is not None else _middle(bounds if bounds is not None else _lonlat_box(sources))
        crs = local_crs(lon, lat)
    if bounds is not None:
        region = _projected_box(bounds, crs)
    elif center is not None and dist is not None:
        region = square_region(crs, center[0], center[1], float(dist))
    else:
        region = _data_box(sources, crs)
    width, height = size
    return fit_projection(crs, region, width, height, padding, theme.dimension("map.width"))


def credit_of(item: object) -> str | None:
    """The credit *item* needs: the one its provider marked on it (``graph["attribution"]``, ``attrs["attribution"]``),
    else "© OpenStreetMap contributors" for data osmnx made, else None."""
    graph = getattr(item, "graph", None)
    marks = graph if isinstance(graph, dict) else getattr(item, "attrs", None)
    if isinstance(marks, dict) and isinstance(marks.get("attribution"), str) and marks["attribution"]:
        return marks["attribution"]
    return OSM_CREDIT if is_osm(item) else None


def attribution_text(credits: list[str], extra: str | bool | None) -> str | None:
    """The credit line: the data's credits, then *extra*; None when *extra* is False or nothing is credited."""
    if extra is False:
        return None
    parts = [*credits, *([extra] if isinstance(extra, str) and extra else [])]
    return " \u00b7 ".join(parts) or None


def _middle(box: Box) -> tuple[float, float]:
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def _points(source: Source) -> list[Feature]:
    """The features of *source*, a street graph's roads as line features."""
    if source.graph is None:
        return source.features
    from ._features import Part

    return [Feature([Part("line", [road.points for road in roads(source.graph)])], {})]


def _lonlat_box(sources: list[Source]) -> Box:
    """Lon / lat bounds of every source's coordinates."""
    boxes = []
    for source in sources:
        features = _points(source)
        if not is_lonlat(source.crs):
            features = project(features, transformer(source.crs, LONLAT))
        if (found := bounds(features)) is not None:
            boxes.append(found)
    return _union(boxes)


def _data_box(sources: list[Source], crs: str) -> Box:
    """Bounds of every source's coordinates in *crs*."""
    boxes = [found for source in sources
             if (found := bounds(project(_points(source), transformer(source.crs, crs)))) is not None]
    return _union(boxes)


def _projected_box(box: Box, crs: str) -> Box:
    """A lon / lat box's bounds in *crs*, its edges sampled so curved edges are covered."""
    west, south, east, north = box
    steps = np.linspace(0.0, 1.0, _EDGE_SAMPLES)
    lon = np.concatenate([west + (east - west) * steps, np.full(_EDGE_SAMPLES, east),
                          east - (east - west) * steps, np.full(_EDGE_SAMPLES, west)])
    lat = np.concatenate([np.full(_EDGE_SAMPLES, south), south + (north - south) * steps,
                          np.full(_EDGE_SAMPLES, north), north - (north - south) * steps])
    x, y = transformer(LONLAT, crs)(lon, lat)
    return float(x.min()), float(y.min()), float(x.max()), float(y.max())


def _union(boxes: list[Box]) -> Box:
    if not boxes:
        raise ValueError("the map's data has no coordinates: give bounds= or center= and dist=")
    array = np.asarray(boxes)
    return float(array[:, 0].min()), float(array[:, 1].min()), float(array[:, 2].max()), float(array[:, 3].max())
