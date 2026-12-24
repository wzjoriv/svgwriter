"""
``svg.geo.place``: a map of a named place or a point, fetched from OpenStreetMap through osmnx.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Literal

from ._constants import OSM_PLACE_TAGS

if TYPE_CHECKING:
    from ._map import Map

__all__ = ["place"]

PlaceLayer = Literal["water", "green", "streets", "buildings"]
_LAYERS: tuple[str, ...] = ("water", "green", "streets", "buildings")
_AREAS_AND_LINES = ("Polygon", "MultiPolygon", "LineString", "MultiLineString")


def place(query: str | Sequence[float], *, dist: float | None = None,
          layers: Sequence[PlaceLayer] = ("water", "green", "streets", "buildings"), network: str = "all",
          **options: Any) -> Map:
    """A map of a place from OpenStreetMap: its water, green areas, streets and buildings, credited.

    Fetches the data with osmnx (cached by osmnx between runs) and draws it as a :class:`Map`, one layer per
    kind, in the theme's map colors.

    Parameters
    ----------
    query : str or (float, float)
        A place name (``"Heidelberg, Germany"``), looked up in OpenStreetMap, or ``(longitude, latitude)``.
    dist : float, optional
        Meters from the place's point to each side of the map. Defaults to None: the place's own outline (a
        town's boundary), which needs a name.
    layers : sequence of {"water", "green", "streets", "buildings"}, optional
        What to fetch and draw, bottom first. Defaults to all four.
    network : str, optional
        The osmnx ``network_type`` of the streets: ``"all"``, ``"drive"``, ``"walk"``, ``"bike"``, ...
        Defaults to ``"all"``.
    **options
        Passed to :class:`Map` (``width=``, ``height=``, ``crs=``, ``attribution=``, ...).

    Returns
    -------
    Map
        The map, ``center`` and ``dist`` (or the place's outline) as its region.

    Raises
    ------
    ImportError
        If osmnx is not installed (``pip install 'pysvgwriter[geo]'``).
    ValueError
        If a layer name is unknown, or a point comes without `dist`.

    See Also
    --------
    Map : Draw data you already have.

    Notes
    -----
    This reads from the network (OpenStreetMap's Nominatim and Overpass services); a layer with nothing in the
    area is left out. The map credits "© OpenStreetMap contributors", as the OSM license asks.

    Examples
    --------
    >>> import svgwriter as svg
    >>> town = svg.geo.place("Heidelberg, Germany", dist=900, width=600)  # doctest: +SKIP
    >>> list(town.layers)  # doctest: +SKIP
    ['Background', 'Water', 'Land use', 'Roads', 'Buildings', 'Furniture']
    """
    unknown = [name for name in layers if name not in _LAYERS]
    if unknown:
        raise ValueError(f"unknown place layer(s) {', '.join(map(repr, unknown))}; choose from {', '.join(_LAYERS)}")
    ox = _osmnx()
    polygon = None
    if isinstance(query, str):
        if dist is None:
            polygon = ox.geocode_to_gdf(query).geometry.iloc[0]
            lon, lat = polygon.centroid.x, polygon.centroid.y
        else:
            lat, lon = ox.geocode(query)
    else:
        if dist is None:
            raise ValueError("a (longitude, latitude) place needs dist=<meters to each side>")
        lon, lat = float(query[0]), float(query[1])
    data = [found for name in layers if (found := _fetch(ox, name, polygon, (lat, lon), dist, network)) is not None]
    from ._map import Map

    if polygon is not None:
        options.setdefault("bounds", polygon.bounds)
    else:
        options.setdefault("center", (lon, lat))
        options.setdefault("dist", dist)
    return Map(*data, **options)


def _fetch(ox: Any, name: str, polygon: Any, point: tuple[float, float], dist: float | None, network: str) -> Any:
    """One layer's data from OpenStreetMap, or None when the area has none."""
    try:
        if name == "streets":
            if polygon is not None:
                return ox.graph_from_polygon(polygon, network_type=network, retain_all=True)
            return ox.graph_from_point(point, dist=dist, network_type=network, retain_all=True,
                                       truncate_by_edge=True)
        tags = OSM_PLACE_TAGS[name]
        found = (ox.features_from_polygon(polygon, tags) if polygon is not None
                 else ox.features_from_point(point, tags, dist=dist))
    except Exception as error:
        if type(error).__name__ in ("InsufficientResponseError", "EmptyOverpassResponse"):
            return None
        raise
    found = found[found.geometry.geom_type.isin(_AREAS_AND_LINES)]
    return found if len(found) else None


def _osmnx() -> Any:
    try:
        import osmnx
    except ImportError as error:
        from ..._internal._platform import missing

        raise missing("osmnx", "svg.geo.place") from error
    return osmnx
