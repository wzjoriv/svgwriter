import math
from typing import Any

import pytest

import svgwriter as svg
from svgwriter.ops import PathFrame, between, frame_at, frame_at_length, sample, sample_frames


class TestPositions:
    def test_at_tangent_and_normal_by_fraction(self):
        line = svg.line(0, 0, 10, 0)
        assert line.at(0) == (0, 0) and line.at(0.5) == (5, 0) and line.at(2) == (10, 0)
        assert line.tangent_at(0.3) == (1, 0) and line.normal_at(0.3) == pytest.approx((0, -1))
        assert svg.circle(0, 0, 10).normal_at(0.1) == pytest.approx(svg.circle(0, 0, 10).at(0.1) / 10, abs=1e-6)

    def test_at_tangent_and_normal_by_distance(self):
        line = svg.line(0, 0, 20, 0)
        assert line.at_length(5) == (5, 0) and line.at_length(50) == (20, 0)
        assert line.tangent_at_length(5) == (1, 0) and line.normal_at_length(5) == pytest.approx((0, -1))
        square = svg.rect(0, 0, 10, 10)
        assert square.tangent_at_length(15) == pytest.approx((0, 1)) and square.normal_at_length(15) == pytest.approx((1, 0))
        assert square.normal_at_length(25) == pytest.approx(square.normal_at(0.625))
        with pytest.raises(ValueError, match="zero length"):
            svg.path("M0 0").tangent_at_length(1)

    def test_length_is_a_property_in_parent_coordinates(self):
        assert svg.rect(0, 0, 10, 5).length == 30 and svg.line(0, 0, 3, 4).length == 5
        assert svg.line(0, 0, 3, 4).scale(2, about=(0, 0)).length == pytest.approx(10)

    def test_positions_follow_the_transform(self):
        moved = svg.line(0, 0, 10, 0).translate(5, 5)
        assert moved.at(1) == (15, 5)

    def test_sample_open_and_closed(self):
        assert svg.line(0, 0, 10, 0).sample(3).tolist() == [[0, 0], [5, 0], [10, 0]]
        square = sample(svg.rect(0, 0, 10, 10), 4)
        assert square.shape == (4, 2) and square.tolist() == [[0, 0], [10, 0], [10, 10], [0, 10]]
        assert sample("M0 0 L10 0", 1).tolist() == [[0, 0]]
        with pytest.raises(ValueError, match="at least one"):
            sample("M0 0 L10 0", 0)
        with pytest.raises(ValueError, match="zero length"):
            sample_frames("M0 0", 2)


class TestBetween:
    def test_by_fraction_and_by_length(self):
        line = svg.line(0, 0, 10, 0, stroke="red")
        piece = line.between(0.2, 0.5)
        assert str(piece.d) == "M2 0 L5 0" and piece.get("stroke") == "red"
        assert str(line.between(1, 4, by="length").d) == "M1 0 L4 0"
        assert str(line.between(start=svg.px(3), by="length").d) == "M3 0 L10 0"

    def test_spans_subpaths_and_closes_whole_loops(self):
        assert str(between("M0 0 L10 0 M0 5 L10 5", 5, 15)) == "M5 0 L10 0 M0 5 L5 5"
        assert str(between("M0 0 H10 V10 H0 Z", 0, 40)).endswith("Z")

    def test_errors(self):
        line = svg.line(0, 0, 10, 0)
        with pytest.raises(ValueError, match="comes before"):
            line.between(0.8, 0.2)
        unknown: Any = "percent"
        with pytest.raises(ValueError, match="by must be"):
            line.between(0, 1, by=unknown)


class TestDistribute:
    def test_places_and_orients(self):
        dots = [svg.rect(-1, -1, 2, 2) for _ in range(3)]
        result = svg.ops.distribute(dots, along=svg.polyline([(0, 0), (10, 0), (10, 10)]))
        assert result == dots
        assert [d.position for d in dots] == [(0, 0), (10, 0), (10, 10)]
        assert dots[2].matrix.decompose().angle == pytest.approx(90)

    def test_without_orientation_and_on_closed_paths(self):
        marks = svg.ops.distribute([svg.circle(0, 0, 1) for _ in range(4)], along=svg.circle(0, 0, 10), orient=False)
        assert all(math.isclose(abs(m.position), 10, rel_tol=1e-4) for m in marks)
        assert len({(round(m.position.x), round(m.position.y)) for m in marks}) == 4
        assert svg.ops.distribute([], along="M0 0 L1 0") == []

    def test_sets_the_facing_instead_of_adding_to_it(self):
        tilted = svg.rect(-1, -1, 2, 2).rotate(30)
        svg.ops.distribute([tilted], along=svg.line(0, 0, 0, 10))
        assert tilted.matrix.decompose().angle == pytest.approx(90)


FRAME_SHAPES = {
    "line": lambda: svg.line(0, 0, 30, 40),
    "rect": lambda: svg.rect(0, 0, 20, 10),
    "circle": lambda: svg.circle(5, 5, 10),
    "curve": lambda: svg.path("M0 0 C40 -20 60 60 100 20"),
    "moved": lambda: svg.ellipse(0, 0, 20, 8).rotate(30).translate(5, 5),
}


