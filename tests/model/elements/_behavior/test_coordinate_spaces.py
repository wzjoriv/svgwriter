"""Points and edges read from elements remember their coordinate space; placement converts across groups."""

from __future__ import annotations

import pickle

import pytest

import svgwriter as svg
from svgwriter.model.transform import Point


def _close(p: object, q: object) -> bool:
    return all(abs(a - b) < 1e-9 for a, b in zip(p, q, strict=True))  # type: ignore[call-overload]


def _two_groups(second: str = "translate") -> tuple[svg.Document, svg.Group, svg.Group]:
    doc = svg.Document(200, 200)
    g1 = doc.add(svg.Group())
    g1.translate(50, 0).scale(2)
    g2 = doc.add(svg.Group())
    {"translate": lambda: g2.translate(0, 100),
     "rotate": lambda: g2.translate(30, 40).rotate(30),
     "skew": lambda: g2.skew(15, 0).scale(0.5)}[second]()
    return doc, g1, g2


@pytest.mark.parametrize("second", ["translate", "rotate", "skew"])
def test_center_lines_up_on_the_page_across_groups(second: str) -> None:
    _, g1, g2 = _two_groups(second)
    a = g1.add(svg.rect(10, 10))
    b = g2.add(svg.circle(3))
    b.center = a.center
    assert _close(b.to_page(b.center), (60, 10)) and _close(a.to_page(a.center), (60, 10))


@pytest.mark.parametrize("name", ["top_left", "top_center", "center_right", "bottom_left", "bottom_right", "position"])
def test_every_named_point_converts(name: str) -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    b = g2.add(svg.rect(4, 4))
    setattr(b, name, getattr(a, name))
    assert _close(b.to_page(getattr(b, name)), a.to_page(getattr(a, name)))


def test_nested_groups_and_viewbox() -> None:
    doc = svg.Document(100, 100)
    inner = doc.add(svg.Group()).translate(5, 5).add(svg.Group()).scale(3)
    port = doc.add(svg.Svg(x=10, y=10, width=50, height=50, view_box="0 0 5 5"))
    a = inner.add(svg.rect(2, 2))
    b = port.add(svg.rect(1, 1))
    b.center = a.center
    assert _close(b.to_page(b.center), (8, 8))
    a.center = b.center
    assert _close(a.to_page(a.center), (8, 8))


def test_edges_convert_and_stay_floats() -> None:
    _, g1, g2 = _two_groups()
    card = g1.add(svg.rect(10, 10))
    label = g2.add(svg.rect(4, 2))
    gap = card.bottom + 8
    assert isinstance(card.bottom, float) and card.bottom == 10 and gap == 18
    label.top = gap
    assert _close((label.to_page(label.top_center)[1],), (36,))  # 8 units of card's space are 16 on the page
    label.left = card.right
    assert _close((label.to_page(label.top_left)[0],), (70,))


def test_arithmetic_keeps_the_space() -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    b = g2.add(svg.circle(1))
    b.center = a.center + (0, 8)
    assert _close(b.to_page(b.center), (60, 26))
    b.center = (a.top_left + a.bottom_right) / 2
    assert _close(b.to_page(b.center), (60, 10))
    assert repr(a.center) == "Point(x=5.0, y=5.0)" and a.center == (5, 5)


def test_points_of_two_spaces_mixed_are_plain() -> None:
    _, g1, g2 = _two_groups()
    a, b = g1.add(svg.rect(2, 2)), g2.add(svg.rect(2, 2))
    b2 = g2.add(svg.rect(2, 2))
    b2.center = a.center - b.center  # a plain difference: used as b2's own parent coordinates
    assert _close(b2.center, (0, 0))


def test_plain_tuples_keep_parent_coordinates() -> None:
    _, _, g2 = _two_groups()
    b = g2.add(svg.circle(1))
    b.center = (5, 5)
    assert _close(b.center, (5, 5))


