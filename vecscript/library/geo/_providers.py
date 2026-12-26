"""
Map data providers: where :func:`vecscript.geo.place` gets its data from, cached on disk, and the data they give.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Literal

from ..._internal._pictured import Pictured
from ._constants import DEFAULT_PROVIDER

if TYPE_CHECKING:
    import geopandas
    import networkx

__all__ = ["MapData", "MapProvider", "PlaceLayer", "fetch"]

PlaceLayer = Literal["water", "green", "streets", "buildings"]
"""The kinds of map data a provider gives, bottom first."""
LAYERS: tuple[PlaceLayer, ...] = ("water", "green", "streets", "buildings")
SEED_DIR = Path(__file__).with_name("data")
"""Where the map data shipped with vecscript lives, one folder per provider, seeding each provider's cache."""


@dataclass
class MapData(Pictured):
    """The map data of one place, whichever provider gave it.

    Iterating gives the layers present, bottom first, so ``vs.geo.Map(*data)`` draws them all.

    Attributes
    ----------
    bounds : (float, float, float, float)
        ``(west, south, east, north)`` in degrees: the region asked for.
    center : (float, float) or None
        ``(longitude, latitude)`` of the place's point, when the region is the square `dist` meters around
        it. Defaults to None (the region is the place's outline).
    dist : float or None
        Meters from `center` to each side. Defaults to None.
    streets : networkx.MultiDiGraph or None
        The street graph as osmnx gives it: nodes with ``x`` and ``y`` (longitude, latitude), edges with
        ``highway``, ``name`` where named, ``length`` in meters and ``geometry`` where the street bends;
        ``graph["crs"]`` is ``"EPSG:4326"``.
    water, green, buildings : geopandas.GeoDataFrame or None
        Water areas and waterways, green areas (parks, woods, sand) and building footprints, in
        ``EPSG:4326``, with the common map tags as columns (``natural``, ``waterway``, ``leisure``,
        ``landuse``, ``building``, ``name``, ...).
    attribution : str
        The credit the provider's license asks for; maps drawn from the data show it.

    Notes
    -----
    The common tags are OpenStreetMap's keys and values (``highway=residential``, ``natural=water``, ...),
    which the map's roles read; a provider with another vocabulary translates into them. The credit rides on
    the data itself (``graph["attribution"]`` and ``gdf.attrs["attribution"]``), so a map credits it however
    the data reaches it.
    """

    bounds: tuple[float, float, float, float]
    center: tuple[float, float] | None = None
    dist: float | None = None
    streets: networkx.MultiDiGraph | None = None
    water: geopandas.GeoDataFrame | None = None
    green: geopandas.GeoDataFrame | None = None
    buildings: geopandas.GeoDataFrame | None = None
    attribution: str = field(default="")

    def __iter__(self) -> Iterator[Any]:
        for name in LAYERS:
            layer = getattr(self, name)
            if layer is not None:
                yield layer

    def find(self, name: str) -> tuple[float, float]:
        """Where the feature called *name* is: a point on it, as ``(longitude, latitude)``.

        Buildings come first, then green areas, water and streets, by their ``name`` tag. The point is inside
        an area (a building, a park), halfway along a line (a canal, a street, all its pieces together), so a
        marker or a route's waypoint lands on the feature.

        Parameters
        ----------
        name : str
            The feature's name: exactly, else ignoring case, else a part of one name only (``"City Hall"``
            finds ``"Lawrence City Hall"``).

        Returns
        -------
        (float, float)
            Longitude and latitude, ready for :meth:`Map.marker`, :meth:`Map.route` and :meth:`Map.to_page`.

        Raises
        ------
        UnknownNameError
            If no feature has the name (the error offers the closest names), or it is a part of several names.

        Examples
        --------
        >>> import vecscript as vs
        >>> town = vs.geo.fetch("Lawrence, Massachusetts", dist=400, network="walk")
        >>> hall = town.find("City Hall")
        >>> [round(value, 3) for value in hall]
        [-71.16, 42.708]
        >>> town.find("Lawrense City Hall")
        Traceback (most recent call last):
        ...
        vecscript.errors.UnknownNameError: nothing in the map data is called 'Lawrense City Hall'; did you mean 'Lawrence City Hall'?
        """
        from ._find import find_named, frame_names, named_point, street_names

        layers = (self.buildings, self.green, self.water)
        named = [pair for frame in layers for pair in frame_names(frame)]
        return named_point(find_named(name, [*named, *street_names(self.streets)], "the map data"))

    def __vecscript__(self) -> Any:
        from ._map import Map

        return Map(*self, bounds=self.bounds)


