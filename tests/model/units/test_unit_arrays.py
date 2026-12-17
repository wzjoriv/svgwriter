"""Unit factories over arrays: lengths as user-unit arrays, angles as degree arrays."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.errors import RelativeLengthError
from svgwriter.model.units import Angle, Length

LENGTHS = [svg.px, svg.pt, svg.units.pc, svg.mm, svg.cm, svg.inch, svg.units.q, svg.units.m, svg.units.ft, svg.units.mi]
ANGLES = [svg.deg, svg.rad, svg.units.grad, svg.turn]


@pytest.mark.parametrize("unit", LENGTHS, ids=str)
@pytest.mark.parametrize("values", [[1.0, 2.5], (1.0, 2.5), np.array([1.0, 2.5]), np.array([[1, 2], [3, 4]])])
def test_length_arrays_are_user_units(unit, values):
    expected = np.array([unit(float(v)).to_user_units() for v in np.ravel(values)]).reshape(np.shape(values))
    for result in (unit(values), np.asarray(values) * unit, unit * values):
        assert type(result) is np.ndarray and result.dtype == float
        np.testing.assert_allclose(result, expected)


@pytest.mark.parametrize("unit", ANGLES, ids=str)
def test_angle_arrays_are_degrees(unit):
    values = np.array([0.0, 0.5, 2.0])
    expected = [unit(float(v)).degrees for v in values]
    for result in (unit(values), values * unit, unit * list(values), unit(tuple(values))):
        assert type(result) is np.ndarray
        np.testing.assert_allclose(result, expected)


@pytest.mark.parametrize("unit", [svg.em, svg.units.ex, svg.units.percent], ids=str)
def test_relative_units_refuse_arrays(unit):
    with pytest.raises(RelativeLengthError):
        unit([1, 2])
    with pytest.raises(RelativeLengthError):
        np.array([1.0]) * unit


def test_scalars_stay_quantities():
    assert type(svg.mm(2)) is Length and type(2 * svg.mm) is Length and type(np.float64(2) * svg.mm) is Length
    assert type(svg.deg(30)) is Angle and type(svg.deg(np.float64(30))) is Angle
    assert svg.mm(2) + np.float64(96) == svg.mm(27.4) and type(svg.mm(2) + np.float64(96)) is Length


def test_arrays_drive_points_batches_and_placement():
    xs = svg.mm([0, 10, 20])
    line = svg.Polyline(np.column_stack([xs, xs]))
    np.testing.assert_allclose(line.points[:, 0], xs)
    assert svg.Polygon(svg.inch([[0, 0], [1, 0], [0, 1]])).points[1, 0] == 96
    dots = svg.batch.circles(xs, svg.mm([5, 5, 5]), 2).rotate(svg.deg([0, 90, 180]))
    assert dots.to_string().count("<circle") == 3
    turned = svg.batch.circles([0], [0], 1).rotate(svg.turn([0.25]))
    assert 'transform="rotate(90)"' in turned.to_string() or "matrix(0 1 -1 0" in turned.to_string()
    rect = svg.Rect(0, 0, 10, 10).place(svg.inch([1, 2]), at="top_left")
    assert (rect.bbox.x, rect.bbox.y) == pytest.approx((96, 192))
