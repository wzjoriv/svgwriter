"""Unit factories over arrays: lengths as user-unit arrays, angles as degree arrays."""

from __future__ import annotations

import numpy as np
import pytest

import vecscript as vs
from vecscript.errors import RelativeLengthError
from vecscript.model.units import Angle, Length

LENGTHS = [vs.px, vs.pt, vs.units.pc, vs.mm, vs.cm, vs.inch, vs.units.q, vs.units.m, vs.units.ft, vs.units.mi]
ANGLES = [vs.deg, vs.rad, vs.units.grad, vs.turn]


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


@pytest.mark.parametrize("unit", [vs.em, vs.units.ex, vs.units.percent], ids=str)
def test_relative_units_refuse_arrays(unit):
    with pytest.raises(RelativeLengthError):
        unit([1, 2])
    with pytest.raises(RelativeLengthError):
        np.array([1.0]) * unit


def test_scalars_stay_quantities():
    assert type(vs.mm(2)) is Length and type(2 * vs.mm) is Length and type(np.float64(2) * vs.mm) is Length
    assert type(vs.deg(30)) is Angle and type(vs.deg(np.float64(30))) is Angle
    assert vs.mm(2) + np.float64(96) == vs.mm(27.4) and type(vs.mm(2) + np.float64(96)) is Length


def test_arrays_drive_points_batches_and_placement():
    xs = vs.mm([0, 10, 20])
    line = vs.Polyline(np.column_stack([xs, xs]))
    np.testing.assert_allclose(line.points[:, 0], xs)
    assert vs.Polygon(vs.inch([[0, 0], [1, 0], [0, 1]])).points[1, 0] == 96
    dots = vs.batch.circles(xs, vs.mm([5, 5, 5]), 2).rotate(vs.deg([0, 90, 180]))
    assert dots.to_string().count("<circle") == 3
    turned = vs.batch.circles([0], [0], 1).rotate(vs.turn([0.25]))
    assert 'transform="rotate(90)"' in turned.to_string() or "matrix(0 1 -1 0" in turned.to_string()
    rect = vs.Rect(0, 0, 10, 10).place(vs.inch([1, 2]), at="top_left")
    assert (rect.bbox.x, rect.bbox.y) == pytest.approx((96, 192))