class MapProvider:
    """A source of map data, found by name in ``vs.registry.map_provider``; the built-in one is ``"osm"``.

    A provider turns a place, or a point and a distance, into :class:`MapData`. Subclass it, set
    :attr:`attribution`, write :meth:`download`, and register the class::

        @vs.registry.map_provider(name="survey")
        class Survey(vs.geo.MapProvider):
            attribution = "© City survey"

            def download(self, query, *, dist, layers, network):
                ...  # fetch, translate the tags into the common ones
                return vs.geo.MapData(bounds, streets=graph, buildings=footprints)

    Then ``vs.geo.place("...", provider="survey")`` maps its data. :meth:`fetch` caches what :meth:`download`
    returns on disk, so the same request reads the network once.

    Attributes
    ----------
    attribution : str
        The credit the provider's data needs, shown on every map drawn from it.
    tiles : str or None
        A URL template of the provider's basemap tiles (``{z}``, ``{x}``, ``{y}``), when it has them.
        Defaults to None.

    Examples
    --------
    >>> import vecscript as vs
    >>> osm = vs.geo.providers.get("osm")()
    >>> osm.attribution
    '© OpenStreetMap contributors'
    """

    name: ClassVar[str] = ""
    attribution: ClassVar[str] = ""
    tiles: ClassVar[str | None] = None

    def download(self, query: str | tuple[float, float], *, dist: float | None, layers: Sequence[PlaceLayer],
                 network: str) -> MapData:
        """Fetch a place's map data from the provider, uncached.

        Parameters
        ----------
        query : str or (float, float)
            A place name, or ``(longitude, latitude)``.
        dist : float or None
            Meters from the place's point to each side; None for the place's own outline.
        layers : sequence of {"water", "green", "streets", "buildings"}
            What to fetch; leave the others None.
        network : str
            The kind of street network (``"all"``, ``"drive"``, ``"walk"``, ``"bike"``, ...).

        Returns
        -------
        MapData
            The data, in longitude and latitude, with the common tags.

        Raises
        ------
        NotImplementedError
            In the base class.
        """
        raise NotImplementedError(f"{type(self).__name__} must define download()")

    def fetch(self, query: str | Sequence[float], *, dist: float | None = None,
              layers: Sequence[PlaceLayer] = LAYERS, network: str = "all", cache: bool = True) -> MapData:
        """A place's map data: from the cache when it holds the request, else downloaded and cached.

        Areas and lines reaching out of the region (a river, a long park) are cut at its bounds, so the data
        shows the region asked for. The cache is the provider's folder in vecscript's user cache, seeded by the data shipped with
        vecscript; a request found there needs no network.

        Parameters
        ----------
        query : str or (float, float)
            A place name, or ``(longitude, latitude)``.
        dist : float, optional
            Meters from the place's point to each side. Defaults to None (the place's own outline).
        layers : sequence of {"water", "green", "streets", "buildings"}, optional
            What to fetch. Defaults to all four.
        network : str, optional
            The kind of street network. Defaults to ``"all"``.
        cache : bool, optional
            Read and write the cache. Defaults to True; False always downloads and leaves the cache alone.

        Returns
        -------
        MapData
            New objects on every call, free to change.

        Raises
        ------
        ValueError
            If a layer name is unknown, or a point comes without `dist`.
        """
        from ._map_cache import cache_key, read_cached, write_cached

        unknown = [name for name in layers if name not in LAYERS]
        if unknown:
            raise ValueError(f"unknown place layer(s) {', '.join(map(repr, unknown))}; choose from {', '.join(LAYERS)}")
        where: str | tuple[float, float] = query if isinstance(query, str) else (float(query[0]), float(query[1]))
        if not isinstance(where, str) and dist is None:
            raise ValueError("a (longitude, latitude) place needs dist=<meters to each side>")
        wanted: tuple[PlaceLayer, ...] = tuple(name for name in LAYERS if name in layers)
        name = self.name or type(self).__name__.lower()
        key = cache_key(name, where, dist, wanted, network)
        if cache and (found := read_cached(name, key)) is not None:
            return found
        data = self.download(where, dist=dist, layers=wanted, network=network)
        data.attribution = data.attribution or self.attribution
        _clip(data)
        for layer in data:
            _credit(layer, data.attribution)
        if cache:
            write_cached(name, key, (where, dist, wanted, network), data)
            found = read_cached(name, key)
            if found is not None:
                return found
        return data


