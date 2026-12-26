"""
``vs.geo.place``: a map of a named place or a point, its data from a map provider (OpenStreetMap by default).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ._constants import DEFAULT_PROVIDER
from ._providers import LAYERS, PlaceLayer, fetch

if TYPE_CHECKING:
    from ._map import Map

__all__ = ["place"]


def place(query: str | Sequence[float], *, dist: float | None = None, layers: Sequence[PlaceLayer] = LAYERS,
          network: str = "all", provider: str = DEFAULT_PROVIDER, cache: bool = True, **options: Any) -> Map:
    """A map of a place: its water, green areas, streets and buildings from a map provider, credited.

    Fetches the data with :func:`fetch` (OpenStreetMap through osmnx unless `provider` names another; cached
    on disk, so a request seen before needs no network) and draws it as a :class:`Map`, one layer per kind, in
    the theme's map colors.

    Parameters
    ----------
    query : str or (float, float)
        A place name (``"Lawrence, Massachusetts"``), or ``(longitude, latitude)``.
    dist : float, optional
        Meters from the place's point to each side of the map. Defaults to None: the place's own outline (a
        town's boundary), which needs a name.
    layers : sequence of {"water", "green", "streets", "buildings"}, optional
        What to fetch and draw. Defaults to all four.
    network : str, optional
        The kind of street network: ``"all"``, ``"drive"``, ``"walk"``, ``"bike"``, ... Defaults to ``"all"``.
    provider : str, optional
        The map data provider, by its name in ``vs.registry.map_provider``. Defaults to ``"osm"``.
    cache : bool, optional
        Read and write the provider's disk cache. Defaults to True.
    **options
        Passed to :class:`Map` (``width=``, ``height=``, ``crs=``, ``attribution=``, ...).

    Returns
    -------
    Map
        The map, ``center`` and ``dist`` (or the place's outline) as its region, crediting the provider.

    Raises
    ------
    ImportError
        If the provider needs a package that is missing (osmnx: ``pip install "vecscript[geo]"``).
    ValueError
        If a layer name is unknown, or a point comes without `dist`.
    UnknownNameError
        If no provider has that name.

    See Also
    --------
    fetch : The data without the map.
    Map : Draw data you already have.
    MapProvider : Add a provider.

    Notes
    -----
    A request not in the cache reads from the network (for OpenStreetMap, its Nominatim and Overpass
    services); a layer with nothing in the area is left out. vecscript ships downtown Lawrence,
    Massachusetts (``dist=400, network="walk"``), which works offline.

    Examples
    --------
    >>> import vecscript as vs
    >>> town = vs.geo.place("Lawrence, Massachusetts", dist=400, network="walk", width=400)
    >>> list(town.layers)
    ['Background', 'Land use', 'Water', 'Roads', 'Buildings', 'Furniture']
    """
    data = fetch(query, dist=dist, layers=layers, network=network, provider=provider, cache=cache)
    from ._map import Map

    if data.center is not None and data.dist is not None:
        options.setdefault("center", data.center)
        options.setdefault("dist", data.dist)
    else:
        options.setdefault("bounds", data.bounds)
    return Map(*data, **options)
