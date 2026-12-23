"""``svg.geo`` and the shapely converter: geometries drawn as elements and drawings as geometries."""

from __future__ import annotations

import sys

import pytest

import svgwriter as svg

shapely_geometry = pytest.importorskip("shapely.geometry")
Point = shapely_geometry.Point
MultiPoint = shapely_geometry.MultiPoint
LineString = shapely_geometry.LineString
LinearRing = shapely_geometry.LinearRing
MultiLineString = shapely_geometry.MultiLineString
Polygon = shapely_geometry.Polygon
MultiPolygon = shapely_geometry.MultiPolygon
GeometryCollection = shapely_geometry.GeometryCollection

DONUT = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)], [[(2, 2), (4, 2), (4, 4), (2, 4)]])
GEOMETRIES = {
    "point": Point(1, 2),
    "multipoint": MultiPoint([(0, 0), (3, 4)]),
    "linestring": LineString([(0, 0), (5, 5), (7, 2)]),
    "linearring": LinearRing([(0, 0), (1, 0), (1, 1)]),
    "multilinestring": MultiLineString([[(0, 0), (1, 1)], [(2, 2), (3, 1)]]),
    "polygon": DONUT,
    "multipolygon": MultiPolygon([DONUT, Polygon([(20, 0), (25, 0), (25, 5)])]),
    "collection": GeometryCollection([Point(0, 0), LineString([(1, 1), (2, 3)])]),
}
TAGS = {"point": "circle", "linestring": "polyline", "linearring": "polyline", "polygon": "path"}


@pytest.mark.parametrize("name", GEOMETRIES)
@pytest.mark.parametrize("flip", [True, False])
def test_every_geometry_type_round_trips(name: str, flip: bool) -> None:
    geometry = GEOMETRIES[name]
    element = svg.geo.draw(geometry, flip=flip)
    assert element.tag == TAGS.get(name, "g")
    doc = svg.Document.from_object(element)
    assert doc.to_object("shapely", flip=flip).equals(geometry)


def test_add_and_from_object_draw_geometries() -> None:
    doc = svg.Document(20, 20)
    assert doc.add(LineString([(0, 0), (4, 4)])).tag == "polyline"
    assert svg.Document.from_object(DONUT).to_object("shapely").equals(DONUT)
    assert svg.geo.is_geometry(DONUT) and not svg.geo.is_geometry(DONUT.__geo_interface__)


def test_a_polygon_with_a_hole_is_one_even_odd_path() -> None:
    path = svg.geo.draw(DONUT)
    assert path.style["fill-rule"] == "evenodd"
    assert str(path.attributes["d"]).count("M") == 2
    out = svg.Document.from_object(path).to_object("shapely")
    assert len(out.interiors) == 1 and out.area == pytest.approx(96)


def test_flip_puts_north_up() -> None:
    circle = svg.geo.draw(Point(3, 5))
    assert (float(circle.attributes["cx"]), float(circle.attributes["cy"])) == (3, -5)
    kept = svg.geo.draw(Point(3, 5), flip=False, scale=2, radius=1)
    assert (float(kept.attributes["cy"]), float(kept.attributes["r"])) == (10, 1)


def test_coordinates_keep_double_precision() -> None:
    point = Point(-73.98765432, 40.123456789)
    assert svg.Document.from_object(point).to_object("shapely").equals(point)


def test_shapes_out_apply_transforms_and_flatten_curves() -> None:
    doc = svg.Document(100, 100)
    doc.circle(50, 50, 20, fill="red")
    doc.rect(0, 0, 10, 10, fill="none", stroke="black").translate(80, 0)
    out = doc.to_object("shapely", flip=False, tolerance=0.01)
    assert out.geom_type == "GeometryCollection"
    disc, outline = out.geoms
    assert disc.geom_type == "Polygon" and disc.area == pytest.approx(3.14159 * 400, rel=1e-3)
    assert outline.geom_type == "LineString" and outline.bounds == (80, 0, 90, 10)


def test_geojson_geometry_without_shapely() -> None:
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 4, 2)
    ring = svg.geo.geometry(doc)["coordinates"][0]
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:], strict=False)) / 2
    assert area == 8  # counter-clockwise exterior
    assert svg.geo.geometry(svg.Document(4, 4)) == {"type": "GeometryCollection", "geometries": []}


def test_features_keep_ids_and_properties() -> None:
    feature = {"type": "Feature", "id": 7, "properties": {"name": "Park", "area": 2.5},
               "geometry": {"type": "Point", "coordinates": [1, 1]}}
    element = svg.geo.draw(feature)
    assert element.label == "Park" and element.attributes["data-area"] == "2.5"
    doc = svg.Document(10, 10)
    doc.add(element)
    (out,) = svg.geo.features(doc)["features"]
    assert out["id"] == 7 and out["properties"] == {"name": "Park", "area": 2.5}


def test_a_document_sized_to_its_content_keeps_coordinates() -> None:
    doc = svg.Document()  # no size: the page is fitted to the content when it is drawn
    doc.add(svg.geo.draw({"type": "Point", "coordinates": [2.0, 3.5]}, scale=60))
    (out,) = svg.geo.features(doc, scale=60)["features"]
    assert out["geometry"] == {"type": "Point", "coordinates": [2.0, 3.5]}
    assert doc.auto_size


def test_unknown_types_and_objects_are_rejected() -> None:
    with pytest.raises(ValueError, match="GeoJSON"):
        svg.geo.draw({"type": "Circle"})
    with pytest.raises(TypeError, match="__geo_interface__"):
        svg.geo.draw(42)


def test_shapely_out_names_the_extra_when_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "shapely.geometry", None)
    with pytest.raises(ImportError, match=r"pysvgwriter\[geo\]"):
        svg.Document(4, 4).to_object("shapely")


@pytest.mark.parametrize("family", svg.themes.list())
@pytest.mark.parametrize("side", ["light", "dark"])
def test_geometries_take_their_colors_from_the_theme_roles(family, side):
    theme = svg.themes.get(family).side(side)
    collection = {"type": "GeometryCollection", "geometries": [
        {"type": "Polygon", "coordinates": [[[0, 0], [4, 0], [4, 4], [0, 0]]]},
        {"type": "LineString", "coordinates": [[0, 0], [5, 5]]}, {"type": "Point", "coordinates": [1, 1]}]}
    with theme:
        drawn = svg.geo.draw(collection)
        doc = svg.Document(10, 10)
        doc.add(drawn)
        out = doc.to_string()
    assert [child.classes[-1] for child in drawn] == ["role-geo-area", "role-geo-line", "role-geo-point"]
    area = theme.style("geo.area")
    assert f".role-geo-area {{ fill:{area['fill'].hex}" in out or area["fill"].hex in out
    assert theme.style("geo.line")["fill"] == "none" and "fill" in theme.style("geo.point")
