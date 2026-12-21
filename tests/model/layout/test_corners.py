"""Box outlines with a radius per corner and borders with a width per side."""

import pytest

import svgwriter as svg
from svgwriter.model.layout._corners import (
    border_outline,
    box_outline,
    corner_radii,
    is_per_corner,
    is_per_side,
    radii,
)
from svgwriter.model.layout._lengths import Edges

pytestmark = pytest.mark.pure


@pytest.mark.parametrize(("value", "expected"), [(3, (3, 3, 3, 3)), ([1, 2, 3, 4], (1, 2, 3, 4)), ("2px", ("2px",) * 4)])
def test_corner_radii_takes_one_or_four(value, expected):
    assert corner_radii(value) == expected


@pytest.mark.parametrize("value", [(1, 2), (1, 2, 3), (1, 2, 3, 4, 5)])
def test_corner_radii_rejects_other_counts(value):
    with pytest.raises(ValueError, match="four"):
        corner_radii(value)


@pytest.mark.parametrize(("value", "expected"), [(None, False), (4, False), ((4, 4, 4, 4), False), ((4, 0, 4, 4), True)])
def test_is_per_corner(value, expected):
    assert is_per_corner(value) is expected


@pytest.mark.parametrize(("value", "expected"), [(None, False), (2, False), ((2, 2), False), ((1, 2), True),
                                                 ((0, 0, 2, 0), True)])
def test_is_per_side(value, expected):
    assert is_per_side(value) is expected


def test_negative_radii_clamp_to_zero():
    assert radii((-2, 1, 1, 1)) == (0.0, 1.0, 1.0, 1.0)


@pytest.mark.parametrize("corners", [(0, 0, 0, 0), (4, 4, 0, 0), (2, 3, 4, 5)])
def test_box_outline_fills_the_box(corners):
    shape = svg.path(box_outline(40, 20, corners))
    assert shape.bbox == svg.BBox(0, 0, 40, 20)


def test_oversized_radii_shrink_together():
    shape = svg.path(box_outline(10, 10, (10, 10, 0, 0)))
    assert shape.bbox == svg.BBox(0, 0, 10, 10)
    assert "A5 5" in box_outline(10, 10, (10, 10, 0, 0))


def test_empty_box_has_no_outline():
    assert box_outline(0, 10, (1, 1, 1, 1)) == ""


def test_border_is_centerd_on_the_edge():
    ring = svg.path(border_outline(20, 10, (0, 0, 0, 0), Edges(2, 4, 6, 8)))
    assert ring.bbox == svg.BBox(-4, -1, 26, 14)


def test_border_area_is_the_sides_only():
    data = border_outline(20, 10, (0, 0, 0, 0), Edges(0, 0, 2, 0))
    ring = svg.path(data)
    assert ring.bbox == svg.BBox(0, 0, 20, 11)
    assert data == "M0 0H20V11H0V0ZM0 0V9H20V0Z"
