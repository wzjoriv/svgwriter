"""``svg.geo.Map``: projection, fit, layers, roles, routes, markers and the ``map`` converter, on synthetic data."""

from __future__ import annotations

import math
import re
import subprocess
import sys

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.library.geo._crs import local_crs, transformer
from svgwriter.library.geo._osm import feature_role, road_width
from svgwriter.library.geo._projection import _distance

from .conftest import LAT, LON, lonlat


def _points(d: str) -> np.ndarray:
    return np.array([float(value) for value in re.findall(r"-?\d+(?:\.\d+)?", str(d))]).reshape(-1, 2)


def test_local_projection_round_trips_and_keeps_distances_from_the_middle() -> None:
    crs = local_crs(LON, LAT)
    lon = np.array([LON, LON + 0.05, LON - 0.2, LON + 1.0])
    lat = np.array([LAT, LAT + 0.03, LAT - 0.1, LAT + 0.5])
    x, y = transformer("EPSG:4326", crs)(lon, lat)
    assert (x[0], y[0]) == (0.0, 0.0)
    back_lon, back_lat = transformer(crs, "EPSG:4326")(x, y)
    np.testing.assert_allclose(back_lon, lon, atol=1e-9)
    np.testing.assert_allclose(back_lat, lat, atol=1e-9)
    for index in range(1, 4):
        assert math.hypot(x[index], y[index]) == pytest.approx(_distance(LON, LAT, lon[index], lat[index]), rel=1e-9)


def test_local_projection_matches_pyproj() -> None:
    pytest.importorskip("pyproj")
    from pyproj import Transformer

    crs = local_crs(LON, LAT)
    lon, lat = np.array([LON + 0.03, LON - 0.4]), np.array([LAT - 0.02, LAT + 0.3])
    ours = transformer("EPSG:4326", crs)(lon, lat)
    theirs = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(lon, lat)
    np.testing.assert_allclose(ours, theirs, atol=1e-6)


def test_center_and_dist_fill_the_page_true_to_aspect() -> None:
    m = svg.geo.Map(center=(LON, LAT), dist=500, width=400, height=200)
    minx, miny, maxx, maxy = m.projection.extent
    assert (maxy - miny) == pytest.approx(1000)
    assert (maxx - minx) == pytest.approx(2000)
    assert m.projection.scale == pytest.approx(0.2)
    assert m.to_page((LON, LAT)) == svg.Point(200, 100)
    north, east = m.to_page(lonlat(0, 250)), m.to_page(lonlat(250, 0))
    assert north.x == pytest.approx(200) and north.y == pytest.approx(50)
    assert east.x == pytest.approx(250) and east.y == pytest.approx(100, abs=0.01)


def test_size_follows_the_region_and_padding_keeps_it_inside() -> None:
    square = svg.geo.Map(center=(LON, LAT), dist=300, width=240)
    assert square.height == pytest.approx(240)
    padded = svg.geo.Map(center=(LON, LAT), dist=300, width=240, padding=20)
    assert padded.height == pytest.approx(240)
    assert padded.to_page(lonlat(-300, 0)).x == pytest.approx(20)


def test_page_points_round_trip() -> None:
    m = svg.geo.Map(center=(LON, LAT), dist=800, width=300)
    page = m.to_page(np.array([lonlat(-120, 40), lonlat(300, -500)]))
    np.testing.assert_allclose(m.from_page(page), np.array([lonlat(-120, 40), lonlat(300, -500)]), atol=1e-9)


def test_a_map_needs_a_region() -> None:
    with pytest.raises(ValueError, match="center and dist"):
        svg.geo.Map(center=(LON, LAT))
    with pytest.raises(ValueError, match="no region"):
        _ = svg.geo.Map().projection
    with pytest.raises(TypeError, match="geographic data"):
        svg.geo.Map(center=(LON, LAT), dist=10).add_layer(42)


@pytest.mark.parametrize(("tags", "kind", "role"), [
    ({"building": "yes"}, "area", "map.building"),
    ({"building:part": "yes"}, "area", "map.building"),
    ({"highway": "motorway"}, "line", "map.road.major"),
    ({"highway": ["tertiary", "residential"]}, "line", "map.road.secondary"),
    ({"highway": "footway"}, "line", "map.road.path"),
    ({"highway": "unknown_kind"}, "line", "map.road.minor"),
    ({"railway": "tram"}, "line", "map.railway"),
    ({"waterway": "river"}, "line", "map.waterway"),
    ({"natural": "water"}, "area", "map.water"),
    ({"landuse": "reservoir"}, "area", "map.water"),
    ({"natural": "wood"}, "area", "map.forest"),
    ({"leisure": "park"}, "area", "map.park"),
    ({"natural": "beach"}, "area", "map.sand"),
    ({"landuse": "industrial"}, "area", "map.landuse"),
    ({"name": "x"}, "area", "geo.area"),
    ({"natural": float("nan")}, "line", "geo.line"),
    ({}, "point", "geo.point"),
])
def test_tags_give_roles(tags: dict, kind: str, role: str) -> None:
    assert feature_role(tags, kind) == role


