"""``Map.contours``, ``Map.hillshade`` and ``svg.geo.place`` (with a stand-in osmnx, no network)."""

from __future__ import annotations

import re
import sys
import types

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.library.geo._terrain import Grid, contour_levels, shade

from .conftest import LAT, LON, lonlat

WEST, SOUTH = lonlat(-500, -500)
EAST, NORTH = lonlat(500, 500)
BOUNDS = (WEST, SOUTH, EAST, NORTH)


def _ramp(columns: int = 41, rows: int = 41) -> np.ndarray:
    """Heights rising 100 m from the west edge to the east edge, row 0 north."""
    return np.tile(np.linspace(0.0, 100.0, columns), (rows, 1))


def test_contour_levels_are_round() -> None:
    levels, step = contour_levels(np.array([[3.0, 97.0]]), 10)
    assert step == 10.0 and levels.tolist() == [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0]
    assert contour_levels(np.array([[0.0, 1.0]]), [0.5, 0.25])[0].tolist() == [0.25, 0.5]
    with pytest.raises(ValueError):
        contour_levels(np.array([[np.nan, np.nan]]), 5)


def test_contours_run_where_the_heights_are() -> None:
    pytest.importorskip("contourpy")
    m = svg.geo.Map(bounds=BOUNDS, width=200)
    layer = m.contours(_ramp(), BOUNDS, levels=[25, 50, 75], major=2)
    paths = [element for element in layer if element.tag == "path"]
    assert [path.label for path in paths] == ["25 m", "50 m", "75 m"]
    for path, east in zip(paths, (-250, 0, 250), strict=True):
        xs = [float(x) for x in re.findall(r"[ML](-?[\d.]+)", str(path.get("d")))]
        assert np.allclose(xs, m.to_page(lonlat(east, 0)).x, atol=0.6)
    assert [path.classes[0] for path in paths] == ["role-map-contour"] * 3


def test_major_contours_are_labelled_along_the_line() -> None:
    pytest.importorskip("contourpy")
    m = svg.geo.Map(bounds=BOUNDS, width=200)
    layer = m.contours(_ramp(), BOUNDS, levels=10, major=5)
    labels = [element for element in layer if element.tag == "text"]
    majors = [element for element in layer if "role-map-contour-major" in element.classes]
    assert [label.text_content for label in labels] == ["50 m"]
    assert len(majors) >= 1
    matrix = labels[0].matrix
    assert abs(np.degrees(np.arctan2(matrix.b, matrix.a))) == pytest.approx(90, abs=1)
    assert "map.contour" in m._roles


def test_contours_read_rows_from_the_south_with_origin_lower() -> None:
    pytest.importorskip("contourpy")
    rising_north = np.tile(np.linspace(0.0, 100.0, 21)[:, None], (1, 21))
    m = svg.geo.Map(bounds=BOUNDS, width=200)
    path = m.contours(rising_north, BOUNDS, levels=[75], origin="lower", labels=False)[0]
    ys = [float(y) for y in re.findall(r"[ML]-?[\d.]+ (-?[\d.]+)", str(path.get("d")))]
    assert np.allclose(ys, m.to_page(lonlat(0, 250)).y, atol=0.6)


def test_shading_faces_the_light() -> None:
    ramp = _ramp()
    from_west = shade(ramp, (25.0, 25.0), azimuth=270, altitude=45, exaggeration=1)
    from_east = shade(ramp, (25.0, 25.0), azimuth=90, altitude=45, exaggeration=1)
    assert from_west.mean() > np.sin(np.radians(45)) > from_east.mean()
    flat = shade(np.zeros((5, 5)), (1.0, 1.0), 315, 30, 1)
    np.testing.assert_allclose(flat, np.sin(np.radians(30)))


