"""
The ``"osm"`` map data provider: OpenStreetMap through osmnx, its tags already the common map tags.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ..._internal._presets import MAP_PROVIDERS
from ._constants import LONLAT, OSM_CREDIT, OSM_PLACE_TAGS
from ._projection import square_region
from ._providers import MapData, MapProvider, PlaceLayer

__all__ = ["OpenStreetMap"]

_AREAS_AND_LINES = ("Polygon", "MultiPolygon", "LineString", "MultiLineString")
_EMPTY = ("InsufficientResponseError", "EmptyOverpassResponse")


@MAP_PROVIDERS.register(name="osm")
class OpenStreetMap(MapProvider):
    """OpenStreetMap data through osmnx: Nominatim finds the place, Overpass gives its streets and features.

    Its tags are the common map tags as they are, so it translates nothing. It needs osmnx
    (``pip install "vecscript[geo]"``) when a request is not in the cache.

    Examples
    --------
    >>> import vecscript as vs
    >>> vs.geo.providers.get("osm").attribution
    '© OpenStreetMap contributors'
    """

    name = "osm"
    attribution = OSM_CREDIT
    tiles = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

    def download(self, query: str | tuple[float, float], *, dist: float | None, layers: Sequence[PlaceLayer],
                 network: str) -> MapData:
        """Fetch the layers from OpenStreetMap: the streets in one query, the features in another.

        Parameters
        ----------
        query : str or (float, float)
            A place name, or ``(longitude, latitude)``.
        dist : float or None
            Meters to each side of the place's point; None for the place's outline.
        layers : sequence of {"water", "green", "streets", "buildings"}
            What to fetch.
        network : str
            The osmnx ``network_type``.

        Returns
        -------
        MapData
            The data; a layer with nothing in the area is None.

        Raises
        ------
        ImportError
            If osmnx is missing.
        """
        ox = _osmnx()
        polygon = None
        point: tuple[float, float] | None = None
        if isinstance(query, str) and dist is None:
            polygon = ox.geocode_to_gdf(query).geometry.iloc[0]
            west, south, east, north = (float(value) for value in polygon.bounds)
            data = MapData((west, south, east, north))
        else:
            lat, lon = ox.geocode(query) if isinstance(query, str) else (query[1], query[0])
            assert dist is not None
            data = MapData(square_region(LONLAT, float(lon), float(lat), float(dist)), (float(lon), float(lat)),
                           float(dist))
            point = (float(lat), float(lon))
        if "streets" in layers:
            data.streets = _empty_none(lambda: ox.graph_from_polygon(polygon, network_type=network, retain_all=True)
                                       if polygon is not None else
                                       ox.graph_from_point(point, dist=dist, network_type=network, retain_all=True,
                                                           truncate_by_edge=True))
        kinds = [name for name in layers if name in OSM_PLACE_TAGS]
        if kinds:
            tags = _union(OSM_PLACE_TAGS[name] for name in kinds)
            found = _empty_none(lambda: ox.features_from_polygon(polygon, tags) if polygon is not None
                                else ox.features_from_point(point, tags, dist=dist))
            if found is not None:
                found = found[found.geometry.geom_type.isin(_AREAS_AND_LINES)]
                for name in kinds:
                    chosen = found[found.apply(lambda row, name=name: _layer_of(row) == name, axis=1)]
                    setattr(data, name, chosen if len(chosen) else None)
        return data


def _osmnx() -> Any:
    try:
        import osmnx
    except ImportError as error:
        from ..._internal._platform import missing

        raise missing("osmnx", "vs.geo.place") from error
    return osmnx


def _empty_none(call: Any) -> Any:
    try:
        return call()
    except Exception as error:
        if type(error).__name__ in _EMPTY:
            return None
        raise


def _union(groups: Any) -> dict[str, Any]:
    """OSM tag queries joined: a key asked for any value (True) stays so, value lists merge."""
    merged: dict[str, Any] = {}
    for group in groups:
        for key, values in group.items():
            if values is True or merged.get(key) is True:
                merged[key] = True
            else:
                merged[key] = sorted({*merged.get(key, []), *values})
    return merged


def _layer_of(row: Any) -> str | None:
    """The layer a feature belongs to: the first whose tag query it matches (water, then green, then buildings)."""
    from ._osm import tag

    for name, group in OSM_PLACE_TAGS.items():
        for key, values in group.items():
            value = tag(row, key) if key in row.index else None
            if value is not None and (values is True or value in values):
                return name
    return None
