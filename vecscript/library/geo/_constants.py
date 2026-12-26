"""
Constants for ``vecscript.library.geo``: drawing defaults, GeoJSON type names, the WKT grammar, and maps:
projections, OpenStreetMap tags, road widths, roles and layers.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "AREA_ROLE",
    "ATTRIBUTION_ROLE",
    "BACKGROUND_ROLE",
    "CONTOUR_LABEL_ROLE",
    "CONTOUR_MAJOR_ROLE",
    "CONTOUR_ROLE",
    "EARTH_RADIUS",
    "FURNITURE_LIGHT_ROLE",
    "FURNITURE_ROLE",
    "LABEL_ROLE",
    "LAYER_RANKS",
    "LEGEND_CORNERS",
    "LEGEND_NAMES",
    "LOCAL_CRS",
    "LONLAT",
    "LONLAT_NAMES",
    "MARKER_ROLE",
    "NICE_STEPS",
    "NORTH_ARROW_CORNERS",
    "OSM_CREDIT",
    "OSM_PLACE_TAGS",
    "PANEL_ROLE",
    "ROAD_CASING_ROLE",
    "ROAD_CLASSES",
    "ROAD_ROLES",
    "ROAD_WIDTHS",
    "ROLE_LAYERS",
    "ROLE_RANKS",
    "ROUTE_HALO_ROLE",
    "ROUTE_ROLE",
    "ROUTE_SNAP_TOLERANCE",
    "SCALE_BAR_CORNERS",
    "TAG_KEYS",
    "TEXT_ROLE",
    "COLLECTION_TYPES",
    "DATA_PREFIX",
    "DEFAULT_RADIUS",
    "DEFAULT_TOLERANCE",
    "GEOMETRY_TYPES",
    "HILLSHADE_LIGHT_ROLE",
    "HILLSHADE_SHADOW_ROLE",
    "ID_PROPERTY",
    "LABEL_PROPERTY",
    "LINE_ROLE",
    "MULTI_OF",
    "POINT_MARK",
    "POINT_ROLE",
    "POINT_VALUE",
    "WKT_NAMES",
    "WKT_PRECISION",
    "WKT_TOKEN_RE",
]

DEFAULT_RADIUS: Final = 3.0
"""Radius, in user units after scaling, of the circle a Point is drawn as."""
DEFAULT_TOLERANCE: Final = 0.1
"""Largest distance, in user units, a flattened curve strays from the curve."""
AREA_ROLE: Final = "geo.area"
"""The theme role of polygons; the roles are declared in ``theme.toml`` here."""
LINE_ROLE: Final = "geo.line"
"""The theme role of line strings."""
POINT_ROLE: Final = "geo.point"
"""The theme role of the circles drawn for points."""

POINT_MARK: Final = "data-geo"
"""Attribute that marks a circle drawn for a Point, so the way out gives the Point back."""
POINT_VALUE: Final = "point"
DATA_PREFIX: Final = "data-"
"""Feature properties become ``data-*`` attributes."""
LABEL_PROPERTY: Final = "name"
"""The property shown as the element's label (``inkscape:label``)."""
ID_PROPERTY: Final = "id"
"""Where a feature id that is not a valid XML id is kept, as ``data-id``."""

GEOMETRY_TYPES: Final = ("Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon",
                         "GeometryCollection")
COLLECTION_TYPES: Final = ("Feature", "FeatureCollection")
MULTI_OF: Final = {"Point": "MultiPoint", "LineString": "MultiLineString", "Polygon": "MultiPolygon"}

WKT_NAMES: Final = {name.upper(): name for name in (*GEOMETRY_TYPES, "LinearRing")}
"""WKT keywords to their GeoJSON type (a LinearRing reads as a closed LineString)."""
WKT_TOKEN_RE: Final = re.compile(r"\s*(?:([A-Za-z]+)|([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)|([(),;=]))")
WKT_PRECISION: Final = 15
"""Significant digits of a written WKT coordinate."""

