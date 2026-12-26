"""``Map.route``: straight routes, routes along a street graph (snapping, shortest by length, edge geometry,
unreachable waypoints) and the waypoint checks, on the synthetic town."""

from __future__ import annotations

import numpy as np
import pytest

import vecscript as vs

from .conftest import LAT, LON, lonlat


def test_a_straight_route_joins_the_waypoints() -> None:
    m = vs.geo.Map(center=(LON, LAT), dist=500, width=200)
    waypoints = [lonlat(-400, -300), lonlat(0, 0), lonlat(250, 100)]
    np.testing.assert_allclose(_line(m.route(waypoints)), np.round(m.to_page(np.array(waypoints)), 2))


def test_a_route_along_the_streets_passes_through_the_path_nodes(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    line = _line(m.route([lonlat(-190, 10), lonlat(5, 120)], along=streets))
    assert _passes(line, _node(m, streets, 2))
    for node in (1, 3, 4):
        assert not _passes(line, _node(m, streets, node))


def test_a_route_reaches_each_waypoint_by_the_nearest_street_point(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    start, end = lonlat(-100, 20), lonlat(15, 100)
    line = _line(m.route([start, end], along=streets))
    np.testing.assert_allclose(line[0], m.to_page(start), atol=0.01)
    np.testing.assert_allclose(line[1], m.to_page(lonlat(-100, 0)), atol=0.01)
    np.testing.assert_allclose(line[-2], m.to_page(lonlat(0, 100)), atol=0.01)
    np.testing.assert_allclose(line[-1], m.to_page(end), atol=0.01)


def test_a_waypoint_on_the_street_needs_no_spur(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    line = _line(m.route([lonlat(-100, 0), lonlat(100, 0)], along=streets))
    np.testing.assert_allclose(line, m.to_page(np.array([lonlat(-100, 0), lonlat(0, 0), lonlat(100, 0)])),
                               atol=0.01)


def test_a_middle_waypoint_is_reached_out_and_back(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    middle = lonlat(100, -10)
    line = _line(m.route([lonlat(-100, 0), middle, lonlat(-50, 0)], along=streets))
    assert _passes(line, np.asarray(m.to_page(middle), dtype=float))
    np.testing.assert_allclose(line[-1], m.to_page(lonlat(-50, 0)), atol=0.01)


def test_two_waypoints_on_one_street_join_along_it(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    line = _line(m.route([lonlat(-150, 0), lonlat(-50, 0)], along=streets))
    np.testing.assert_allclose(line, m.to_page(np.array([lonlat(-150, 0), lonlat(-50, 0)])), atol=0.01)


def test_a_split_one_way_street_keeps_its_direction(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    on_service = lonlat(100, 100)
    line = _line(m.route([lonlat(150, 0), on_service], along=streets))
    assert _passes(line, _node(m, streets, 4))
    np.testing.assert_allclose(line[-1], m.to_page(on_service), atol=0.01)
    back = _line(m.route([on_service, lonlat(-5, 190)], along=streets))
    for node in (3, 2):
        assert _passes(back, _node(m, streets, node))


def test_along_true_follows_the_graph_the_map_drew(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    assert _passes(_line(m.route([lonlat(-200, 0), lonlat(0, 200)], along=True)), _node(m, streets, 2))
    with pytest.raises(ValueError, match="drawn none"):
        vs.geo.Map(center=(LON, LAT), dist=300).route([lonlat(0, 0), lonlat(10, 10)], along=True)


def test_the_route_is_the_shortest_by_length(streets) -> None:
    for u, v in ((2, 3), (3, 2)):
        streets[u][v][0]["length"] = 5000.0
    m = vs.geo.Map(streets, width=300)
    line = _line(m.route([lonlat(0, 0), lonlat(200, 0)], along=streets))
    assert _passes(line, _node(m, streets, 4))


def test_edge_geometry_keeps_curved_streets_curved(streets) -> None:
    from shapely.geometry import LineString

    bend = [lonlat(0, 200), lonlat(150, 150), lonlat(200, 0)]
    streets[4][3][0]["geometry"] = LineString(bend)
    m = vs.geo.Map(streets, width=300)
    line = _line(m.route([lonlat(0, 200), lonlat(200, 0)], along=streets))
    assert _passes(line, np.asarray(m.to_page(bend[1]), dtype=float))
    assert len(line) == 3


def test_geometry_drawn_against_its_direction_is_turned(streets) -> None:
    from shapely.geometry import LineString

    streets[2][3][0]["geometry"] = LineString([lonlat(200, 0), lonlat(100, 30), lonlat(0, 0)])
    m = vs.geo.Map(streets, width=300)
    line = _line(m.route([lonlat(0, 0), lonlat(200, 0)], along=streets))
    np.testing.assert_allclose(line[0], _node(m, streets, 2), atol=0.01)
    np.testing.assert_allclose(line[-1], _node(m, streets, 3), atol=0.01)


def test_an_unreachable_waypoint_is_named(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    with pytest.raises(ValueError, match=r"waypoint 0 .* waypoint 1"):
        m.route([lonlat(0, -200), lonlat(-200, 0)], along=streets)


def test_along_takes_only_a_street_graph() -> None:
    m = vs.geo.Map(center=(LON, LAT), dist=300)
    with pytest.raises(TypeError, match="street graph"):
        m.route([lonlat(0, 0), lonlat(10, 10)], along="streets")


def test_waypoints_need_two_different_points_and_repeats_count_once() -> None:
    m = vs.geo.Map(center=(LON, LAT), dist=300, width=200)
    with pytest.raises(ValueError, match="two different"):
        m.route([lonlat(0, 0)])
    with pytest.raises(ValueError, match="two different"):
        m.route([lonlat(0, 0), lonlat(0, 0)])
    assert len(_line(m.route([lonlat(0, 0), lonlat(0, 0), lonlat(100, 0)]))) == 2


def test_a_line_geometry_keeps_its_own_crs_and_must_be_one_line() -> None:
    gpd = pytest.importorskip("geopandas")
    pytest.importorskip("pyproj")
    from shapely.geometry import LineString, MultiLineString

    m = vs.geo.Map(center=(LON, LAT), dist=300, width=200)
    lonlat_line = gpd.GeoSeries([LineString([lonlat(-100, 0), lonlat(100, 0)])], crs="EPSG:4326")
    projected = lonlat_line.to_crs("EPSG:32632")
    np.testing.assert_allclose(_line(m.route(projected)), _line(m.route(lonlat_line)), atol=0.05)
    apart = MultiLineString([[lonlat(-100, 0), lonlat(0, 0)], [lonlat(0, 50), lonlat(100, 50)]])
    with pytest.raises(ValueError, match="one line"):
        m.route(apart)


def test_a_shared_label_shows_once_in_the_legend(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    m.route([lonlat(-200, 0), lonlat(0, 0)], label="Walk")
    m.route([lonlat(0, 0), lonlat(200, 0)], label="Walk", halo=False)
    names = [text.text_content for text in m.legend().parts.names]
    assert names.count("Walk") == 1


def _line(route: vs.Group) -> np.ndarray:
    return np.asarray(route[-1].points, dtype=float)


def _node(m: vs.geo.Map, graph, node) -> np.ndarray:
    return np.asarray(m.to_page((graph.nodes[node]["x"], graph.nodes[node]["y"])), dtype=float)


def _passes(line: np.ndarray, point: np.ndarray) -> bool:
    return bool(np.min(np.hypot(*(line - point).T)) < 0.01)


def test_the_legend_keeps_clear_of_markers(streets) -> None:
    m = vs.geo.Map(streets, width=300)
    m.route([lonlat(-200, 0), lonlat(0, 0)], label="Walk")
    top_left = m.from_page((20, 20))
    m.marker((float(top_left[0]), float(top_left[1])), "Here")
    legend = m.legend()
    assert legend.bbox.y > m.height / 2 and legend.bbox.x < m.width / 2
    assert m.legend(at="top_right").bbox.x > m.width / 2


@pytest.mark.parametrize(("piece", "default", "taken"), [
    ("scale_bar", "bottom_left", "bottom_right"), ("north_arrow", "top_right", "top_left")])
def test_furniture_takes_a_free_corner(streets, piece: str, default: str, taken: str) -> None:
    def corner(element) -> tuple[str, str]:
        box = element.bbox
        return ("top" if box.y < m.height / 2 else "bottom", "left" if box.x < m.width / 2 else "right")

    m = vs.geo.Map(streets, width=300)
    assert "_".join(corner(getattr(m, piece)())) == default
    assert "_".join(corner(getattr(m, piece)())) == taken
    assert "_".join(corner(getattr(m, piece)(at=default))) == default


@pytest.mark.parametrize(("piece", "point", "expected"), [
    ("scale_bar", (20, -20), "right"), ("north_arrow", (-20, 20), "left")])
def test_furniture_keeps_clear_of_markers(streets, piece: str, point: tuple[int, int], expected: str) -> None:
    m = vs.geo.Map(streets, width=300)
    page = (point[0] % m.width, point[1] % m.height)
    lon, lat = m.from_page(page)
    m.marker((float(lon), float(lat)), "Here")
    box = getattr(m, piece)().bbox
    assert (box.x > m.width / 2) == (expected == "right")
