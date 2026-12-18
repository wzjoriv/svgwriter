"""
Maps and geometry: GeoJSON and shapely geometries drawn as editable SVG, and drawings as geometries.

``doc.add(geom)`` draws anything with ``__geo_interface__`` (shapely, geopandas) with the defaults;
``draw`` takes the options and GeoJSON mappings too. ``geometry`` goes the other way without shapely;
``doc.to_object("shapely")`` wraps it as a shapely geometry. The ``geojson`` and ``wkt`` formats read and
write files.

Examples
--------
>>> import svgwriter as svg
>>> line = svg.geo.draw({"type": "LineString", "coordinates": [[0, 0], [10, 5]]})
>>> doc = svg.Document.from_object(line)
>>> svg.geo.geometry(doc)["type"]
'LineString'
"""

from __future__ import annotations

from ._draw import draw, is_geometry
from ._shapes import features, geometry
from ._wkt import from_wkt, to_wkt

__all__ = ["draw", "features", "from_wkt", "geometry", "is_geometry", "to_wkt"]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
