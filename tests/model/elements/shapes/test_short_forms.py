"""Count-based short forms: ``rect(s)``, ``rect(w, h)``, ``circle(r)``, ``ellipse(rx, ry)`` sit at the origin."""

import pytest

import svgwriter as svg


def attrs(element: svg.Element) -> dict[str, float]:
    return {name: float(value) for name, value in element.attributes.items()}


class TestRect:
    def test_one_number_is_a_square_at_the_origin(self):
        assert attrs(svg.Rect(10)) == {"x": 0, "y": 0, "width": 10, "height": 10}

    def test_explicit_zeros_are_honoured(self):
        assert attrs(svg.Rect(5, 0)) == {"x": 0, "y": 0, "width": 5, "height": 0}
        assert attrs(svg.Rect(0)) == {"x": 0, "y": 0, "width": 0, "height": 0}
        assert attrs(svg.Rect(0, 5))["width"] == 0

    def test_two_numbers_are_width_and_height(self):
        assert str(svg.Rect(40, 20)) == str(svg.Rect(0, 0, 40, 20))

    def test_full_and_point_forms_are_unchanged(self):
        assert attrs(svg.Rect(1, 2, 3, 4)) == {"x": 1, "y": 2, "width": 3, "height": 4}
        assert str(svg.Rect((1, 2), 3, 4)) == str(svg.Rect(1, 2, 3, 4))
        assert str(svg.Rect(svg.Point(1, 2), 3, 4)) == str(svg.Rect(1, 2, 3, 4))

    def test_keyword_sizes_keep_the_positionals_as_position(self):
        assert attrs(svg.Rect(5, 5, width=10, height=10)) == {"x": 5, "y": 5, "width": 10, "height": 10}
        assert attrs(svg.Rect(width=10, height=4)) == {"x": 0, "y": 0, "width": 10, "height": 4}
        assert attrs(svg.Rect(3, width=10, height=4))["x"] == 3

    def test_extra_keywords_go_along(self):
        assert str(svg.Rect(10, 4, rx=1, fill="red")) == str(svg.Rect(0, 0, 10, 4, rx=1, fill="red"))

    @pytest.mark.parametrize("call", [lambda: svg.Rect(1, 2, 3), lambda: svg.Rect(), lambda: svg.Rect((1, 2), 3),
                                      lambda: svg.Rect(5, 5, width=10)])
    def test_wrong_counts_list_the_accepted_forms(self, call):
        with pytest.raises(TypeError, match=r"rect needs .*accepted forms: rect\(size\), rect\(width, height\)"):
            call()

    def test_the_lowercase_factories_take_the_same_forms(self):
        doc = svg.Document(100, 100)
        group = doc.group()
        assert str(doc.rect(10, 4)) == str(svg.Rect(0, 0, 10, 4))
        assert str(group.rect(7)) == str(svg.Rect(0, 0, 7, 7))
        assert str(svg.rect(3, 4)) == str(svg.Rect(0, 0, 3, 4))
        with pytest.raises(TypeError, match="accepted forms"):
            doc.rect(1, 2, 3)


class TestCircle:
    def test_one_number_is_the_radius_at_the_origin(self):
        assert attrs(svg.Circle(5)) == {"cx": 0, "cy": 0, "r": 5}

    def test_full_point_and_keyword_forms_are_unchanged(self):
        assert attrs(svg.Circle(1, 2, 3)) == {"cx": 1, "cy": 2, "r": 3}
        assert str(svg.Circle((1, 2), 3)) == str(svg.Circle(1, 2, 3))
        assert attrs(svg.Circle(r=4)) == {"cx": 0, "cy": 0, "r": 4}
        assert attrs(svg.Circle(1, 2, r=3)) == {"cx": 1, "cy": 2, "r": 3}

    def test_a_zero_radius_is_a_radius(self):
        assert attrs(svg.Circle(0)) == {"cx": 0, "cy": 0, "r": 0}

    @pytest.mark.parametrize("call", [lambda: svg.Circle(), lambda: svg.Circle(1, 2), lambda: svg.Circle(5, 0)])
    def test_wrong_counts_list_the_accepted_forms(self, call):
        with pytest.raises(TypeError, match=r"circle needs r.*circle\(r\), circle\(cx, cy, r\) or circle\(point, r\)"):
            call()

    def test_factories(self):
        doc = svg.Document(10, 10)
        assert str(doc.circle(2)) == str(svg.Circle(0, 0, 2))
        assert str(doc.group().circle(2)) == str(svg.Circle(0, 0, 2))


class TestEllipse:
    def test_two_numbers_are_the_radii_at_the_origin(self):
        assert attrs(svg.Ellipse(3, 2)) == {"cx": 0, "cy": 0, "rx": 3, "ry": 2}

    def test_full_point_and_keyword_forms_are_unchanged(self):
        assert attrs(svg.Ellipse(1, 2, 3, 4)) == {"cx": 1, "cy": 2, "rx": 3, "ry": 4}
        assert str(svg.Ellipse((1, 2), 3, 4)) == str(svg.Ellipse(1, 2, 3, 4))
        assert attrs(svg.Ellipse(rx=3, ry=2)) == {"cx": 0, "cy": 0, "rx": 3, "ry": 2}
        assert attrs(svg.Ellipse(1, 1, rx=3, ry=2))["cx"] == 1

    def test_zero_radii_are_radii(self):
        assert attrs(svg.Ellipse(5, 0)) == {"cx": 0, "cy": 0, "rx": 5, "ry": 0}

    @pytest.mark.parametrize("call", [lambda: svg.Ellipse(), lambda: svg.Ellipse(5), lambda: svg.Ellipse(1, 2, 3)])
    def test_wrong_counts_list_the_accepted_forms(self, call):
        with pytest.raises(TypeError, match=r"ellipse needs .*ellipse\(rx, ry\), ellipse\(cx, cy, rx, ry\)"):
            call()

    def test_factories(self):
        doc = svg.Document(10, 10)
        assert str(doc.ellipse(3, 2)) == str(svg.Ellipse(0, 0, 3, 2))


@pytest.mark.parametrize("size", [(0, 0, -1, 5), (0, 0, 5, -1), (-3,), (0, 0, svg.mm(-1), 5)])
def test_rect_negative_size_says_how_to_mirror(size):
    with pytest.raises(ValueError, match="flip_x"):
        svg.Rect(*size)
