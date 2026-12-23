"""
Constants for ``svgwriter.library.geo``: drawing defaults, GeoJSON type names and the WKT grammar.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "AREA_ROLE",
    "COLLECTION_TYPES",
    "DATA_PREFIX",
    "DEFAULT_RADIUS",
    "DEFAULT_TOLERANCE",
    "GEOMETRY_TYPES",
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
