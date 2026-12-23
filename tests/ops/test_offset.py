"""svg.ops.offset and el.offset: parallel curves at a signed distance, joins, trimmed overlaps, direction kept."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.ops import offset, sample
from svgwriter.types import Geometry

DENSE = 3000
PROBES = 300
TOLERANCE = 0.02

SHAPES = {
    "rect": lambda: svg.rect(0, 0, 40, 30),
    "circle": lambda: svg.circle(20, 20, 15),
    "ellipse": lambda: svg.ellipse(20, 20, 18, 9),
    "polygon": lambda: svg.polygon([(0, 0), (40, 0), (40, 30), (20, 8), (0, 30)]),
    "line": lambda: svg.line(0, 0, 40, 10),
    "polyline": lambda: svg.polyline([(0, 0), (30, 0), (30, 30), (60, 30)]),
    "curve": lambda: svg.path("M0 0 C40 0 40 40 0 40"),
    "quadratic": lambda: svg.path("M0 0 Q50 100 100 0"),
}


def _distances(curve: Geometry, source: Geometry) -> np.ndarray:
    """Distance from points spread along *curve* to *source*: a fine polyline plus its exact corners."""
    dense, probes = sample(source, DENSE), sample(curve, PROBES)
    if svg.ops.at(source, 0) == svg.ops.at(source, 1):
        dense = np.vstack([dense, dense[:1]])
    corners = np.asarray([corner.point for corner in svg.ops.corners(source)], dtype=float).reshape(-1, 2)
    start = np.vstack([dense[:-1], corners])
    edge = np.vstack([np.diff(dense, axis=0), np.zeros_like(corners)])
    relative = probes[:, None, :] - start[None]
    t = np.clip(np.einsum("pnk,nk->pn", relative, edge) / np.maximum(np.einsum("nk,nk->n", edge, edge), 1e-12), 0, 1)
    gap = relative - t[..., None] * edge[None]
    return np.min(np.hypot(gap[..., 0], gap[..., 1]), axis=1)


@pytest.mark.parametrize("name", list(SHAPES))
@pytest.mark.parametrize("distance", [2.0, -2.0, 5.0])
def test_every_point_lies_the_distance_from_the_outline(name: str, distance: float) -> None:
    shape = SHAPES[name]()
    curve = offset(shape, distance, join="round")
    gaps = _distances(curve, shape)
    assert gaps.min() == pytest.approx(abs(distance), abs=TOLERANCE)
    assert gaps.max() == pytest.approx(abs(distance), abs=TOLERANCE)


@pytest.mark.parametrize("name", list(SHAPES))
def test_positive_goes_left_of_travel_and_the_direction_is_kept(name: str) -> None:
    shape = SHAPES[name]()
    curve = offset(shape, 3, join="round")
    start = shape.frame_at(0)
    assert np.dot(np.subtract(svg.ops.at(curve, 0), start.point), start.normal) > 0
    assert np.dot(svg.ops.tangent_at(curve, 0), start.tangent) > 0.9


def test_closed_shapes_grow_and_shrink() -> None:
    assert str(offset("M0 0 H10 V10 H0 Z", 2)) == "M-2 -2 L12 -2 L12 12 L-2 12 Z"
    assert str(offset("M0 0 H10 V10 H0 Z", -2)) == "M2 2 L8 2 L8 8 L2 8 Z"
    assert str(offset("M0 0 V10 H10 V0 Z", 2)) == "M2 2 L2 8 L8 8 L8 2 Z"
    grown, shrunk = offset(svg.circle(0, 0, 10), 3), offset(svg.circle(0, 0, 10), -3)
    assert svg.ops.length(grown) == pytest.approx(2 * np.pi * 13, rel=2e-3)
    assert svg.ops.length(shrunk) == pytest.approx(2 * np.pi * 7, rel=2e-3)


def test_holes_keep_their_direction_and_shrink_with_the_area_growing() -> None:
    ring = "M0 0 H10 V10 H0 Z M3 3 V7 H7 V3 Z"
    assert str(offset(ring, 1)) == "M-1 -1 L11 -1 L11 11 L-1 11 Z M4 4 L4 6 L6 6 L6 4 Z"


def test_joins_on_the_outside_of_corners() -> None:
    corner = "M0 0 L10 0 L10 10"
    assert str(offset(corner, 2)) == "M0 -2 L12 -2 L12 10"
    assert str(offset(corner, 2, join="bevel")) == "M0 -2 L10 -2 L12 0 L12 10"
    rounded = offset(corner, 2, join="round")
    assert _distances(rounded, corner).max() == pytest.approx(2, abs=TOLERANCE)
    assert offset(corner, 2, miter_limit=1) == offset(corner, 2, join="bevel")


def test_overlaps_inside_corners_and_tight_bends_are_cut_away() -> None:
    assert str(offset("M0 0 L10 0 L10 10", -2)) == "M0 2 L8 2 L8 10"
    assert _distances(offset("M0 0 Q50 100 100 0", 8), "M0 0 Q50 100 100 0").min() > 8 - TOLERANCE
    assert len(offset("M0 0 C40 0 40 40 0 40", -30)) == 0


def test_a_narrow_waist_splits_and_a_shape_shrunk_past_its_width_vanishes() -> None:
    notched = "M0 0 L30 0 L30 30 L15 5 L0 30 Z"
    assert len(offset(notched, -2).subpaths()) == 2
    assert len(offset("M0 0 H10 V10 H0 Z", -6)) == 0


def test_open_lines_that_cross_themselves_keep_the_outside_pieces() -> None:
    crossing = "M0 0 L40 0 L40 20 L20 20 L20 -10"
    curve = offset(crossing, 2)
    assert len(curve.subpaths()) == 2
    assert _distances(curve, crossing).min() == pytest.approx(2, abs=TOLERANCE)


def test_the_edges_of_one_area_merge_where_they_grow_into_each_other() -> None:
    two = "M0 0 H10 V10 H0 Z M14 0 H24 V10 H14 Z"
    grown = offset(two, 3)
    assert len(grown.subpaths()) == 1 and grown.bbox == (-3, -3, 30, 16)
    assert _distances(grown, two).min() == pytest.approx(3, abs=TOLERANCE)
    assert len(offset(two, -1).subpaths()) == 2


def test_a_hole_shrinks_inside_the_merged_edge() -> None:
    ring = svg.ops.silhouette(svg.group(svg.circle(0, 0, 10, fill="none", stroke="black", stroke_width=4),
                                        svg.circle(16, 0, 4)))
    grown = svg.path(offset(ring, 2))
    assert len(grown.d.subpaths()) == 2 and not grown.contains(0, 0) and grown.contains(18, 0)


def test_edges_turned_any_which_way_are_offset_one_by_one() -> None:
    mixed = "M0 0 H10 V10 H0 Z M14 0 V10 H24 V0 Z"
    assert len(offset(mixed, 3).subpaths()) == 2


def test_a_shape_smaller_than_the_distance_grows_into_one_disc() -> None:
    dot = svg.circle(0, 0, 1.6)
    grown = offset(dot, 9, join="round")
    assert len(grown.subpaths()) == 1 and grown.bbox == pytest.approx((-10.6, -10.6, 21.2, 21.2), abs=0.01)
    assert svg.path(grown).contains(5, 0)


def test_a_c_that_growth_closes_keeps_its_hole() -> None:
    c = svg.ops.stroked(svg.path("M30 16 A20 20 0 1 0 30 24"), 4)
    grown = offset(svg.ops.silhouette(c), 5, join="round")
    assert len(grown.subpaths()) == 2 and not svg.path(grown).contains(11, 20)


def test_zero_distance_returns_the_outline_and_bad_joins_raise() -> None:
    assert str(offset("M0 0 H10 V10 H0 Z", 0)) == "M0 0 H10 V10 H0 Z"
    with pytest.raises(ValueError, match="join must be"):
        offset("M0 0 L10 0", 1, join="sharp")  # type: ignore[arg-type]


class TestMethod:
    def test_keeps_the_style_and_reads_lengths(self) -> None:
        lane = svg.path("M0 0 L100 0", stroke="gray", fill="none")
        edge = lane.offset(-6)
        assert edge.tag == "path" and edge.get("stroke") == "gray" and str(edge.d) == "M0 6 L100 6"
        assert str(svg.line(0, 0, 10, 0).offset(svg.px(2)).d) == "M0 -2 L10 -2"
        assert lane.offset(3).d == svg.ops.offset(lane, 3)

    def test_works_in_parent_coordinates(self) -> None:
        moved = svg.rect(0, 0, 10, 10).translate(5, 0)
        assert str(moved.offset(1).d) == "M4 -1 L16 -1 L16 11 L4 11 Z"