EARTH_RADIUS: Final = 6371008.8
"""Mean radius of the Earth in meters, the sphere of the local map projection."""
LONLAT: Final = "EPSG:4326"
"""Longitude and latitude in degrees on WGS 84, the CRS of GeoJSON and of data that names none."""
LONLAT_NAMES: Final = frozenset({"EPSG:4326", "OGC:CRS84", "WGS84", "CRS84", "LONLAT"})
"""Spellings of :data:`LONLAT`, upper case without spaces."""
LOCAL_CRS: Final = "+proj=aeqd +lat_0={lat} +lon_0={lon} +R={radius} +units=m +no_defs"
"""PROJ text of the local projection: azimuthal equidistant on a sphere, centered on the map."""
NICE_STEPS: Final = (1.0, 2.0, 2.5, 5.0)
"""Leading digits of a scale bar's length (times a power of ten)."""
ROUTE_SNAP_TOLERANCE: Final = 1e-6
"""Page units within which a waypoint is on a street, and two route points are one."""
LENGTH_KEY: Final = "length"
"""The street graph edge attribute holding an edge's length in meters, as osmnx sets it."""
OSM_CREDIT: Final = "\u00a9 OpenStreetMap contributors"
"""The credit OpenStreetMap data asks for wherever it is shown (ODbL)."""

BACKGROUND_ROLE: Final = "map.background"
ROAD_CASING_ROLE: Final = "map.road.casing"
ROUTE_ROLE: Final = "map.route"
ROUTE_HALO_ROLE: Final = "map.route.halo"
MARKER_ROLE: Final = "map.marker"
LABEL_ROLE: Final = "map.label"
TEXT_ROLE: Final = "map.text"
ATTRIBUTION_ROLE: Final = "map.attribution"
FURNITURE_ROLE: Final = "map.furniture"
FURNITURE_LIGHT_ROLE: Final = "map.furniture.light"
PANEL_ROLE: Final = "map.panel"
CONTOUR_ROLE: Final = "map.contour"
CONTOUR_MAJOR_ROLE: Final = "map.contour.major"
CONTOUR_LABEL_ROLE: Final = "map.contour.label"
HILLSHADE_SHADOW_ROLE: Final = "map.hillshade.shadow"
HILLSHADE_LIGHT_ROLE: Final = "map.hillshade.light"

LEGEND_CORNERS: Final = ("top_left", "bottom_left", "top_right", "bottom_right")
"""The corners a legend given none tries; the first of equally free ones wins."""
SCALE_BAR_CORNERS: Final = ("bottom_left", "bottom_right", "top_left", "top_right")
"""The corners a scale bar given none tries, as :data:`LEGEND_CORNERS`."""
NORTH_ARROW_CORNERS: Final = ("top_right", "top_left", "bottom_right", "bottom_left")
"""The corners a north arrow given none tries, as :data:`LEGEND_CORNERS`."""

ROAD_CLASSES: Final = {
    **dict.fromkeys(("motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"), "major"),
    **dict.fromkeys(("secondary", "secondary_link", "tertiary", "tertiary_link"), "secondary"),
    **dict.fromkeys(("residential", "unclassified", "living_street", "service", "road", "busway", "bus_guideway",
                     "raceway", "escape"), "minor"),
    **dict.fromkeys(("footway", "path", "cycleway", "bridleway", "steps", "pedestrian", "track", "corridor",
                     "sidewalk", "crossing", "elevator"), "path"),
}
"""OpenStreetMap ``highway`` values by the class their roads are drawn as; other values draw as minor roads."""
ROAD_ROLES: Final = {kind: f"map.road.{kind}" for kind in ("path", "minor", "secondary", "major")}
"""The role of each road class, from the bottom of the drawing up."""
ROAD_WIDTHS: Final = {
    "motorway": 18.0, "trunk": 16.0, "primary": 14.0, "secondary": 12.0, "tertiary": 10.0,
    "motorway_link": 10.0, "trunk_link": 9.0, "primary_link": 8.0, "secondary_link": 7.0, "tertiary_link": 7.0,
    "residential": 7.0, "unclassified": 6.0, "living_street": 6.0, "service": 4.5, "road": 6.0, "busway": 6.0,
    "track": 3.0, "bus_guideway": 6.0, "escape": 5.0, "raceway": 10.0, "pedestrian": 6.0, "path": 2.0,
    "footway": 2.0, "cycleway": 2.5, "bridleway": 2.5, "steps": 1.5, "corridor": 2.0,
}
"""Typical road widths in meters by ``highway`` value, for roads without a ``width`` tag (4 m otherwise)."""