def test_road_widths_read_the_width_tag_or_the_class() -> None:
    assert road_width("primary") == 14.0
    assert road_width("residential", "9 m") == 9.0
    assert road_width("residential", ["6", "7"]) == 6.0
    assert road_width("residential", float("nan")) == 7.0
    assert road_width("nonsense") == 4.0


def test_street_graph_draws_each_road_once_at_its_real_width(streets) -> None:
    m = svg.geo.Map(streets, center=(LON, LAT), dist=250, width=500)
    roads = m.layers["Roads"]
    assert [element.label for element in roads] == [
        "minor roads, casing", "minor roads, casing", "major roads, casing",
        "path roads", "minor roads", "minor roads", "major roads"]
    major = next(element for element in roads if element.label == "major roads")
    assert len(_points(str(major.get("d")))) == 4
    assert float(major.style["stroke-width"]) == pytest.approx(14.0, abs=0.25)
    assert major.classes == ["role-map-road-major"]
    minor = [element for element in roads if element.label == "minor roads"]
    widths = sorted(float(element.style["stroke-width"]) for element in minor)
    assert widths == pytest.approx([4.5, 9.0], abs=0.25)


def test_roads_are_never_thinner_than_their_theme_width(streets) -> None:
    m = svg.geo.Map(streets, center=(LON, LAT), dist=20000, width=200)
    major = next(element for element in m.layers["Roads"] if element.label == "major roads")
    assert float(major.style["stroke-width"]) == pytest.approx(3.0)


def test_geodataframes_with_a_crs_become_maps(buildings) -> None:
    doc = svg.Document(300, 300)
    m = doc.add(buildings)
    assert isinstance(m, svg.geo.Map) and m.label == "Map"
    assert list(m.layers) == ["Background", "Buildings", "Furniture"]
    church = next(element for element in m.layers["Buildings"] if element.label == "St. Mary")
    assert church.classes == ["role-map-building"]
    assert church.get("data-building") == "church" and church.get("data-height") is None
    assert "OpenStreetMap" in (m.attribution or "")


def test_plain_geometries_keep_their_coordinates() -> None:
    shapely_geometry = pytest.importorskip("shapely.geometry")
    doc = svg.Document(10, 10)
    assert doc.add(shapely_geometry.Point(1, 2)).tag == "circle"
    reader = svg.registry.converter.reader(shapely_geometry.Point(1, 2))
    assert reader is not None and reader.name == "shapely"


def test_street_graphs_become_maps_not_graph_drawings(streets) -> None:
    reader = svg.registry.converter.reader(streets)
    assert reader is not None and reader.name == "map"
    doc = svg.Document.from_object(streets)
    assert isinstance(doc.root.children[-1], svg.geo.Map)


def test_layers_stack_in_map_order_whatever_the_order_added(streets, buildings, nature) -> None:
    m = svg.geo.Map(buildings, center=(LON, LAT), dist=250)
    m.add(streets)
    m.add(nature)
    assert list(m.layers) == ["Background", "Land use, Water", "Roads", "Buildings", "Furniture"]
    water = m.layers["Land use, Water"]
    assert [element.classes[0] for element in water] == ["role-map-park", "role-map-water", "role-map-waterway"]


def test_add_layer_takes_a_label_a_role_and_a_crs() -> None:
    pyproj = pytest.importorskip("pyproj")
    utm = pyproj.CRS("EPSG:32633")
    to_utm = pyproj.Transformer.from_crs("EPSG:4326", utm, always_xy=True)
    x, y = to_utm.transform(LON, LAT)
    m = svg.geo.Map(center=(LON, LAT), dist=100, width=200)
    layer = m.add_layer({"type": "Point", "coordinates": [x, y]}, crs="EPSG:32633", label="Survey", role="map.marker")
    dot = layer[0]
    assert layer.label == "Survey" and dot.classes == ["role-map-marker"]
    assert (dot.cx, dot.cy) == (pytest.approx(100, abs=0.01), pytest.approx(100, abs=0.01))


def test_a_projected_dataframe_sets_the_map_crs(buildings) -> None:
    pytest.importorskip("pyproj")
    projected = buildings.to_crs("EPSG:32633")
    m = svg.geo.Map(projected, width=300)
    assert m.crs == "EPSG:32633"
    minx, miny, maxx, maxy = projected.total_bounds
    assert m.projection.extent[0] == pytest.approx(minx) and m.projection.extent[3] == pytest.approx(maxy)


def test_routes_and_markers_sit_at_their_places() -> None:
    m = svg.geo.Map(center=(LON, LAT), dist=500, width=200)
    waypoints = [lonlat(-400, -300), lonlat(0, 0), lonlat(250, 100)]
    route = m.route(waypoints, label="Walk")
    halo, line = route
    expected = m.to_page(np.array(waypoints))
    np.testing.assert_allclose(np.asarray(line.points, dtype=float), np.round(expected, 2))
    assert halo.classes == ["role-map-route-halo"] and route.label == "Walk"
    start = m.marker(lonlat(-400, -300), "Start")
    assert start[0].center == pytest.approx(svg.Point(*expected[0]), abs=0.01)
    assert start[1].bbox.left > start[0].bbox.right
    assert list(m.layers)[-2:] == ["Routes", "Markers"]


