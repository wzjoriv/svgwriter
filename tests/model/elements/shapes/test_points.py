"""Points where coordinate pairs go: ``svg.circle(center, 5)``, ``path.line_to(point)``."""

import numpy as np
import pytest

import svgwriter as svg

P = svg.Point(1, 2)


def test_a_line_takes_its_two_ends_as_points():
    assert str(svg.Line(P, (3, 4))) == str(svg.Line(1, 2, 3, 4))
    assert str(svg.Line(1, 2, svg.Point(3, 4))) == str(svg.Line(1, 2, 3, 4))
    assert str(svg.Line(P, 3, 4)) == str(svg.Line(1, 2, 3, 4))


def test_a_line_between_anchors_of_two_elements():
    doc = svg.Document(100, 50)
    box = doc.rect(0, 0, 20, 10)
    other = doc.rect(60, 30, 20, 10)
    line = doc.line(box.bbox.center_right, other.bbox.center_left, stroke="black")
    assert (line.x1, line.y1, line.x2, line.y2) == (20, 5, 60, 35)


def test_a_circle_takes_its_center_as_a_point():
    assert str(svg.Circle(P, 3)) == str(svg.Circle(1, 2, 3))
    assert str(svg.Circle(P, r=3)) == str(svg.Circle(1, 2, 3))
    assert str(svg.Circle((1, 2), 3)) == str(svg.Circle(1, 2, 3))
    assert str(svg.Circle(np.array([1, 2]), 3)) == str(svg.Circle(1, 2, 3))


def test_an_ellipse_takes_its_center_as_a_point():
    assert str(svg.Ellipse(P, 3, 4)) == str(svg.Ellipse(1, 2, 3, 4))
    assert str(svg.Ellipse(P, rx=3, ry=4)) == str(svg.Ellipse(1, 2, 3, 4))


def test_a_rect_takes_its_corner_as_a_point():
    assert str(svg.Rect(P, 3, 4)) == str(svg.Rect(1, 2, 3, 4))
    assert str(svg.Rect(P, width=3, height=4, rx=1)) == str(svg.Rect(1, 2, 3, 4, rx=1))
    assert str(svg.Rect(P, 0, 5)) == str(svg.Rect(1, 2, 0, 5))


def test_text_takes_its_position_as_keywords_only():
    for position in ((P,), (1, 2), ((1, 2),)):
        with pytest.raises(TypeError, match=r"position as x= and y="):
            svg.Text("a", *position)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match=r"TSpan\('Hi', x=10, y=20\)"):
        svg.TSpan("a", (1, 2))  # type: ignore[arg-type]


def test_use_and_image_take_a_point():
    assert str(svg.Use("a", P)) == str(svg.Use("a", 1, 2))
    assert str(svg.Image("a.png", P, 3, 4)) == str(svg.Image("a.png", 1, 2, 3, 4))
    assert str(svg.Image("a.png", P, width=3, height=4)) == str(svg.Image("a.png", 1, 2, 3, 4))


def test_the_document_shortcuts_take_points_too():
    doc = svg.Document(20, 20)
    doc.circle(P, 1)
    doc.ellipse(P, 1, 2)
    doc.rect(P, 3, 4)
    doc.text("a", x=1, y=2)
    doc.line(P, (3, 4))
    text = doc.to_string()
    assert text.count('cx="1" cy="2"') == 2
    assert text.count(' x="1" y="2"') == 2
    assert 'x1="1" y1="2" x2="3" y2="4"' in text


def test_every_path_command_takes_points():
    by_points = (
        svg.Path().move_to(P).line_to((3, 4)).curve_to((0, 0), (1, 1), (2, 2)).smooth_curve_to((1, 1), (2, 3))
        .quad_to((1, 2), (3, 4)).smooth_quad_to((5, 6)).arc_to(2, 3, (7, 8))
    )
    by_numbers = (
        svg.Path().move_to(1, 2).line_to(3, 4).curve_to(0, 0, 1, 1, 2, 2).smooth_curve_to(1, 1, 2, 3)
        .quad_to(1, 2, 3, 4).smooth_quad_to(5, 6).arc_to(2, 3, 7, 8)
    )
    assert str(by_points.d) == str(by_numbers.d)
    assert str(svg.Path().move_to(0, 0).curve_to((1, 1), 2, 3, (4, 5)).d) == "M0 0 C1 1 2 3 4 5"


def test_a_path_command_needs_all_its_coordinates():
    with pytest.raises(TypeError, match="line_to takes 2 coordinates"):
        svg.Path().move_to(0, 0).line_to(1)
    with pytest.raises(TypeError, match="curve_to takes 6 coordinates"):
        svg.Path().move_to(0, 0).curve_to((1, 1), (2, 2))


def test_a_point_and_a_second_coordinate_conflict():
    with pytest.raises(TypeError, match="already gives the center"):
        svg.Circle(P, 3, 4)
    with pytest.raises(TypeError, match="circle needs r"):
        svg.Circle(P)


def test_plain_numbers_write_what_they_always_did():
    assert str(svg.Circle(1, 2, 3)) == '<circle cx="1" cy="2" r="3"/>'
    assert str(svg.Circle(r=3)) == '<circle cx="0" cy="0" r="3"/>'
    assert str(svg.Rect(1, 2, 3, 4)) == '<rect x="1" y="2" width="3" height="4"/>'
    assert str(svg.Text("a", x=[1, 2], y=3)) == '<text x="1 2" y="3">a</text>'
