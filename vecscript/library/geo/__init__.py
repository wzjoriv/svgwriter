"""
Maps and geometry: maps of geographic data, GeoJSON and shapely geometries drawn as editable SVG, and drawings
as geometries.

``Map`` projects geographic data onto a page, north up and true to aspect: GeoDataFrames, osmnx street graphs,
shapely geometries and GeoJSON, in themed layers (water, green areas, roads by class, buildings), with routes,
markers, contours, hill shading, a scale bar, a north arrow, a legend and the data's credits. ``place`` maps a
town from a map data provider (OpenStreetMap by default, cached on disk), ``fetch`` gives its data, and
``providers`` lists the providers (``vs.registry.map_provider`` adds one); ``doc.add(data)`` draws data with a CRS as a map. ``draw`` keeps a geometry's
coordinates instead (``doc.add(geom)`` for anything with ``__geo_interface__`` and no CRS), and ``geometry``
goes the other way without shapely; ``doc.to_object("shapely")`` wraps it as a shapely geometry. The ``geojson``
and ``wkt`` formats read and write files.

Examples
--------
>>> import vecscript as vs
>>> line = vs.geo.draw({"type": "LineString", "coordinates": [[0, 0], [10, 5]]})
>>> doc = vs.Document.from_object(line)
>>> vs.geo.geometry(doc)["type"]
'LineString'
>>> m = vs.geo.Map(center=(8.71, 49.41), dist=800, width=300)
>>> m.to_page((8.71, 49.41))
Point(x=150.0, y=150.0)
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._component import COMPONENTS as _COMPONENTS
from ._draw import draw, is_geometry
from ._furniture import Legend, NorthArrow, ScaleBar, nice_distance
from ._map import Map
from ._map_data import is_geographic
from ._place import place
from ._projection import Projection
from ._providers import MapData, MapProvider, fetch
from ._shapes import features, geometry
from ._wkt import from_wkt, to_wkt

__all__ = ["Legend", "Map", "MapData", "MapProvider", "NorthArrow", "Projection", "ScaleBar", "draw", "features", "fetch",
           "from_wkt", "geometry", "is_geographic", "is_geometry", "nice_distance", "place", "providers", "to_wkt"]

_COMPONENTS.seal()

if TYPE_CHECKING:
    from ..._internal._registry import Catalog

    providers: Catalog[type[MapProvider]]


def __getattr__(name: str) -> object:
    """``providers``: the catalog of ``vs.registry.map_provider``, made on first use."""
    if name == "providers":
        from ..._internal._presets import MAP_PROVIDERS
        from ..._internal._registry import Catalog

        catalog = Catalog(MAP_PROVIDERS)
        globals()["providers"] = catalog
        return catalog
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
