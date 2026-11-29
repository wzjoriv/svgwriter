"""The ``geojson`` and ``wkt`` formats: reading, writing and detection, all without shapely."""

from __future__ import annotations

import json

import pytest

import svgwriter as svg

COLLECTION = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [
        [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]],
        [[2.0, 2.0], [2.0, 4.0], [4.0, 4.0], [4.0, 2.0], [2.0, 2.0]]]},
     "properties": {"name": "Park", "visits": 3}, "id": 7},
    {"type": "Feature", "geometry": {"type": "LineString", "coordinates": [[0.0, 0.0], [5.0, 5.0]]},
     "properties": {}, "id": "road"},
]}
WKTS = [
    "POINT (1 2)",
    "MULTIPOINT (1 2, 3 4)",
    "LINESTRING (0 0, 10 5)",
    "MULTILINESTRING ((0 0, 1 1), (2 2, 3 1))",
    "POLYGON ((0 0, 10 0, 10 10, 0 10, 0 0), (2 2, 2 4, 4 4, 4 2, 2 2))",
    "MULTIPOLYGON (((0 0, 4 0, 4 4, 0 0)), ((5 5, 6 5, 6 6, 5 5)))",
    "GEOMETRYCOLLECTION (POINT (0 0), LINESTRING (1 1, 2 3))",
    "GEOMETRYCOLLECTION EMPTY",
]


def test_geojson_round_trips_features() -> None:
    doc = svg.Document.from_string(json.dumps(COLLECTION), "geojson")
    assert [element.tag for element in doc] == ["path", "polyline"]
    assert json.loads(doc.export("geojson")) == COLLECTION


def test_geojson_reads_bare_geometries_with_options() -> None:
    doc = svg.formats.reader("geojson").read(b'{"type": "Point", "coordinates": [2, 3]}', flip=False, radius=4)
    circle = doc[0]
    assert (float(circle.attributes["cy"]), float(circle.attributes["r"])) == (3, 4)


@pytest.mark.parametrize("text", WKTS)
def test_wkt_round_trips(text: str) -> None:
    assert svg.Document.from_string(text, "wkt").export("wkt") == text


def test_wkt_reads_ewkt_and_drops_z() -> None:
    doc = svg.Document.from_string("SRID=4326;LINESTRING Z (0 0 1, 3 4 1)", "wkt")
    assert doc.export("wkt") == "LINESTRING (0 0, 3 4)"
    with pytest.raises(ValueError, match="WKT"):
        svg.Document.from_string("POLYGON ((0 0, 1", "wkt")


def test_geojson_and_wkt_are_detected_and_excalidraw_is_not_stolen() -> None:
    assert svg.formats.detect(json.dumps(COLLECTION).encode()).name == "geojson"
    assert svg.formats.detect(b"  polygon ((0 0, 1 0, 1 1, 0 0))").name == "wkt"
    assert svg.formats.detect(b"POINT EMPTY").name == "wkt"
    scene = svg.export.export(svg.Document(4, 4), "excalidraw").encode()
    assert svg.formats.detect(scene).name == "excalidraw"
    assert not svg.formats.reader("wkt").recognizes(b"POINTS are nice")
    assert not svg.formats.reader("geojson").recognizes(b'{"type": "Topology"}')


def test_writers_follow_drawn_shapes() -> None:
    doc = svg.Document(20, 20)
    doc.rect(0, 0, 4, 2, id="field")
    assert doc.export("wkt", flip=False) == "POLYGON ((0 0, 4 0, 4 2, 0 2, 0 0))"
    (feature,) = json.loads(doc.export("geojson"))["features"]
    assert feature["id"] == "field" and feature["geometry"]["type"] == "Polygon"
