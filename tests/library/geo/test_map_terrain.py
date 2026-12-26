"""``Map.contours`` and ``Map.hillshade`` on a synthetic elevation grid."""

from __future__ import annotations

import re

import numpy as np
import pytest

import vecscript as vs
from vecscript.library.geo._terrain import Grid, contour_levels, shade

from .conftest import lonlat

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
    m = vs.geo.Map(bounds=BOUNDS, width=200)
    layer = m.contours(_ramp(), BOUNDS, levels=[25, 50, 75], major=2)
    paths = [element for element in layer if element.tag == "path"]
    assert [path.label for path in paths] == ["25 m", "50 m", "75 m"]
    for path, east in zip(paths, (-250, 0, 250), strict=True):
        xs = [float(x) for x in re.findall(r"[ML](-?[\d.]+)", str(path.get("d")))]
        assert np.allclose(xs, m.to_page(lonlat(east, 0)).x, atol=0.6)
    assert [path.classes[0] for path in paths] == ["role-map-contour"] * 3


def test_major_contours_are_labelled_along_the_line() -> None:
    pytest.importorskip("contourpy")
    m = vs.geo.Map(bounds=BOUNDS, width=200)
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
    m = vs.geo.Map(bounds=BOUNDS, width=200)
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
    m = vs.geo.Map(bounds=BOUNDS, width=120)
    flat = m.hillshade(np.full((10, 10), 50.0), BOUNDS)
    assert all((image.width, image.height) == (pytest.approx(m.width), pytest.approx(m.height)) for image in flat)
    assert np.allclose(_alpha(flat, 0), 0.0) and np.allclose(_alpha(flat, 1), 0.0)
    assert list(m.layers)[1] == "Relief"
    lit = m.hillshade(_ramp(), BOUNDS, azimuth=270, strength=1.0)
    shadowed = m.hillshade(_ramp(), BOUNDS, azimuth=90, strength=1.0)
    assert _alpha(lit, 1).mean() > 0.05 and np.allclose(_alpha(lit, 0), 0.0)
    assert _alpha(shadowed, 0).mean() > 0.05 and np.allclose(_alpha(shadowed, 1), 0.0)
    assert [float(image.to_array()[..., :3].mean()) for image in shadowed] == [0.0, 1.0]


def _alpha(shading: vs.Group, index: int) -> np.ndarray:
    pixels = shading[index].pixels
    assert pixels is not None
    return np.asarray(pixels.alpha, dtype=float)


@pytest.mark.parametrize("azimuth", [90.0, 270.0])
def test_hillshade_darkens_dark_themes_and_barely_lightens_them(azimuth: float) -> None:
    def gray(dark: bool, shaded: bool) -> float:
        theme = vs.themes.get("default")
        m = vs.geo.Map(bounds=BOUNDS, width=60)
        if shaded:
            m.hillshade(_ramp(), BOUNDS, azimuth=azimuth, exaggeration=3)
        doc = vs.Document.from_object(m)
        doc.theme = theme.dark if dark else theme
        return float(np.asarray(doc.to_image().to_array(), dtype=float)[..., :3].mean())

    change = gray(True, True) - gray(True, False)
    if azimuth == 90.0:
        assert change < 0
    else:
        assert 0 <= change < 0.1 * (1.0 - gray(True, False))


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
