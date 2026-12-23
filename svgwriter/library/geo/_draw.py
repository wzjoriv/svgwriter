"""
Geometries in: GeoJSON mappings and objects with ``__geo_interface__`` (shapely, geopandas) drawn as SVG elements.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from ._constants import (
    AREA_ROLE,
    COLLECTION_TYPES,
    DATA_PREFIX,
    DEFAULT_RADIUS,
    GEOMETRY_TYPES,
    ID_PROPERTY,
    LABEL_PROPERTY,
    LINE_ROLE,
    POINT_MARK,
    POINT_ROLE,
    POINT_VALUE,
)

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["draw", "geo_mapping", "is_geometry"]


def is_geometry(value: object) -> bool:
    """Whether *value* offers a GeoJSON ``__geo_interface__`` (shapely and geopandas objects do).

    Parameters
    ----------
    value : object
        Anything.

    Returns
    -------
    bool
        True for objects with ``__geo_interface__``; plain dictionaries are not geometries here.

    Examples
    --------
    >>> import svgwriter as svg
    >>> svg.geo.is_geometry({"type": "Point", "coordinates": [0, 0]})
    False
    """
    return not isinstance(value, Mapping) and hasattr(value, "__geo_interface__")


def geo_mapping(value: object) -> Mapping[str, Any]:
    """*value* as a GeoJSON mapping: itself, or its ``__geo_interface__``."""
    if isinstance(value, Mapping):
        return value
    interface = getattr(value, "__geo_interface__", None)
    if callable(interface):
        interface = interface()
    if not isinstance(interface, Mapping):
        raise TypeError(f"{type(value).__name__} is not a geometry: pass a GeoJSON mapping or an object with "
                        "__geo_interface__ (shapely, geopandas)")
    return interface


class _Drawer:
    """Turns GeoJSON coordinates into user units and GeoJSON objects into elements."""

    def __init__(self, flip: bool, scale: float, radius: float) -> None:
        self.flip = flip
        self.scale = scale
        self.radius = radius

    def xy(self, position: Sequence[float]) -> tuple[float, float]:
        x, y = float(position[0]) * self.scale, float(position[1]) * self.scale
        return x, -y if self.flip else y

    def element(self, item: Mapping[str, Any]) -> Element:
        from ...model.elements.shapes import Circle, Path, Polyline
        from ...model.elements.structure import Group

        kind = item.get("type")
        coordinates = item.get("coordinates")
        if kind == "Feature":
            return self.feature(item)
        if kind == "FeatureCollection":
            return Group(*(self.feature(feature) for feature in item.get("features") or ()))
        if kind == "GeometryCollection":
            return Group(*(self.element(part) for part in item.get("geometries") or ()))
        if kind not in GEOMETRY_TYPES and kind != "LinearRing":
            raise ValueError(f"not a GeoJSON geometry type: {kind!r} (one of {', '.join(GEOMETRY_TYPES)}, "
                             f"{', '.join(COLLECTION_TYPES)})")
        if not coordinates:
            return Group()
        if kind == "Point":
            x, y = self.xy(coordinates)
            circle = Circle(x, y, self.radius).as_role(POINT_ROLE)
            circle.attributes[POINT_MARK] = POINT_VALUE
            return circle
        if kind in ("LineString", "LinearRing"):
            return Polyline([self.xy(position) for position in coordinates], fill="none").as_role(LINE_ROLE)
        if kind == "Polygon":
            d = " ".join("M" + " L".join(f"{x!r} {y!r}" for x, y in map(self.xy, ring)) + " Z"
                         for ring in coordinates if ring)
            return Path(d, fill_rule="evenodd").as_role(AREA_ROLE)
        single = kind.removeprefix("Multi")
        return Group(*(self.element({"type": single, "coordinates": part}) for part in coordinates))

    def feature(self, item: Mapping[str, Any]) -> Element:
        from ...model.elements.structure import Group

        if item.get("type") != "Feature":
            return self.element(item)
        geometry = item.get("geometry")
        element = self.element(geometry) if geometry else Group()
        identifier = item.get("id")
        if identifier is not None:
            try:
                element.id = str(identifier)
            except ValueError:
                element.attributes[DATA_PREFIX + ID_PROPERTY] = json.dumps(identifier)
        for key, value in (item.get("properties") or {}).items():
            element.attributes[DATA_PREFIX + str(key)] = value if isinstance(value, str) else json.dumps(value)
        label = (item.get("properties") or {}).get(LABEL_PROPERTY)
        if label is not None:
            element.label = str(label)
        return element


def draw(geometry: object, *, flip: bool = True, scale: float = 1.0, radius: float = DEFAULT_RADIUS) -> Element:
    """A geometry as SVG elements, its coordinates kept (times *scale*).

    Points become circles, line strings polylines, polygons one path per polygon (holes included, filled
    even-odd), the ``Multi`` types and collections groups. A GeoJSON Feature keeps its id as the element id
    and its properties as ``data-*`` attributes (its ``name`` also as the label). The colors are the theme's
    ``geo.area`` (polygons), ``geo.line`` (line strings) and ``geo.point`` roles, so a theme restyles the map.

    Parameters
    ----------
    geometry : object
        A shapely geometry, a geopandas object or anything with ``__geo_interface__``, or a GeoJSON mapping
        (a geometry, Feature or FeatureCollection).
    flip : bool, optional
        Negate y, so north (up in map coordinates) is up in SVG, where y points down. Defaults to True;
        False keeps y as it is (image or screen coordinates).
    scale : float, optional
        User units per coordinate unit. Defaults to 1.
    radius : float, optional
        Radius of a Point's circle, in user units. Defaults to 3.

    Returns
    -------
    Element
        One element, a ``<g>`` for the Multi types and collections.

    Raises
    ------
    TypeError
        If *geometry* is no geometry.
    ValueError
        If its ``type`` is not a GeoJSON type.

    See Also
    --------
    geometry : The other way, a document as one GeoJSON geometry.

    Notes
    -----
    ``doc.add(geom)`` and ``svg.Document.from_object(geom)`` call this with the defaults for anything with
    ``__geo_interface__``. Coordinates are kept, so a map in degrees is small: give *scale* to enlarge it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> square = {"type": "Polygon", "coordinates": [[[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]]]}
    >>> path = svg.geo.draw(square)
    >>> path.tag, path.style["fill-rule"], path.classes
    ('path', 'evenodd', ['role-geo-area'])
    >>> svg.geo.draw({"type": "Point", "coordinates": [1, 2]}, radius=5).tag
    'circle'
    """
    return _Drawer(flip, scale, radius).feature(geo_mapping(geometry))