def test_same_parent_output_is_unchanged() -> None:
    doc = svg.Document(100, 100)
    a, b = doc.add(svg.rect(10, 10)).translate(3, 4), doc.add(svg.circle(2))
    b.center = a.center
    b.top = a.bottom + 2
    plain = svg.Document(100, 100)
    plain.add(svg.rect(10, 10)).translate(3, 4)
    c = plain.add(svg.circle(2))
    c.center = (8, 9)
    c.top = 16
    assert doc.to_string() == plain.to_string()


def test_align_across_groups() -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    b = g2.add(svg.rect(4, 4)).align(a, "top", to="bottom")
    assert _close(b.to_page(b.top_center), a.to_page(a.bottom_center))


def test_to_page_from_page_round_trip() -> None:
    _, _, g2 = _two_groups("rotate")
    r = g2.add(svg.rect(4, 4)).translate(3, 1)
    for p in [(0, 0), (1.5, -2), (10, 7)]:
        assert _close(r.from_page(r.to_page(p)), p)
    assert _close(r.page_matrix.map(1, 2), r.to_page((1, 2)))
    assert _close(g2.from_page(r.to_page(r.center)), r.center)


def test_to_page_result_lands_where_assigned() -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    b = g2.add(svg.circle(1))
    b.center = a.to_page((0, 0))
    assert _close(b.to_page(b.center), (50, 0))


def _at(x: object, y: object) -> tuple[float, float]:
    assert isinstance(x, float) and isinstance(y, float)
    return x, y


def test_line_between_groups_converts_when_added() -> None:
    doc, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    c = g2.add(svg.circle(1)).translate(30, 0)
    link = doc.line(a.center_right, c.center_left)
    assert _close(link.to_page(_at(link.x1, link.y1)), (70, 10))
    assert _close(link.to_page(_at(link.x2, link.y2)), (29, 100))
    inside = g2.add(svg.line(a.center, a.center + (5, 0)))
    assert _close(inside.to_page(_at(inside.x1, inside.y1)), (60, 10))
    assert _close(inside.to_page(_at(inside.x2, inside.y2)), (70, 10))


@pytest.mark.parametrize("make", [lambda p: svg.circle(p, 2), lambda p: svg.ellipse(p, 2, 1),
                                  lambda p: svg.rect(p, 2, 2)])
def test_centered_shapes_from_points_convert_when_added(make: object) -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    shape = g2.add(make(a.center))  # type: ignore[operator]
    attrs = ("x", "y") if shape.tag == "rect" else ("cx", "cy")
    assert _close(shape.to_page(tuple(float(getattr(shape, n)) for n in attrs)), (60, 10))


def test_same_space_line_writes_the_given_numbers() -> None:
    doc = svg.Document(100, 100)
    a = doc.add(svg.rect(10, 10))
    assert doc.line(a.center, a.bottom_right).to_string().rstrip().endswith('<line x1="5" y1="5" x2="10" y2="10"/>')


def test_points_pickle_as_plain_points() -> None:
    _, g1, _ = _two_groups()
    p = g1.add(svg.rect(2, 2)).center
    back = pickle.loads(pickle.dumps(p))
    assert type(back) is Point and back == p


def test_component_save_and_reopen_unaffected() -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    star = g2.add(svg.paths.Star(0, 0, 8, 4, 5))
    star.center = a.center
    doc = star.root
    text = doc.to_string()
    back = svg.Document.from_string(text)
    assert back.to_string() == text


@pytest.mark.parametrize("corner", ["center", "top_left", "bottom_right", "center_left"])
def test_bbox_points_convert(corner: str) -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    b = g2.add(svg.rect(4, 4))
    setattr(b, corner, getattr(a.bbox, corner))
    assert _close(b.to_page(getattr(b, corner)), a.to_page(getattr(a, corner)))
    assert repr(a.bbox) == "BBox(x=0.0, y=0.0, width=10.0, height=10.0)"


def test_bbox_edges_and_other_boxes_convert() -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    b = g2.add(svg.rect(4, 4))
    assert a.bbox is not None and a.exact_bbox is not None and a.visual_bbox is not None
    b.top = a.bbox.bottom
    assert _close((b.to_page(b.top_center)[1],), (20,))
    b.center = a.exact_bbox.center
    assert _close(b.to_page(b.center), (60, 10))
    b.center = a.visual_bbox.center
    assert _close(b.to_page(b.center), (60, 10))


