from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.color._constants import COLOR_SPACE_NAMES
from svgwriter.model.color._spaces import convert

SAMPLES = np.random.default_rng(7).random((40, 3))


@pytest.mark.parametrize("space", sorted(COLOR_SPACE_NAMES))
def test_arrays_match_the_scalar_conversions(space):
    there = svg.colors.convert_array(SAMPLES, "srgb", space)
    expected = np.array([convert(tuple(row), "srgb", COLOR_SPACE_NAMES[space]) for row in SAMPLES])
    assert there == pytest.approx(expected, abs=1e-9)
    assert svg.colors.convert_array(there, space, "srgb") == pytest.approx(SAMPLES, abs=1e-5)


def test_any_leading_shape_is_kept_and_nothing_is_clipped():
    grid = np.broadcast_to([1.0, 0.0, 0.0], (2, 3, 3))
    p3 = svg.colors.convert_array(grid, "display-p3", "srgb")
    assert p3.shape == (2, 3, 3) and p3[0, 0, 0] > 1 and p3[0, 0, 1] < 0


def test_names_accept_underscores_and_the_xyz_alias():
    assert svg.colors.convert_array([0.5, 0.5, 0.5], "srgb_linear", "xyz") == pytest.approx(
        svg.colors.convert_array([0.5, 0.5, 0.5], "srgb-linear", "xyz-d65"))


def test_bad_input_raises():
    with pytest.raises(ValueError, match="colour space 'cmyk' holds device values"):
        svg.colors.convert_array([0, 0, 0], "cmyk", "srgb")
    with pytest.raises(ValueError, match="last axis of 3"):
        svg.colors.convert_array(np.zeros((2, 4)), "srgb", "lab")
