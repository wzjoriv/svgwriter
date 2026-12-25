"""Points where coordinate pairs go: ``vs.circle(center, 5)``, ``path.line_to(point)``."""

import numpy as np
import pytest

import vecscript as vs

P = vs.Point(1, 2)


def test_a_line_takes_its_two_ends_as_points():
    assert str(vs.Line(P, (3, 4))) == str(vs.Line(1, 2, 3, 4))
    assert str(vs.Line(1, 2, vs.Point(3, 4))) == str(vs.Line(1, 2, 3, 4))
    assert str(vs.Line(P, 3, 4)) == str(vs.Line(1, 2, 3, 4))


def test_a_line_between_anchors_of_two_elements():
    doc = vs.Document(100, 50)
    box = doc.rect(0, 0, 20, 10)
    other = doc.rect(60, 30, 20, 10)
    line = doc.line(box.bbox.center_right, other.bbox.center_left, stroke="black")
    assert (line.x1, line.y1, line.x2, line.y2) == (20, 5, 60, 35)


def test_a_circle_takes_its_center_as_a_point():
    assert str(vs.Circle(P, 3)) == str(vs.Circle(1, 2, 3))
    assert str(vs.Circle(P, r=3)) == str(vs.Circle(1, 2, 3))
    assert str(vs.Circle((1, 2), 3)) == str(vs.Circle(1, 2, 3))
    assert str(vs.Circle(np.array([1, 2]), 3)) == str(vs.Circle(1, 2, 3))


def test_an_ellipse_takes_its_center_as_a_point():
    assert str(vs.Ellipse(P, 3, 4)) == str(vs.Ellipse(1, 2, 3, 4))
    assert str(vs.Ellipse(P, rx=3, ry=4)) == str(vs.Ellipse(1, 2, 3, 4))


def test_a_rect_takes_its_corner_as_a_point():
    assert str(vs.Rect(P, 3, 4)) == str(vs.Rect(1, 2, 3, 4))
    assert str(vs.Rect(P, width=3, height=4, rx=1)) == str(vs.Rect(1, 2, 3, 4, rx=1))
    assert str(vs.Rect(P, 0, 5)) == str(vs.Rect(1, 2, 0, 5))


def test_text_takes_its_position_as_keywords_only():
    for position in ((P,), (1, 2), ((1, 2),)):
        with pytest.raises(TypeError, match=r"position as x= and y="):
            vs.Text("a", *position)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match=r"TSpan\('Hi', x=10, y=20\)"):
        vs.TSpan("a", (1, 2))  # type: ignore[arg-type]


def test_use_and_image_take_a_point():
    assert str(vs.Use("a", P)) == str(vs.Use("a", 1, 2))
    assert str(vs.Image("a.png", P, 3, 4)) == str(vs.Image("a.png", 1, 2, 3, 4))
    assert str(vs.Image("a.png", P, width=3, height=4)) == str(vs.Image("a.png", 1, 2, 3, 4))


def test_the_document_shortcuts_take_points_too():
    doc = vs.Document(20, 20)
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
        vs.Path().move_to(P).line_to((3, 4)).curve_to((0, 0), (1, 1), (2, 2)).smooth_curve_to((1, 1), (2, 3))
        .quad_to((1, 2), (3, 4)).smooth_quad_to((5, 6)).arc_to(2, 3, (7, 8))
    )
    by_numbers = (
        vs.Path().move_to(1, 2).line_to(3, 4).curve_to(0, 0, 1, 1, 2, 2).smooth_curve_to(1, 1, 2, 3)
        .quad_to(1, 2, 3, 4).smooth_quad_to(5, 6).arc_to(2, 3, 7, 8)
    )
    assert str(by_points.d) == str(by_numbers.d)
    assert str(vs.Path().move_to(0, 0).curve_to((1, 1), 2, 3, (4, 5)).d) == "M0 0 C1 1 2 3 4 5"


def test_a_path_command_needs_all_its_coordinates():
    with pytest.raises(TypeError, match="line_to takes 2 coordinates"):
        vs.Path().move_to(0, 0).line_to(1)
    with pytest.raises(TypeError, match="curve_to takes 6 coordinates"):
        vs.Path().move_to(0, 0).curve_to((1, 1), (2, 2))


def test_a_point_and_a_second_coordinate_conflict():
    with pytest.raises(TypeError, match="already gives the center"):
        vs.Circle(P, 3, 4)
    with pytest.raises(TypeError, match="circle needs r"):
        vs.Circle(P)


def test_plain_numbers_write_what_they_always_did():
    assert str(vs.Circle(1, 2, 3)) == '<circle cx="1" cy="2" r="3"/>'
    assert str(vs.Circle(r=3)) == '<circle cx="0" cy="0" r="3"/>'
    assert str(vs.Rect(1, 2, 3, 4)) == '<rect x="1" y="2" width="3" height="4"/>'
    assert str(vs.Text("a", x=[1, 2], y=3)) == '<text x="1 2" y="3">a</text>'
