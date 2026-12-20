from __future__ import annotations

import math

import pytest

import svgwriter as svg
from svgwriter._internal._pathbuilder import PathBuilder
from svgwriter.errors import PathSyntaxError
from svgwriter.model.pathdata import (
    ArcTo,
    BBox,
    ClosePath,
    CurveTo,
    HLineTo,
    LineTo,
    MoveTo,
    PathData,
    QuadTo,
    SmoothCurveTo,
    SmoothQuadTo,
    VLineTo,
    endpoint_to_center,
    parse_path,
)
from svgwriter.model.transform import Point

ALL_COMMANDS = "M10,20 l5-5 h3 v.5.5 C1 2 3 4 5 6 s1 1 2 2 Q1 1 2 2 t3 3 a5 5 30 1 0 10 10 z m1 1 2 2 L4 4 H1 V2 c1 1 1 1 1 1 S1 1 1 1 q1 1 1 1 T1 1 A1 1 0 0 1 3 3 Z"


def test_parse_all_command_types() -> None:
    kinds = {type(c) for c in parse_path(ALL_COMMANDS)}
    assert kinds == {MoveTo, LineTo, HLineTo, VLineTo, CurveTo, SmoothCurveTo, QuadTo, SmoothQuadTo, ArcTo, ClosePath}


def test_implicit_lineto_after_moveto() -> None:
    commands = parse_path("m1 1 2 2 3 3")
    assert commands == [MoveTo(1, 1, relative=True), LineTo(2, 2, relative=True), LineTo(3, 3, relative=True)]


def test_compact_arc_flags() -> None:
    (arc,) = parse_path("M0 0a5 5 0 1010 10")[1:]
    assert arc == ArcTo(5, 5, 0, True, False, 10, 10, relative=True)


def test_number_forms() -> None:
    d = PathData("M-1.5e1-.5L.5.5")
    assert d[0] == MoveTo(-15, -0.5)
    assert d[1] == LineTo(0.5, 0.5)


@pytest.mark.parametrize("bad", ["L1 1", "M1", "M1 1 X", "M0 0 A1 1 0 2 0 1 1", "M 0 0 L 1"])
def test_syntax_errors(bad: str) -> None:
    with pytest.raises(PathSyntaxError):
        PathData(bad)


def test_empty() -> None:
    assert len(PathData("")) == 0
    assert PathData("").bbox is None


def test_serialize_round_trip() -> None:
    d = PathData(ALL_COMMANDS)
    assert PathData(str(d)) == d
    assert PathData(d.svg_value(compact=True)) == d


def test_compact_form() -> None:
    d = PathData("M10 20 L30 40 L50 60 l-1 -0.5 Z")
    assert d.svg_value(compact=True) == "M10 20 30 40 50 60l-1-.5Z"


def test_to_absolute() -> None:
    d = PathData("M10 10 h10 v10 l-5 5 z m5 5 c1 1 2 2 3 3")
    assert str(d.to_absolute()) == "M10 10 H20 V20 L15 25 Z M15 15 C16 16 17 17 18 18"


def test_normalize_reflects_smooth_controls() -> None:
    d = PathData("M0 0 C0 10 10 10 10 0 S20 -10 20 0").normalize()
    assert d[2] == CurveTo(10, -10, 20, -10, 20, 0)
    q = PathData("M0 0 Q5 10 10 0 T20 0").normalize()
    assert q[2] == QuadTo(15, -10, 20, 0)


def test_bbox_lines_and_curves() -> None:
    assert PathData("M0 0 h10 v10 z").bbox == BBox(0, 0, 10, 10)
    bbox = PathData("M0 0 Q5 10 10 0").bbox
    assert bbox is not None
    assert bbox.height == pytest.approx(5, abs=0.05)


