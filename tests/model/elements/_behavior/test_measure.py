from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter import Point

SHAPES = {
    "circle": lambda: svg.circle(40, 30, 20),
    "ellipse": lambda: svg.ellipse(40, 30, 35, 12),
    "rect": lambda: svg.rect(0, 0, 80, 30),
    "rounded": lambda: svg.rect(0, 0, 80, 30, rx=10),
    "polygon": lambda: svg.polygon([(0, 0), (60, 10), (50, 50), (5, 40)]),
    "star": lambda: svg.paths.star(5, 40, 18).translate(50, 50),
    "cubic": lambda: svg.path("M0 0 C40 -30 80 30 100 0 C80 60 20 60 0 0 Z"),
    "quadratic": lambda: svg.path("M0 0 Q50 -40 100 0 Q50 40 0 0 Z"),
    "arcs": lambda: svg.path("M0 0 A30 20 0 0 1 60 0 A30 20 0 0 1 0 0 Z"),
}
MOVES = {"none": lambda e: e, "turned": lambda e: e.rotate(35), "stretched": lambda e: e.scale(2, 0.5),
         "skewed": lambda e: e.skew(25, 0), "mirrored": lambda e: e.flip_x()}
ANGLES = [0, 30, 90, 135, -100, 200, 315]


@pytest.mark.parametrize("shape", list(SHAPES))
@pytest.mark.parametrize("move", list(MOVES))
@pytest.mark.parametrize("degrees", ANGLES)
def test_the_point_lies_on_the_ray_and_the_shape_ends_there(shape, move, degrees) -> None:
    element = MOVES[move](SHAPES[shape]())
    origin = element.matrix.map(*element.local_bbox.center)
    hit = element.at_angle(degrees)
    direction = Point(1, 0).rotate(degrees)
    offset = hit - origin
    assert offset.x * direction.y - offset.y * direction.x == pytest.approx(0, abs=1e-6)
    assert offset.x * direction.x + offset.y * direction.y > 0
    step = direction * 1e-4 * max(element.bbox.width, element.bbox.height)
    assert element.contains(hit - step) and not element.contains(hit + step)


@pytest.mark.parametrize("move", list(MOVES))
@pytest.mark.parametrize("degrees", ANGLES)
@pytest.mark.parametrize("kind", ["circle", "ellipse"])
def test_circles_and_ellipses_are_exact_under_any_transform(kind, move, degrees) -> None:
    element = MOVES[move](SHAPES[kind]())
    local = element.matrix.inverse().map(*element.at_angle(degrees))
    rx, ry = (20, 20) if kind == "circle" else (35, 12)
    assert ((local.x - 40) / rx) ** 2 + ((local.y - 30) / ry) ** 2 == pytest.approx(1.0, abs=1e-12)


def test_the_compass_points_of_a_circle_are_clean() -> None:
    dial = svg.circle(50, 50, 20)
    assert [dial.at_angle(a) for a in (0, 90, 180, 270)] == [(70, 50), (50, 70), (30, 50), (50, 30)]


def test_angles_take_units_and_angle_objects() -> None:
    dial = svg.circle(0, 0, 10)
    assert dial.at_angle("0.25turn") == dial.at_angle(90) == dial.at_angle(svg.units.Angle(90))


def test_about_aims_from_another_point_and_converts_spaces() -> None:
    doc = svg.Document(200, 200)
    group = doc.add(svg.Group()).translate(100, 0)
    box = group.add(svg.rect(0, 0, 50, 50))
    corner = doc.circle(100, 0, 1)
    assert box.at_angle(45, about=corner.center) == pytest.approx((50, 50))
    assert box.at_angle(0, about=(10, 25)) == (50, 25)


def test_a_ray_that_misses_says_so() -> None:
    with pytest.raises(ValueError, match="misses the outline"):
        svg.line(0, 0, 10, 0).at_angle(90, about=(5, 5))
    with pytest.raises(ValueError, match="misses the outline"):
        svg.rect(0, 0, 10, 10).at_angle(0, about=(20, 5))


def test_text_has_an_outline_to_aim_at() -> None:
    label = svg.text("O", font_size=40)
    hit = label.at_angle(0)
    assert label.bbox.left < hit.x <= label.bbox.right + 1e-6  # type: ignore[union-attr]