def test_path_commands_convert_when_parented_and_when_added() -> None:
    doc, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    early = g2.add(svg.path().move_to(0, 0))
    early.translate(5, 5)
    early.line_to(a.center).curve_to(a.top_left, a.top_right, a.bottom_right)
    late = svg.path().move_to(a.center).quad_to(a.top_left, a.bottom_right).arc_to(1, 1, a.center)
    g2.add(late)
    for path, points in ((early, [a.center, a.top_left, a.top_right, a.bottom_right]),
                         (late, [a.center, a.top_left, a.bottom_right, a.center])):
        want = [a.to_page(p) for p in points]
        got = [path.to_page(p) for p in _command_points(path)][-len(want):]
        assert all(_close(g, w) for g, w in zip(got, want, strict=True))


def _command_points(path: svg.Path) -> list[tuple[float, float]]:
    found = []
    for command in path.d:
        for x_name, y_name in (("x1", "y1"), ("x2", "y2"), ("x", "y")):
            if hasattr(command, x_name):
                found.append((float(getattr(command, x_name)), float(getattr(command, y_name))))
    return found


def test_polyline_shapes_text_and_functions_convert_when_added() -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    poly = g2.add(svg.polyline([a.top_left, a.bottom_right]))
    assert _close(poly.to_page(tuple(poly.points[1])), (70, 20))
    star = g2.add(svg.paths.Star(a.center, 6, 3))
    assert _close(star.to_page((star.cx, star.cy)), (60, 10))
    polygon = g2.add(svg.paths.RegularPolygon(a.center, 5, sides=6))  # pyright: ignore[reportArgumentType]
    params = polygon.to_params()
    assert _close(polygon.to_page((params["cx"], params["cy"])), (60, 10))
    arrow = g2.add(svg.paths.Arrow(a.center, a.bottom_right))
    params = arrow.to_params()
    assert _close(arrow.to_page((params["x2"], params["y2"])), (70, 20))
    dot = g2.add(svg.paths.dot(a.center))
    assert _close(dot.to_page(_at(dot.cx, dot.cy)), (60, 10))


def test_reopened_shape_component_keeps_converted_parameters() -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    g2.add(svg.paths.RegularPolygon(a.center, 5, sides=6))
    text = g2.root.to_string()
    assert svg.Document.from_string(text).to_string() == text


def test_same_space_paths_and_relative_offsets_write_the_given_numbers() -> None:
    doc = svg.Document(100, 100)
    a = doc.add(svg.rect(10, 10))
    path = doc.add(svg.path().move_to(a.center).line_to(a.bottom_right).line_to(a.center, relative=True))
    assert str(path.d) == "M5 5 L10 10 l5 5"


def test_view_box_in_svg_spelling_names_the_parameter() -> None:
    with pytest.raises(TypeError) as raised:
        svg.Svg(viewBox="0 0 10 10")
    assert str(raised.value) == "Svg() got viewBox='0 0 10 10'; use view_box='0 0 10 10'"
    assert svg.Svg(view_box="0 0 10 10").view_box == svg.ViewBox(0, 0, 10, 10)


def test_place_takes_a_point_and_converts_its_space() -> None:
    _, g1, g2 = _two_groups()
    a = g1.add(svg.rect(10, 10))
    b = g2.add(svg.rect(4, 4))
    b.place(a.center)
    assert _close(b.to_page(b.position), (60, 10))
    b.place(a.top_left, at="top_left")
    assert _close(b.to_page(b.top_left), (50, 0))
    assert _close(b.place((1, 2)).position, (1, 2)) and _close(b.place(3, 4).position, (3, 4))


@pytest.mark.parametrize("args", [((1, 2), 3), (1,)])
def test_place_rejects_a_wrong_count(args: tuple[object, ...]) -> None:
    with pytest.raises(TypeError, match="one point or two numbers"):
        svg.rect(2, 2).place(*args)  # type: ignore[call-overload]
