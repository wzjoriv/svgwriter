from __future__ import annotations

import pytest

from vecscript import Point
from vecscript.model.pathdata import PathData
from vecscript.model.pathdata._rays import farthest_hit, ray_direction

RING = "M0 -10 A10 10 0 1 1 0 10 A10 10 0 1 1 0 -10 Z M0 -5 A5 5 0 1 0 0 5 A5 5 0 1 0 0 -5 Z"


@pytest.mark.parametrize(("degrees", "expected"), [(0, (1, 0)), (90, (0, 1)), (180, (-1, 0)), (270, (0, -1)),
                                                   (-90, (0, -1))])
def test_quarter_turns_are_exact(degrees, expected) -> None:
    assert ray_direction(degrees) == expected


@pytest.mark.parametrize("degrees", [0, 45, 90, 170, 260])
def test_a_ring_gives_its_outer_edge(degrees) -> None:
    hit = PathData(RING).at_angle(degrees, about=(0, 0))
    assert abs(hit) == pytest.approx(10.0)


def test_each_segment_kind_is_cut_exactly() -> None:
    assert PathData("M0 0 L10 0 L10 10 L0 10 Z").at_angle(0) == (10, 5)
    assert PathData("M0 0 Q5 10 10 0 Z").at_angle(90, about=(5, 0)) == pytest.approx((5, 5))
    assert PathData("M0 0 C0 8 10 8 10 0 Z").at_angle(90, about=(5, 0)) == pytest.approx((5, 6))
    assert PathData("M-10 0 A10 10 0 0 0 10 0 Z").at_angle(90, about=(0, 0)) == pytest.approx((0, 10))


def test_an_arc_outside_its_sweep_is_not_hit() -> None:
    upper_half = PathData("M-10 0 A10 10 0 0 1 10 0")
    assert farthest_hit(upper_half, Point(0, 0), Point(0, 1)) is None
    assert farthest_hit(upper_half, Point(0, 0), Point(0, -1)) == pytest.approx((0, -10))


def test_a_ray_along_an_edge_reaches_its_far_end() -> None:
    assert PathData("M0 0 H10 V10 H0 Z").at_angle(0, about=(0, 0)) == (10, 0)


def test_empty_data_has_nothing_to_reach() -> None:
    with pytest.raises(ValueError, match="empty path data"):
        PathData().at_angle(0)