@pytest.mark.parametrize(("d", "expected"), [
    ("M0 0 Q5 10 10 0", (0, 0, 10, 5)),
    ("M0 0 C0 -10 10 -10 10 0", (0, -7.5, 10, 7.5)),
    ("M0 0 C10 0 0 0 10 0", (0, 0, 10, 0)),
    ("M0 0 A5 5 0 0 1 10 0", (0, -5, 10, 5)),
    ("M0 0 A5 5 0 1 1 0 10", (0, 0, 5, 10)),
    ("M5 0 A5 5 0 1 1 0 5", (0, 0, 10, 10)),
    ("M0 0 A10 5 90 0 1 0 20", (0, 0, 5, 20)),
])
def test_bbox_is_exact(d: str, expected: tuple[float, float, float, float]) -> None:
    box = PathData(d).bbox
    assert box is not None
    assert (box.x, box.y, box.width, box.height) == pytest.approx(expected, abs=1e-9)


def test_bbox_matches_dense_samples() -> None:
    data = PathData("M3 4 C40 -30 -20 60 50 10 Q90 -40 70 30 A20 35 30 1 0 10 40 Z")
    box = data.bbox
    dense = svg.path(str(data)).exact_bbox
    assert box is not None
    assert (box.x, box.y, box.width, box.height) == pytest.approx(tuple(dense), abs=1e-3)


def test_arc_center_conversion() -> None:
    arc = endpoint_to_center(Point(0, 0), Point(10, 0), 5, 5, 0, False, True)
    assert arc is not None
    assert (arc.cx, arc.cy) == pytest.approx((5, 0))
    assert abs(arc.sweep) == pytest.approx(math.pi)
    assert arc.at(1) == pytest.approx(Point(10, 0))
    mid = arc.at(0.5)
    assert mid.y == pytest.approx(-5)


def test_arc_radius_scaling_and_degenerate() -> None:
    arc = endpoint_to_center(Point(0, 0), Point(10, 0), 1, 1, 0, False, False)
    assert arc is not None and arc.rx == pytest.approx(5)
    assert endpoint_to_center(Point(0, 0), Point(0, 0), 1, 1, 0, False, False) is None
    assert endpoint_to_center(Point(0, 0), Point(1, 0), 0, 1, 0, False, False) is None


def test_circle_bbox_via_path() -> None:
    bbox = svg.path().circle(50, 50, 10).d.bbox
    assert bbox is not None
    assert (bbox.x, bbox.y, bbox.width, bbox.height) == pytest.approx((40, 40, 20, 20), abs=0.1)


def test_builder_chaining_and_relative() -> None:
    b = PathBuilder((0, 0)).line_to(10, 0).vertical_to(5, relative=True).horizontal_to(-10, relative=True)
    b.curve_to(1, 1, 2, 2, 3, 3).smooth_curve_to(4, 4, 5, 5).quad_to(6, 6, 7, 7).smooth_quad_to(8, 8).close()
    assert str(b) == "M0 0 L10 0 v5 h-10 C1 1 2 2 3 3 S4 4 5 5 Q6 6 7 7 T8 8 Z"
    assert b.current_point == Point(0, 0)
    assert len(b) == 9


def test_path_regular_polygon() -> None:
    d = svg.path().regular_polygon(0, 0, 10, 4).d
    assert len(d) == 5
    assert d[0].end_point(Point(0, 0), Point(0, 0)) == pytest.approx(Point(0, -10))
    with pytest.raises(ValueError):
        svg.path().regular_polygon(0, 0, 1, 2)


def test_pathdata_sequence_protocol() -> None:
    d = PathData("M0 0 L1 1 L2 2")
    assert isinstance(d[1:], PathData)
    assert d + PathData([ClosePath()]) == PathData("M0 0 L1 1 L2 2 Z")
    assert hash(d) == hash(PathData("M0 0 L1 1 L2 2"))
    assert repr(d) == "PathData('M0 0 L1 1 L2 2')"