class TestFrames:
    @pytest.mark.parametrize("name", list(FRAME_SHAPES))
    @pytest.mark.parametrize("t", [0.0, 0.3, 0.77, 1.0])
    def test_orthonormal_and_the_angle_matches_the_tangent(self, name, t):
        shape = FRAME_SHAPES[name]()
        frame = shape.frame_at(t)
        assert isinstance(frame, PathFrame)
        assert math.hypot(*frame.tangent) == pytest.approx(1) and math.hypot(*frame.normal) == pytest.approx(1)
        assert frame.tangent.x * frame.normal.x + frame.tangent.y * frame.normal.y == pytest.approx(0, abs=1e-9)
        assert frame.normal == pytest.approx(shape.normal_at(t))
        angle = math.radians(frame.angle.degrees)
        assert (math.cos(angle), math.sin(angle)) == pytest.approx(tuple(frame.tangent))
        assert frame.point == pytest.approx(shape.at(t)) and frame.tangent == pytest.approx(shape.tangent_at(t))

    def test_fraction_and_distance_forms_agree(self):
        wave = svg.path("M0 0 C40 -20 60 60 100 20")
        by_fraction, by_length = wave.frame_at(0.4), wave.frame_at_length(0.4 * wave.length)
        assert by_fraction.point == pytest.approx(by_length.point) and by_fraction.angle == pytest.approx(by_length.angle)
        assert frame_at(wave, 0.4) == wave.frame_at(0.4) and frame_at_length(wave, 9) == wave.frame_at_length(9)
        assert frame_at_length("M0 0 L10 0", 50).point == (10, 0)

    def test_angle_turns_like_rotate(self):
        frame = svg.line(0, 0, 0, 10).frame_at(0.5)
        arrow = svg.line(0, 0, 1, 0).rotate(frame.angle, about=(0, 0))
        assert arrow.tangent_at(0) == pytest.approx(tuple(frame.tangent))
        assert frame.angle == 90 and svg.line(0, 0, -1, -1).frame_at(0).angle.degrees == pytest.approx(-135)

    def test_sample_frames_are_frames(self):
        frames = sample_frames(svg.rect(0, 0, 10, 10), 8)
        assert all(isinstance(frame, PathFrame) for frame in frames)
        assert [frame.angle.degrees for frame in frames[1::2]] == pytest.approx([0, 90, 180, -90])

    def test_zero_length_raises(self):
        with pytest.raises(ValueError, match="zero length"):
            svg.path("M0 0").frame_at(0.5)


class TestPlaceAlong:
    def test_moves_the_anchor_on_and_faces_along(self):
        car = svg.rect(-4, -2, 8, 4).place_along(svg.line(0, 0, 0, 100), 0.25)
        assert car.position == pytest.approx((0, 25))
        assert car.matrix.decompose().angle == pytest.approx(90)

    def test_placing_again_moves_and_turns_instead_of_adding_up(self):
        road = svg.path("M0 0 C40 -20 60 60 100 20")
        car = svg.rect(-4, -2, 8, 4).rotate(70)
        for t in (0.1, 0.6, 0.6):
            car.place_along(road, t)
            frame = road.frame_at(t)
            assert car.position == pytest.approx(tuple(frame.point), abs=1e-6)
            assert car.matrix.decompose().angle == pytest.approx(frame.angle.degrees)

    def test_by_length_named_point_and_offset(self):
        road = svg.line(0, 0, 100, 0)
        sign = svg.rect(0, 0, 10, 4).place_along(road, 30, by="length", at="bottom_center", offset=3)
        assert sign.bbox is not None
        assert tuple(sign.bbox) == pytest.approx((25, -7, 10, 4), abs=1e-5)
        below = svg.rect(0, 0, 10, 4).place_along(road, 30, by="length", at="top_center", offset=-3)
        assert below.bbox is not None
        assert tuple(below.bbox) == pytest.approx((25, 3, 10, 4), abs=1e-5)
        assert svg.circle(0, 0, 1).place_along(road, svg.px(40), by="length").position == pytest.approx((40, 0))

    def test_offset_lands_on_the_offset_path(self):
        road = svg.path("M0 0 C40 -20 60 60 100 20")
        dot = svg.circle(0, 0, 1).place_along(road, 0.5, offset=5, orient=False)
        frame = road.frame_at(0.5)
        assert dot.position == pytest.approx((frame.point.x + 5 * frame.normal.x, frame.point.y + 5 * frame.normal.y))
        assert dot.matrix.decompose().angle == pytest.approx(0)

    def test_paths_under_other_parents_are_read_where_they_are_drawn(self):
        doc = svg.Document(200, 200)
        road = doc.add(svg.Group().translate(50, 0).rotate(90, about=(0, 0))).add(svg.line(0, 0, 100, 0))
        car = doc.add(svg.rect(-4, -2, 8, 4)).place_along(road, 0.5)
        assert car.position == pytest.approx((0, 100))
        assert car.matrix.decompose().angle == pytest.approx(90)

    def test_errors(self):
        unknown: Any = "percent"
        with pytest.raises(ValueError, match="by must be"):
            svg.circle(0, 0, 1).place_along("M0 0 L1 0", 0.5, by=unknown)
        with pytest.raises(ValueError, match="zero length"):
            svg.circle(0, 0, 1).place_along("M0 0", 0.5)


class TestElementFrames:
    @pytest.mark.parametrize("shape", [svg.rect(0, 0, 10, 5), svg.circle(5, 5, 4), svg.path("M0 0 C10 0 10 10 20 10 L30 0")])
    def test_element_frame_equals_ops_frame(self, shape: Any):
        for distance in (0, 0.37 * shape.length, shape.length / 2, shape.length, shape.length + 5):
            assert shape.frame_at_length(distance) == frame_at_length(shape, distance)

    def test_place_along_takes_path_data_and_strings(self):
        placed = svg.rect(-1, -1, 2, 2).place_along("M0 0 L100 0", 0.5)
        assert placed.position == (50, 0)