def test_a_route_takes_a_line_geometry() -> None:
    line = {"type": "LineString", "coordinates": [lonlat(-100, 0), lonlat(100, 0)]}
    m = svg.geo.Map(center=(LON, LAT), dist=200, width=200)
    points = np.asarray(m.route(line, halo=False)[0].points, dtype=float)
    np.testing.assert_allclose(points, [[50, 100], [150, 100]], atol=0.01)


def test_credits_follow_the_data(streets) -> None:
    plain = svg.geo.Map({"type": "Point", "coordinates": [LON, LAT]}, center=(LON, LAT), dist=50)
    assert plain.attribution is None
    plain.attribution = "Survey 2026"
    assert plain.attribution == "Survey 2026"
    osm = svg.geo.Map(streets, attribution="Heights: own survey")
    assert osm.attribution == "\u00a9 OpenStreetMap contributors \u00b7 Heights: own survey"
    credit = osm.layers["Furniture"][-1]
    assert credit.bbox.right <= osm.width and credit.bbox.bottom <= osm.height
    osm.attribution = False
    assert osm.attribution is None and len(osm.layers["Furniture"]) == 0


def test_the_scale_bar_is_as_long_as_its_distance() -> None:
    m = svg.geo.Map(center=(LON, LAT), dist=1000, width=400)
    bar = m.scale_bar()
    assert (bar.distance, bar.unit) == (500.0, "m")
    assert bar.size == pytest.approx(500 * m.projection.scale, rel=1e-6)
    mile = m.scale_bar(length=1609.344, units="imperial", at="top_left")
    assert (mile.distance, mile.unit) == (1.0, "mi")
    assert mile.size == pytest.approx(1609.344 * m.projection.scale, rel=1e-6)
    bbox = mile.bbox
    assert bbox is not None and bbox.left == pytest.approx(svg.Theme.current().dimension("map.margin"))


def test_nice_distances() -> None:
    assert svg.geo.nice_distance(730) == (500.0, "m", 500.0)
    assert svg.geo.nice_distance(2600) == (2.5, "km", 2500.0)
    assert svg.geo.nice_distance(1000) == (1.0, "km", 1000.0)
    assert svg.geo.nice_distance(800, "imperial")[:2] == (2500.0, "ft")
    with pytest.raises(ValueError):
        svg.geo.nice_distance(0)


def test_the_north_arrow_turns_with_the_projection() -> None:
    pytest.importorskip("pyproj")
    assert svg.geo.Map(center=(LON, LAT), dist=1000).north_arrow().angle == 0.0
    turned = svg.geo.Map(center=(LON, LAT), dist=1000, crs="EPSG:32631").north_arrow()
    assert 3 < abs(turned.angle) < 10


def test_the_legend_lists_what_the_map_draws(streets, nature) -> None:
    m = svg.geo.Map(nature, streets, center=(LON, LAT), dist=250)
    m.route([lonlat(-100, 0), lonlat(100, 0)], label="Walk")
    legend = m.legend(names={"map.road.path": None, "map.park": "Green"})
    names = [text.text_content for text in legend.parts.names]
    assert names == ["Water", "River", "Green", "Main road", "Street", "Walk"]
    bbox = legend.bbox
    assert bbox is not None and bbox.left == pytest.approx(svg.Theme.current().dimension("map.margin"))


def test_maps_export_their_layers(streets, buildings, tmp_path) -> None:
    m = svg.geo.Map(streets, buildings, width=200)
    doc = svg.Document.from_object(m)
    text = doc.to_string()
    for name in ("Map", "Roads", "Buildings", "Background"):
        assert f'inkscape:label="{name}"' in text
    doc.save(tmp_path / "map.pdf")
    assert b"/OCG" in (tmp_path / "map.pdf").read_bytes()
    doc.save(tmp_path / "map.svg")
    assert {"Map", "Roads", "Buildings"} <= set(svg.Document.open(tmp_path / "map.svg").layers)


@pytest.mark.parametrize("role", ["map.background", "map.water", "map.park", "map.building"])
def test_dark_themes_draw_dark_maps(role: str) -> None:
    light = svg.themes.get("default")
    assert _brightness(light.dark, role) < 1.5 < _brightness(light, role)


def test_importing_geo_loads_no_map_libraries() -> None:
    code = ("import sys, svgwriter; import svgwriter.library.geo; svgwriter.geo.Map(center=(14, 51), dist=10); "
            "print([name for name in ('osmnx', 'geopandas', 'pyproj', 'shapely', 'contourpy', 'pandas') "
            "if name in sys.modules])")
    found = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert found == "[]"


def _brightness(theme: svg.Theme, role: str) -> float:
    fill = theme.style(role)["fill"]
    assert isinstance(fill, svg.Color)
    return sum(fill.rgb)