class TestFluentPath:
    def test_chain(self) -> None:
        p = svg.path(stroke="red").move_to(110, 90).line_to(120, 90).curve_to(1, 2, 3, 4, 5, 6).close()
        assert str(p.d) == "M110 90 L120 90 C1 2 3 4 5 6 Z" and p.get("stroke") is not None

    def test_every_command(self) -> None:
        p = (svg.Path().move_to(0, 0).horizontal_to(5).vertical_to(5, relative=True).smooth_curve_to(1, 1, 2, 2)
             .quad_to(1, 1, 2, 2).smooth_quad_to(3, 3).arc_to(2, 1, 9, 9, rotation=30, large=True, clockwise=False))
        assert str(p.d) == "M0 0 H5 v5 S1 1 2 2 Q1 1 2 2 T3 3 A2 1 30 1 0 9 9"

    def test_extends_existing_data(self) -> None:
        assert str(svg.Path("M0 0").line_to(1, 1).d) == "M0 0 L1 1"


class TestNodes:
    def test_nodes_cover_controls_and_widen_h_v(self) -> None:
        d = PathData("M0 0 h10 v5 C1 2 3 4 5 6 S7 8 9 10 Q1 1 2 2 T3 3 A1 1 0 0 1 4 4 Z")
        assert d.nodes.shape == (12, 2)
        assert str(d.with_nodes(d.nodes)) == "M0 0 L10 0 L10 5 C1 2 3 4 5 6 S7 8 9 10 Q1 1 2 2 T3 3 A1 1 0 0 1 4 4 Z"

    def test_relative_input_becomes_absolute(self) -> None:
        assert PathData("m1 1 l2 0").nodes.tolist() == [[1, 1], [3, 1]]

    def test_broadcast_edits(self) -> None:
        p = svg.Path("M0 0 L10 0 L10 10")
        p.nodes = p.nodes * [2, 1]
        p.nodes = p.nodes + 1
        p.nodes = p.nodes + [[0, 0], [0, 0], [5, 5]]
        assert str(p.d) == "M1 1 L21 1 L26 16"

    def test_shape_mismatch(self) -> None:
        with pytest.raises(ValueError, match=r"\(2, 2\)"):
            svg.Path("M0 0 L1 1").nodes = [[0, 0]]

    def test_empty(self) -> None:
        assert svg.Path().nodes.shape == (0, 2)


def test_a_parsed_path_in_error_keeps_the_commands_before_the_error():
    doc = svg.Document.from_string('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0 h25 a25,25 0 6 0 -25,25 z"/>'
                                   '<path d="M0 0 a25,25 0 1125,25 z"/></svg>')
    bad, compact = doc.root[0], doc.root[1]
    assert str(bad.d) == "M0 0 h25" and len(compact.d) == 3
    doc.rasterize()  # draws instead of raising
    with pytest.raises(PathSyntaxError):
        svg.Path("M0 0 a25,25 0 6 0 -25,25")


@pytest.mark.parametrize(("spelled", "name"), [("centre", "center"), ("middle", "center"), ("top_centre", "top_center"),
                                               ("bottom_middle", "bottom_center")])
def test_center_and_middle_read_as_center(spelled, name):
    box = BBox(0, 0, 4, 2)
    assert box.point(spelled) == box.point(name)
    rect = svg.rect(0, 0, 4, 2)
    rect.anchor = spelled
    assert rect.anchor == box.point(name)
    assert svg.rect(0, 0, 4, 2).fit((8, 8), at=spelled).bbox == svg.rect(0, 0, 4, 2).fit((8, 8), at=name).bbox


def test_normalize_is_kept_and_a_moved_path_is_already_normal() -> None:
    data = PathData("M0 0 h10 v5 s5 5 10 0")
    normal = data.normalize()
    assert data.normalize() is normal
    assert normal.normalize() is normal
    assert normal == PathData(str(normal)).normalize()
    moved = data.transformed(svg.Matrix.translate(3, 4))
    assert moved.normalize() is moved
    assert moved == normal.transformed(svg.Matrix.translate(3, 4))