TAG_KEYS: Final = ("building", "building:part", "highway", "railway", "waterway", "natural", "water", "landuse",
                   "leisure", "amenity", "place")
"""The OpenStreetMap keys a feature's role is read from."""

LAYER_RANKS: Final = {"Background": 0, "Relief": 1, "Land use": 2, "Water": 3, "Roads": 4, "Railways": 5,
                      "Buildings": 6, "Contours": 7, "Data": 8, "Routes": 9, "Markers": 10, "Furniture": 11}
"""The layers of a map from the bottom up; a layer of another name stacks with the layer of its first role."""
ROLE_LAYERS: Final = {
    BACKGROUND_ROLE: "Background", "map.landuse": "Land use", "map.sand": "Land use", "map.forest": "Land use",
    "map.park": "Land use", "map.water": "Water", "map.waterway": "Water", CONTOUR_ROLE: "Contours",
    CONTOUR_MAJOR_ROLE: "Contours", ROAD_CASING_ROLE: "Roads", **dict.fromkeys(ROAD_ROLES.values(), "Roads"),
    "map.railway": "Railways", "map.building": "Buildings", "geo.area": "Data", "geo.line": "Data",
    "geo.point": "Data", ROUTE_ROLE: "Routes", MARKER_ROLE: "Markers", LABEL_ROLE: "Markers",
}
"""The layer each role's features are drawn into."""
ROLE_RANKS: Final = {role: rank for rank, role in enumerate(ROLE_LAYERS)}
"""Drawing order of roles within one layer (land use under parks, water areas under waterways)."""
LEGEND_NAMES: Final = {
    "map.water": "Water", "map.waterway": "River", "map.park": "Park", "map.forest": "Forest", "map.sand": "Sand",
    "map.landuse": "Land use", "map.building": "Building", "map.road.major": "Main road",
    "map.road.secondary": "Road", "map.road.minor": "Street", "map.road.path": "Path", "map.railway": "Railway",
    CONTOUR_ROLE: "Contour", ROUTE_ROLE: "Route", MARKER_ROLE: "Place",
}
"""What a map legend calls each role."""

OSM_PLACE_TAGS: Final = {
    "water": {"natural": ["water", "bay", "strait", "coastline"], "waterway": True,
              "landuse": ["reservoir", "basin", "salt_pond"], "leisure": ["swimming_pool", "marina"]},
    "green": {"leisure": ["park", "garden", "playground", "pitch", "golf_course", "nature_reserve",
                          "recreation_ground", "common", "dog_park"],
              "landuse": ["grass", "meadow", "forest", "recreation_ground", "village_green", "allotments",
                          "cemetery", "orchard", "vineyard"],
              "natural": ["wood", "scrub", "heath", "grassland", "wetland", "beach", "sand", "dune"]},
    "buildings": {"building": True},
}
"""What :func:`vecscript.geo.place` asks OpenStreetMap for, by layer (OSM tags; True is any value)."""

CACHE_DIGITS: Final = 6
"""Decimals kept of cached longitudes and latitudes (about 10 cm)."""
CACHE_LENGTH_DIGITS: Final = 1
"""Decimals kept of cached street lengths in meters."""
CACHE_FORMAT: Final = 1
"""The version of the map data cache files; a file of another version is fetched again."""
CACHE_FOLDER: Final = "geo"
"""The folder of map data in vecscript's cache, one subfolder per provider."""
CACHE_KEY_LENGTH: Final = 16
"""Hex digits of a request's hash naming its cache file."""
CACHE_TAGS: Final = {
    "streets": ("highway", "name"),
    "water": ("natural", "waterway", "water", "name"),
    "green": ("leisure", "landuse", "natural", "name"),
    "buildings": ("building", "name", "amenity"),
}
"""The common map tags each layer of fetched map data keeps (edge attributes, for streets)."""
DEFAULT_PROVIDER: Final = "osm"
"""The provider :func:`vecscript.geo.place` and :func:`vecscript.geo.fetch` use when none is named."""
