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
    walk = m.route([lonlat(-190, 10), lonlat(5, 190)], along=streets)
    line = _line(walk)
    for node in (1, 2, 4):
        assert _passes(line, _node(m, streets, node))
    assert not _passes(line, _node(m, streets, 3))
    np.testing.assert_allclose(line[0], _node(m, streets, 1), atol=0.01)
    np.testing.assert_allclose(line[-1], _node(m, streets, 4), atol=0.01)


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