def fetch(query: str | Sequence[float], *, dist: float | None = None, layers: Sequence[PlaceLayer] = LAYERS,
          network: str = "all", provider: str = DEFAULT_PROVIDER, cache: bool = True) -> MapData:
    """A place's map data from a provider (OpenStreetMap by default), cached on disk.

    :func:`place` is ``vs.geo.Map(*fetch(...))``; fetch the data itself to look into it, change it or route
    along its streets.

    Parameters
    ----------
    query : str or (float, float)
        A place name (``"Lawrence, Massachusetts"``), or ``(longitude, latitude)``.
    dist : float, optional
        Meters from the place's point to each side. Defaults to None: the place's own outline (a town's
        boundary), which needs a name.
    layers : sequence of {"water", "green", "streets", "buildings"}, optional
        What to fetch. Defaults to all four.
    network : str, optional
        The kind of street network: ``"all"``, ``"drive"``, ``"walk"``, ``"bike"``, ... Defaults to ``"all"``.
    provider : str, optional
        The name of the provider in ``vs.registry.map_provider``. Defaults to ``"osm"``.
    cache : bool, optional
        Read and write the provider's disk cache. Defaults to True.

    Returns
    -------
    MapData
        The street graph and the water, green areas and buildings, in longitude and latitude, with the
        provider's credit.

    Raises
    ------
    ValueError
        If a layer name is unknown, or a point comes without `dist`.
    UnknownNameError
        If no provider has that name.
    ImportError
        If the provider needs a package that is missing (osmnx for ``"osm"``: ``pip install "vecscript[geo]"``).

    See Also
    --------
    place : The data drawn as a map.
    MapProvider : Add a provider.

    Notes
    -----
    vecscript ships the OpenStreetMap data of downtown Lawrence, Massachusetts
    (``fetch("Lawrence, Massachusetts", dist=400, network="walk")``), so that request works offline. That data
    is © OpenStreetMap contributors, under the Open Database License (ODbL 1.0,
    https://opendatacommons.org/licenses/odbl/); maps of it credit OpenStreetMap by themselves.

    Examples
    --------
    >>> import vecscript as vs
    >>> town = vs.geo.fetch("Lawrence, Massachusetts", dist=400, network="walk")
    >>> town.attribution, town.streets.graph["crs"]
    ('© OpenStreetMap contributors', 'EPSG:4326')
    """
    from ..._internal._presets import MAP_PROVIDERS

    source = MAP_PROVIDERS.get(provider)()
    return source.fetch(query, dist=dist, layers=layers, network=network, cache=cache)


def _credit(layer: Any, attribution: str) -> None:
    """Mark *layer* (a street graph or a GeoDataFrame) with the credit its provider needs."""
    graph = getattr(layer, "graph", None)
    if isinstance(graph, dict):
        graph["attribution"] = attribution
    else:
        layer.attrs["attribution"] = attribution


def _clip(data: MapData) -> None:
    """Cut the feature layers of *data* at its bounds, dropping layers left empty."""
    import geopandas as gpd
    from shapely.geometry import box

    region = box(*data.bounds)
    for name in ("water", "green", "buildings"):
        frame = getattr(data, name)
        if frame is None:
            continue
        clipped = gpd.clip(frame.to_crs("EPSG:4326"), region)
        clipped = clipped[~clipped.geometry.is_empty]
        setattr(data, name, clipped if len(clipped) else None)
