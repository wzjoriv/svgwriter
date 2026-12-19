"""Count-based short forms of the centered ``svg.paths`` shapes: the position is left out and sits at the origin."""

import pytest

import svgwriter as svg
from svgwriter import paths
from svgwriter._internal._points import center_call


def same(a: svg.Element, b: svg.Element) -> None:
    assert str(a) == str(b)


class TestCenterCall:
    def test_the_count_decides(self):
        assert center_call((10,), {}, ("outer",)) == (0, 0, 10)
        assert center_call((10, 4), {}, ("outer",)) == (0, 0, 10, 4)
        assert center_call((1, 2, 10), {}, ("outer",)) == (1, 2, 10)
        assert center_call((), {"outer": 10}, ("outer",)) == (0, 0)

    def test_points_stand_for_the_center(self):
        assert center_call(((1, 2), 10), {}, ("outer",)) == (1, 2, 10)
        assert center_call((svg.Point(1, 2), 10, 4), {}, ("outer",)) == (1, 2, 10, 4)

    def test_a_two_item_list_stays_an_array_in_a_full_call(self):
        assert center_call(([0, 50], 0, 20), {}, ("radius",)) == ([0, 50], 0, 20)

    def test_a_size_keyword_counts_as_given(self):
        assert center_call((10,), {"sides": 6}, ("r", "sides")) == (0, 0, 10)
        assert center_call((1, 2, 10), {"sides": 6}, ("r", "sides")) == (1, 2, 10)


class TestShapes:
    def test_star(self):
        same(paths.star(10), paths.star(0, 0, 10))
        same(paths.star(10, 4), paths.star(0, 0, 10, 4))
        same(paths.star((5, 5), 10), paths.star(5, 5, 10))
        same(paths.star((5, 5), 10, 4), paths.star(5, 5, 10, 4))
        same(paths.star(10, points=7), paths.star(0, 0, 10, points=7))
        same(paths.star(5, 5, outer=10), paths.star(5, 5, 10))

    def test_gear(self):
        same(paths.gear(20), paths.gear(0, 0, 20))
        same(paths.gear(20, 8), paths.gear(0, 0, 20, 8))
        same(paths.gear(svg.Point(3, 4), 20), paths.gear(3, 4, 20))

    def test_regular_polygon(self):
        same(paths.regular_polygon(10, 6), paths.regular_polygon(0, 0, 10, 6))
        same(paths.regular_polygon(10, sides=6), paths.regular_polygon(0, 0, 10, 6))
        same(paths.regular_polygon((1, 2), 10, 6), paths.regular_polygon(1, 2, 10, 6))
        same(paths.regular_polygon(sides=6, radius=10), paths.regular_polygon(0, 0, 10, 6))

    def test_heart_and_cross(self):
        same(paths.heart(10), paths.heart(0, 0, 10))
        same(paths.heart((5, 5), 10), paths.heart(5, 5, 10))
        same(paths.cross(10), paths.cross(0, 0, 10))
        same(paths.cross(10, thickness=2), paths.cross(0, 0, 10, thickness=2))
        same(paths.cross((5, 5), 10), paths.cross(5, 5, 10))

    def test_spiral_and_dot(self):
        keys = {"turns": 2, "start_radius": 0, "end_radius": 9}
        same(paths.spiral(**keys), paths.spiral(0, 0, **keys))
        same(paths.spiral((1, 2), **keys), paths.spiral(1, 2, **keys))
        same(paths.dot(), paths.dot(0, 0))
        same(paths.dot(3), paths.dot(0, 0, 3))
        same(paths.dot((1, 2)), paths.dot(1, 2))

    def test_arrays_still_broadcast(self):
        assert len(paths.gear([0, 50], 0, 20).d.subpaths()) == 2
        assert len(paths.star([0, 30, 60], 0, 10).d.subpaths()) == 3

    def test_arrow_takes_points(self):
        same(paths.arrow(0, 0, 10, 5), paths.arrow(0, 0, 10, 5))
        assert paths.arrow((0, 0), (10, 5)).d == paths.arrow(0, 0, 10, 5).d

    def test_a_missing_size_is_a_type_error(self):
        with pytest.raises(TypeError):
            paths.star()
        with pytest.raises(TypeError):
            paths.regular_polygon(10)


class TestParametricClasses:
    def test_arrow_takes_point_ends(self):
        assert paths.Arrow((0, 0), (10, 5)).to_params() == paths.Arrow(0, 0, 10, 5).to_params()
        assert paths.Arrow(0, 0, (10, 5), 8).to_params() == paths.Arrow(0, 0, 10, 5, 8).to_params()

    def test_short_forms(self):
        assert paths.Star(10).to_params() == paths.Star(0, 0, 10).to_params()
        assert paths.Star((5, 5), 10, 4, 6).to_params() == paths.Star(5, 5, 10, 4, 6).to_params()
        assert paths.Arc(3, 2).to_params() == paths.Arc(0, 0, 3, 2).to_params()
        assert paths.RegularPolygon(10, 6).to_params() == paths.RegularPolygon(0, 0, 10, 6).to_params()
        assert paths.Gear(20, 8).to_params() == paths.Gear(0, 0, 20, 8).to_params()
        assert paths.Heart(10).to_params() == paths.Heart(0, 0, 10).to_params()
        assert paths.Cross(10, thickness=2).to_params() == paths.Cross(0, 0, 10, thickness=2).to_params()
        keys = {"turns": 2, "start_radius": 0, "end_radius": 9}
        assert paths.Spiral(**keys).to_params() == paths.Spiral(0, 0, **keys).to_params()

    @pytest.mark.parametrize("make", [lambda: paths.Star(10, 4), lambda: paths.Gear(20), lambda: paths.Heart((3, 3), 8),
                                      lambda: paths.RegularPolygon(10, 5), lambda: paths.Cross(9),
                                      lambda: paths.Arc(5, 3, start=10, end=100)])
    def test_short_form_objects_reopen_as_components(self, make):
        original = make()
        doc = svg.Document(100, 100)
        doc.add(original)
        back = svg.Document.from_string(doc.to_string())[0]
        assert type(back) is type(original)
        assert back.to_params() == original.to_params()