def test_hillshade_is_a_map_sized_image_clear_on_flat_ground() -> None:
    m = svg.geo.Map(bounds=BOUNDS, width=120)
    flat = m.hillshade(np.full((10, 10), 50.0), BOUNDS)
    assert (flat.width, flat.height) == (pytest.approx(m.width), pytest.approx(m.height))
    pixels = flat.pixels
    assert pixels is not None and np.allclose(pixels.alpha, 0.0)
    assert list(m.layers)[1] == "Relief"
    lit = m.hillshade(_ramp(), BOUNDS, azimuth=270, strength=1.0).to_array()
    shadowed = m.hillshade(_ramp(), BOUNDS, azimuth=90, strength=1.0)
    assert lit[..., :3].mean() > 0.9 and shadowed.to_array()[..., :3].mean() < 0.1
    pixels = shadowed.pixels
    assert pixels is not None and float(np.mean(pixels.alpha)) > 0.05


def test_grids_check_their_shape_and_bounds() -> None:
    with pytest.raises(ValueError, match="2D"):
        Grid(np.zeros(4), BOUNDS, "upper")
    with pytest.raises(ValueError, match="area"):
        Grid(np.zeros((3, 3)), (1, 1, 1, 2), "upper")
    with pytest.raises(ValueError, match="origin"):
        Grid(np.zeros((3, 3)), BOUNDS, "middle")  # type: ignore[arg-type]
    grid = Grid(np.array([[0.0, 10.0], [20.0, 30.0]]), (0, 0, 1, 1), "upper")
    assert grid.sample(np.array([0.5, 2.0]), np.array([0.5, 0.5])).tolist()[0] == 15.0
    assert np.isnan(grid.sample(np.array([2.0]), np.array([0.5]))[0])


@pytest.fixture
def fake_osmnx(monkeypatch, streets, buildings, nature):
    """A stand-in osmnx module serving the synthetic town, recording each request."""
    calls: list[tuple] = []
    module = types.ModuleType("osmnx")

    def geocode(query):
        calls.append(("geocode", query))
        return LAT, LON

    def graph_from_point(point, dist, network_type, retain_all, truncate_by_edge):
        calls.append(("graph", point, dist, network_type))
        return streets

    def features_from_point(point, tags, dist):
        calls.append(("features", tuple(sorted(tags)), dist))
        if "building" in tags:
            return buildings
        if "waterway" not in tags:
            return nature[nature["leisure"].notna()]
        return nature[nature["leisure"].isna()]

    module.__dict__.update(geocode=geocode, graph_from_point=graph_from_point, features_from_point=features_from_point)
    monkeypatch.setitem(sys.modules, "osmnx", module)
    return calls


def test_place_fetches_each_layer_and_credits_osm(fake_osmnx) -> None:
    town = svg.geo.place("Heidelberg, Germany", dist=300, width=300)
    assert fake_osmnx[0] == ("geocode", "Heidelberg, Germany")
    assert ("graph", (LAT, LON), 300, "all") in fake_osmnx
    assert list(town.layers) == ["Background", "Land use", "Water", "Roads", "Buildings", "Furniture"]
    assert town.to_page((LON, LAT)) == svg.Point(150, 150)
    assert "OpenStreetMap" in (town.attribution or "")


def test_place_takes_a_point_and_chosen_layers(fake_osmnx) -> None:
    town = svg.geo.place((LON, LAT), dist=200, layers=["streets"], network="walk")
    assert fake_osmnx == [("graph", (LAT, LON), 200, "walk")]
    assert list(town.layers) == ["Background", "Roads", "Furniture"]
    with pytest.raises(ValueError, match="dist"):
        svg.geo.place((LON, LAT))
    with pytest.raises(ValueError, match="unknown place layer"):
        svg.geo.place("x", dist=1, layers=["rivers"])  # type: ignore[list-item]


def test_place_says_how_to_install_osmnx(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "osmnx", None)
    with pytest.raises(ImportError, match=r"pysvgwriter\[geo\]"):
        svg.geo.place("Heidelberg, Germany", dist=100)
