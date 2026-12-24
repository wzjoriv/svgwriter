from __future__ import annotations

import math

import pytest

import svgwriter as svg
from svgwriter import Matrix, Transform
from tests.conftest import make


def close(p, q, tol=1e-9) -> bool:
    return all(math.isclose(a, b, abs_tol=tol) for a, b in zip(p, q, strict=False))


class TestT:
    def test_geometry_stays_local(self) -> None:
        c = svg.Circle(50, 50, 10).translate(5, 0)
        assert c.cx == 50 and str(c.matrix) == "translate(5)"
        assert 'cx="50"' in str(c) and 'transform="translate(5)"' in str(c)

    def test_translates_merge_in_parent_frame(self) -> None:
        c = svg.Circle(0, 0, 1).translate(1, 2).translate(3, 4)
        assert str(c.matrix) == "translate(4 6)"

    def test_assign_and_clear(self) -> None:
        r = svg.Rect(0, 0, 10, 10, transform="scale(2)")
        assert str(r.matrix) == "scale(2)" and r.transform == r.matrix
        r.matrix = None
        assert not r.has("transform")
        r.matrix = Matrix.translate(1)
        assert r.matrix.isclose(Matrix.translate(1)) and str(r.matrix) == "translate(1)"

    def test_t_is_an_immutable_matrix(self) -> None:
        r = svg.Rect(0, 0, 1, 1)
        assert isinstance(r.matrix, Matrix) and r.matrix.is_identity
        with pytest.raises(AttributeError):
            r.matrix.e = 5  # type: ignore[misc]

    def test_composes_into_one_matrix(self) -> None:
        r = svg.Rect(0, 0, 10, 10).translate(5).rotate(90).scale(2).translate(-5)
        assert str(r.matrix).count("(") <= 2 and r.matrix.isclose(
            Matrix.translate(-5) @ Matrix.translate(10, 5) @ Matrix.scale(2) @ Matrix.translate(-10, -5)
            @ Matrix.rotate(90, about=(10, 5)) @ Matrix.translate(5)
        )

    def test_parsed_transform_is_kept_until_changed(self) -> None:
        r = svg.io.parse('<rect transform="translate(1) translate(2)"/>')
        assert str(r.get("transform")) == "translate(1) translate(2)" and r.matrix.isclose("translate(3)")
        r.rotate(0)
        assert str(r.get("transform")) == "translate(3)"

    def test_reset(self) -> None:
        assert not svg.Rect(0, 0, 1, 1).rotate(5).reset().has("transform")


class TestAnchor:
    def test_default_is_bbox_center_and_follows_geometry(self) -> None:
        r = svg.Rect(0, 0, 10, 20)
        assert r.anchor == (5, 10)
        r.width = 30
        assert r.anchor == (15, 10)

    def test_pinned(self) -> None:
        r = svg.Rect(0, 0, 10, 10, anchor=(0, 0))
        assert r.anchor == (0, 0)
        r.anchor = None
        assert r.anchor == (5, 5)

    def test_rotate_about_anchor(self) -> None:
        r = svg.Rect(0, 0, 10, 10).rotate(90)
        assert str(r.matrix) == "rotate(90 5 5)"
        assert close(r.position, (5, 5))

    def test_scale_about_anchor_keeps_position(self) -> None:
        c = svg.Circle(50, 50, 10).scale(2)
        assert close(c.position, (50, 50))
        assert close(c.bbox, (30, 30, 40, 40))

    def test_explicit_pivot(self) -> None:
        c = svg.Circle(10, 0, 1).rotate(90, about=(0, 0))
        assert close(c.position, (0, 10))

    def test_group_anchor_is_children_center(self) -> None:
        g = svg.Group(svg.Rect(0, 0, 10, 10), svg.Rect(20, 0, 10, 10).translate(0, 10))
        assert g.anchor == (15, 10)


class TestFrames:
    def test_parent_translate_ignores_rotation(self) -> None:
        r = svg.Rect(0, 0, 2, 2).rotate(90).translate(10, 0)
        assert close(r.position, (11, 1))

    def test_local_translate_follows_rotation(self) -> None:
        r = svg.Rect(0, 0, 2, 2).rotate(90).translate(10, 0, local=True)
        assert close(r.position, (1, 11))

    def test_local_vs_parent_scale_differ_after_rotation(self) -> None:
        a = svg.Rect(0, 0, 2, 2).rotate(90).scale(3, 1)
        b = svg.Rect(0, 0, 2, 2).rotate(90).scale(3, 1, local=True)
        assert close(a.bbox, (-2, 0, 6, 2)) and close(b.bbox, (0, -2, 2, 6))

    def test_skew(self) -> None:
        r = svg.Rect(0, 0, 2, 2).skew(45)
        box = r.bbox
        assert box is not None
        assert math.isclose(box.width, 4) and close(r.position, (1, 1))

    def test_apply(self) -> None:
        r = svg.Rect(0, 0, 1, 1).apply("translate(1 2)")
        assert str(r.matrix) == "translate(1 2)"


class TestPosition:
    def test_set_position(self) -> None:
        c = svg.Circle(0, 0, 5)
        c.position = (10, 20)
        assert close(c.position, (10, 20)) and str(c.matrix) == "translate(10 20)"

    def test_place_chains(self) -> None:
        assert close(svg.Rect(0, 0, 4, 4).rotate(30).place(0, 0).position, (0, 0))

    def test_no_bbox_bounds_is_none(self) -> None:
        assert svg.Image("a.png").bbox is None and svg.Image("a.png").anchor == (0, 0)

    def test_image_and_use_bboxes(self) -> None:
        assert svg.Image("a.png", 1, 2, 3, 4).bbox == (1, 2, 3, 4)
        doc = svg.Document(10, 10)
        r = doc.define(svg.Rect(0, 0, 2, 2))
        u = doc.add(svg.Use(r, x=5))
        assert u.bbox == (5, 0, 2, 2)


class TestOperators:
    def test_matrix_at_element_is_parent_frame_copy(self) -> None:
        r = svg.Rect(0, 0, 2, 2, fill="red").rotate(90)
        moved = Transform.translate(10) @ r
        assert isinstance(moved, svg.Rect) and moved is not r
        assert close(moved.position, (11, 1)) and close(r.position, (1, 1))

    def test_element_at_matrix_is_local_frame_copy(self) -> None:
        r = svg.Rect(0, 0, 2, 2).rotate(90)
        assert close((r @ Matrix.translate(10)).position, (1, 11))
        assert close((r @ "translate(10)").position, (1, 11))

    def test_times_number_scales_copy(self) -> None:
        c = svg.Circle(5, 5, 1)
        assert close((c * 3).bbox, (2, 2, 6, 6)) and close((2 * c).bbox, (3, 3, 4, 4))
        assert close((c * (2, 1)).bbox, (3, 4, 4, 2))

    def test_times_transform_points_to_at(self) -> None:
        with pytest.raises(TypeError, match="@"):
            _ = svg.Circle(0, 0, 1) * Transform.scale(2)

    def test_junk_rejected(self) -> None:
        with pytest.raises(TypeError):
            _ = svg.Circle(0, 0, 1) @ object()  # type: ignore[operator]
        with pytest.raises(TypeError):
            _ = svg.Circle(0, 0, 1) + (1, "x")  # type: ignore[operator]
        with pytest.raises(ZeroDivisionError):
            _ = svg.Circle(0, 0, 1) / 0
        with pytest.raises(TypeError):
            _ = svg.Circle(0, 0, 1) * "x"  # type: ignore[operator]

    def test_to_path_bakes(self) -> None:
        p = svg.Rect(0, 0, 1, 1, fill="red").translate(2).to_path()
        assert str(p.d) == "M2 0 L3 0 L3 1 L2 1 Z" and not p.has("transform")


class TestPaintServers:
    def test_gradient_t_maps_to_gradient_transform(self) -> None:
        g = svg.LinearGradient().rotate(90)
        assert str(g.get("gradientTransform")) == "rotate(90 0.5 0.5)" and not g.has("transform")

    def test_user_space_anchor(self) -> None:
        g = svg.RadialGradient(cx=10, cy=20, r=5, gradient_units="userSpaceOnUse")
        assert g.anchor == (10, 20)
        lin = svg.LinearGradient(x1=0, y1=0, x2=10, y2=0, gradient_units="userSpaceOnUse")
        assert lin.anchor == (5, 0)

    def test_pattern(self) -> None:
        p = svg.Pattern(x=0, y=0, width=10, height=10).scale(2)
        assert str(p.get("patternTransform")) == "matrix(2 0 0 2 -5 -5)" and p.anchor == (5, 5)

    def test_clip_path(self) -> None:
        cp = svg.ClipPath(svg.Circle(5, 5, 5)).translate(1)
        assert cp.anchor == (5, 5) and str(cp.matrix) == "translate(1)"


def test_path_move_to_draws_and_place_places() -> None:
    p = svg.Path().move_to(0, 0).line_to(10, 0).place(100, 100)
    assert str(p.d) == "M0 0 L10 0" and close(p.position, (100, 100))


def test_path_anchor_follows_edits_unless_pinned() -> None:
    p = svg.Path().move_to(0, 0).line_to(10, 0)
    assert p.anchor == (5, 0)
    p.line_to(10, 20)
    assert p.anchor == (5, 10)
    p.anchor = (0, 0)
    p.line_to(100, 100)
    assert p.anchor == (0, 0)


class TestConciseOutput:
    @pytest.mark.parametrize(
        ("build", "text"),
        [
            (lambda: svg.Rect(0, 0, 10, 10).rotate(90), "rotate(90 5 5)"),
            (lambda: svg.Rect(0, 0, 10, 10).translate(3, 4), "translate(3 4)"),
            (lambda: svg.Rect(0, 0, 10, 10).scale(2, about=(0, 0)), "scale(2)"),
            (lambda: svg.Rect(0, 0, 10, 10).skew(30, about=(0, 0)), "skewX(30)"),
            (lambda: svg.Rect(0, 0, 10, 10).scale(1, -1, about=(0, 0)), "scale(1 -1)"),
            (lambda: svg.Rect(0, 0, 10, 10).rotate(45).rotate(-45), None),
        ],
    )
    def test_shortest_text(self, build, text) -> None:
        el = build()
        assert el.get("transform") is None if text is None else str(el.get("transform")) == text


TRANSFORMABLE_TAGS = {
    "rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "text", "g", "use", "image", "a",
    "switch", "defs", "clipPath", "linearGradient", "radialGradient", "pattern",
}


@pytest.mark.parametrize("tag", sorted(TRANSFORMABLE_TAGS))
def test_every_transformable_element_has_the_methods(tag: str) -> None:
    cls = svg.Element.lookup(tag)
    assert cls is not None and issubclass(cls, svg.elements.Transformable)
    el = make(tag)
    el.translate(1, 2).rotate(10).scale(2).skew(5)
    attribute = {"linearGradient": "gradientTransform", "radialGradient": "gradientTransform",
                 "pattern": "patternTransform"}.get(tag, "transform")
    assert el.has(attribute) and not el.matrix.is_identity


def test_no_other_element_pretends_to_transform() -> None:
    extra = {tag for tag, cls in svg.Element.registered().items() if issubclass(cls, svg.elements.Transformable)}
    assert extra == TRANSFORMABLE_TAGS


class TestArithmetic:
    def test_plus_minus_translate_copies(self) -> None:
        c = svg.Circle(0, 0, 1)
        assert close((c + (3, 4)).position, (3, 4)) and close((c - (3, 4)).position, (-3, -4))
        assert close((c + 2).position, (2, 2)) and close(((1, 1) + c).position, (1, 1))
        assert c.matrix.is_identity

    def test_in_place(self) -> None:
        c = svg.Circle(0, 0, 1)
        same = c
        c += (5, 0)
        c -= (1, 0)
        c *= 2
        c /= 2
        c @= 90
        assert c is same and close(c.position, (4, 0)) and c.bbox == pytest.approx((3, -1, 2, 2))

    def test_at_number_rotates_about_anchor(self) -> None:
        r = svg.Rect(0, 0, 4, 2) @ 90
        assert str(r.matrix) == "rotate(90 2 1)" and r.bbox == pytest.approx((1, -1, 2, 4))

    def test_divide(self) -> None:
        assert (svg.Circle(5, 5, 4) / 2).bbox == pytest.approx((3, 3, 4, 4))
        assert (svg.Circle(5, 5, 4) / (2, 1)).bbox == pytest.approx((3, 1, 4, 8))

    def test_element_operands_keep_their_meaning(self) -> None:
        a, b = svg.Rect(0, 0, 10, 10), svg.Rect(5, 0, 10, 10)
        assert isinstance(a + b, svg.Path) and isinstance(a + svg.Text("t"), svg.Group)
        assert (a - b).exact_bbox == (0, 0, 5, 10)

    def test_path_in_place_offsets(self) -> None:
        p = svg.Path("M0 0 L10 0")
        p -= (1, 1)
        p += (0, 3)
        assert str(p.d) == "M0 0 L10 0" and close(p.position, (4, 2))
        p += svg.Path("M0 5 H1")  # joined as drawn, so mapped into p's own coordinates
        assert str(p.d) == "M0 0 L10 0 M1 3 L2 3"

    def test_group_plus_equals(self) -> None:
        g = svg.Group()
        g += svg.Rect(0, 0, 1, 1)
        g += (10, 0)
        assert len(g) == 1 and close(g.position, (10.5, 0.5))

    def test_numpy_operands(self) -> None:
        np = pytest.importorskip("numpy")
        c = svg.Circle(0, 0, 1) + np.array([2.0, 3.0])
        assert close(c.position, (2, 3))
        assert close((svg.Circle(0, 0, 1) + np.float32(1.5)).position, (1.5, 1.5))
        assert (svg.Circle(0, 0, 1) * np.int64(2)).bbox == pytest.approx((-2, -2, 4, 4))


class TestFlip:
    def test_flip_about_anchor(self) -> None:
        tri = svg.Polygon([(0, 0), (10, 0), (0, 5)]).flip_x()
        assert tri.bbox == pytest.approx((0, 0, 10, 5)) and str(tri.matrix) == "matrix(-1 0 0 1 10 0)"
        assert close(tri.matrix.map(0, 0), (10, 0))
        assert close(svg.Rect(0, 0, 4, 4).flip_y().matrix.map(0, 0), (0, 4))

    def test_flip_twice_is_identity_and_about(self) -> None:
        assert svg.Rect(0, 0, 4, 4).flip_x().flip_x().matrix.is_identity
        assert close(svg.Circle(5, 0, 1).flip_x(about=(0, 0)).position, (-5, 0))

    def test_matrix_flips(self) -> None:
        assert Matrix.flip_x(3).map(1, 7) == (5, 7) and Matrix.flip_y(1).map(4, 0) == (4, 2)


def test_text_rotate_is_the_transform_and_rotate_underscore_is_per_glyph() -> None:
    t = svg.Text("Hi", x=0, y=10, rotate=[5, 10])
    t.rotate(30, about=(0, 0))
    assert str(t.get("transform")) == "rotate(30)" and t.rotate_ == (5, 10)


class TestNumpy:
    def test_polyline_points_are_a_read_only_array(self) -> None:
        np = pytest.importorskip("numpy")
        xs = np.linspace(0, 10, 5)
        line = svg.Polyline(np.column_stack((xs, xs ** 2)))
        assert line.points.shape == (5, 2) and not line.points.flags.writeable
        assert str(line).startswith('<polyline points="0,0 2.5,6.25')
        assert line.bbox == (0, 0, 10, 100)

    def test_points_from_text_and_validation(self) -> None:
        p = svg.Polygon("0,0 4,0 4,3")
        assert p.points.tolist() == [[0, 0], [4, 0], [4, 3]] and p.area == 6
        with pytest.raises(ValueError, match=r"shape \(N, 2\)"):
            svg.Polygon([[1, 2, 3]])
        assert svg.Polygon().points.shape == (0, 2) and svg.Polygon().bbox is None

    def test_parsed_points_become_arrays_and_compare(self) -> None:
        p = svg.io.parse('<polygon points="1,2 3,4"/>')
        assert p.points.tolist() == [[1, 2], [3, 4]]
        assert svg.Polygon([(1, 2), (3, 4)]).attributes == svg.Polygon([(1, 2), (3, 4)]).attributes

    def test_matrix_maps_arrays_batch_and_broadcast(self) -> None:
        np = pytest.importorskip("numpy")
        m = Matrix.rotate(90)
        batch = np.zeros((3, 4, 2)) + [1, 0]
        out = m @ batch
        assert out.shape == (3, 4, 2) and np.allclose(out[..., 0], 0) and np.allclose(out[..., 1], 1)
        assert np.allclose(m @ np.array([1.0, 0.0]), [0, 1])
        with pytest.raises(ValueError, match="last axis"):
            m @ np.zeros((2, 3))

    def test_matrix_array_round_trip(self) -> None:
        np = pytest.importorskip("numpy")
        m = Matrix(1, 2, 3, 4, 5, 6)
        assert np.asarray(m).shape == (3, 3) and Matrix.from_array(np.asarray(m)) == m
        assert Matrix.from_array(np.asarray(m) @ np.asarray(Matrix.translate(1))).isclose(m @ Matrix.translate(1))
        with pytest.raises(ValueError):
            Matrix.from_array(np.eye(4))

    def test_color_array(self) -> None:
        np = pytest.importorskip("numpy")
        assert np.allclose(np.asarray(svg.Color(1, 0.5, 0)), [1, 0.5, 0])
        painted = svg.Rect(0, 0, 1, 1, fill=np.array([0, 0, 1.0])).get("fill")
        assert painted is not None and painted.hex == "#0000ff"


class TestNamedPoints:
    def test_box_edges_and_points(self):
        box = svg.BBox(10, 20, 40, 10)
        assert (box.left, box.right, box.top, box.bottom) == (10, 50, 20, 30)
        assert box.top_left == (10, 20) and box.bottom_right == (50, 30) and box.center == (30, 25)
        assert box.point("left") == box.center_left == (10, 25)
        with pytest.raises(ValueError, match="top_left"):
            box.point("north")

    def test_bbox_is_in_parent_coordinates_for_every_kind(self):
        shapes = [svg.rect(0, 0, 4, 2), svg.circle(1, 1, 1), svg.line(0, 0, 4, 2), svg.path("M0 0 H4 V2")]
        for shape in shapes:
            x, y, width, height = shape.translate(10, 20).local_bbox
            assert shape.bbox == pytest.approx((x + 10, y + 20, width, height))
        assert svg.group(svg.rect(0, 0, 2, 2)).translate(1, 1).bbox == (1, 1, 2, 2)
        assert svg.Image(href="x.png", x=1, y=2, width=3, height=4).scale(2, about=(0, 0)).bbox == (2, 4, 6, 8)
        assert svg.Use(svg.circle(0, 0, 2), x=10, y=20).bbox == (8, 18, 4, 4)
        assert svg.HStack(svg.rect(0, 0, 4, 4), svg.rect(0, 0, 4, 4), gap=2).bbox == (0, 0, 10, 4)
        text_box, first_box = svg.text("Hi", x=0, y=20).bbox, svg.text("Hi", x=0, y=20)[0].bbox
        assert text_box is not None and first_box is not None
        assert text_box.width > 0 and first_box.width > 0
        assert svg.Group().bbox is None

    def test_exact_bbox_hugs_the_curves(self):
        ring = svg.circle(0, 0, 10).rotate(45, about=(0, 0))
        assert ring.exact_bbox == pytest.approx((-10, -10, 20, 20), abs=0.01)
        assert ring.bbox is not None and ring.bbox.width > ring.exact_bbox.width

    def test_place_at_named_point(self):
        r = svg.rect(0, 0, 4, 2).rotate(90)
        r.place(0, 0, at="top_left")
        assert r.matrix.map(*r.local_bbox.top_left) == pytest.approx((0, 0))  # type: ignore[union-attr]
        assert r.bbox is not None and r.bbox == pytest.approx((-2, 0, 2, 4))
        upright = svg.rect(0, 0, 4, 2).scale(2).place(0, 0, at="top_left")
        assert upright.bbox.top_left == pytest.approx((0, 0))  # type: ignore[union-attr]

    def test_align_edges_stack_and_offset(self):
        a = svg.rect(0, 0, 40, 10)
        b = svg.circle(0, 0, 5).align(a, "left")
        assert b.bbox is not None and b.bbox.left == pytest.approx(0) and b.bbox.center.y == pytest.approx(5)
        c = svg.rect(100, 100, 10, 4).align(a, "top", to="bottom", offset=(0, 2))
        assert c.bbox == pytest.approx((15, 12, 10, 4))

    def test_align_to_point_and_groups(self):
        g = svg.group(svg.rect(0, 0, 2, 2), svg.rect(4, 4, 2, 2))
        g.align((10, 10), "center")
        assert g.bbox is not None and g.bbox.center == pytest.approx((10, 10))

    def test_align_on_a_documents_page_or_a_view_box(self):
        page = svg.Document(size="a5")
        card = page.add(svg.rect(0, 0, 40, 20)).align(page, "bottom_right")
        assert card.bbox == pytest.approx((108, 190, 40, 20))
        assert svg.rect(0, 0, 4, 4).align(svg.ViewBox(10, 10, 20, 20), "center").bbox == pytest.approx((18, 18, 4, 4))
        top = svg.rect(0, 0, 4, 4).align(svg.Document(100, 50), "top", to="center").bbox
        assert top is not None and top.top_center == (50, 25)
        with pytest.raises(TypeError, match="need a document with a size"):
            svg.rect(0, 0, 1, 1).align(svg.Document(), "center")

    def test_fit_on_a_documents_page_or_a_view_box(self):
        assert svg.rect(0, 0, 40, 20).fit(svg.Document(100, 50)).bbox == pytest.approx((0, 0, 100, 50))
        page = svg.Document(size="a5")
        card = svg.rect(0, 0, 10, 10).fit(page, at="top")
        assert card.bbox == pytest.approx((0, 0, 148, 148))
        assert svg.rect(0, 0, 4, 2).fit(svg.ViewBox(10, 10, 20, 20)).bbox == pytest.approx((10, 15, 20, 10))
        with pytest.raises(TypeError, match="need a document with a size"):
            svg.rect(0, 0, 1, 1).fit(svg.Document())

    def test_page_position_inside_nested_layouts_is_settled_first(self):
        doc = svg.Document(200, 200)
        inner = svg.rect(0, 0, 10, 10)
        holder = svg.Group(inner)
        doc.add(svg.VStack(svg.rect(0, 0, 10, 10), svg.HStack(svg.rect(0, 0, 3, 3), holder, gap=2), gap=5, padding=7))
        assert inner.page_matrix.map(0, 0) == pytest.approx((12, 22))
        assert inner.to_page((0, 0)) == pytest.approx((12, 22))
        assert inner.from_page((12, 22)) == pytest.approx((0, 0))

    def test_align_rejects_unknown_targets(self):
        with pytest.raises(TypeError, match="align"):
            svg.rect(0, 0, 1, 1).align("x")


class TestPageLengths:
    """Lengths in moves count in the page unit of a physically sized document, added before or after."""

    MOVES = [
        lambda e, u: e.translate(5 * u, 2 * u),
        lambda e, u: e.translate(5 * u).rotate(30).translate(3 * u, 0, local=True),
        lambda e, u: e.rotate(45, about=(2 * u, 1 * u)).scale(2, about=(1 * u, 0)),
        lambda e, u: e.translate(4 * u).skew(20, about=(0, 3 * u)).flip_x(about=(1 * u, 0)),
        lambda e, u: e.translate(3 * u).place(10 * u, 2 * u, at="top_left"),
        lambda e, u: setattr(e.rotate(30), "position", (8 * u, 4 * u)),
        lambda e, u: setattr(e.translate(2 * u), "left", 7 * u),
        lambda e, u: setattr(e.translate(0, 2 * u), "bottom", 9 * u),
        lambda e, u: e.align((2 * u, 3 * u), "top_left", offset=(1 * u, 1 * u)),
        lambda e, u: e.__iadd__((5 * u, 1)),
    ]

    @pytest.mark.parametrize("move", MOVES)
    @pytest.mark.parametrize("before", [True, False])
    def test_millimeters_are_page_units(self, move, before) -> None:
        doc = svg.Document(100 * svg.mm, 50 * svg.mm)
        moved = svg.rect(0, 0, 4, 2)
        if not before:
            doc.add(moved)
        move(moved, svg.mm)
        doc.add(moved)
        expected = svg.rect(0, 0, 4, 2)
        move(expected, 1.0)
        assert moved.matrix.isclose(expected.matrix)
        assert "_page_late" not in moved.__dict__
        assert "Length" not in doc.to_string()

    def test_crash_from_the_audit_is_gone(self) -> None:
        doc = svg.Document(100 * svg.mm, 50 * svg.mm)
        doc.rect(width=20, height=10).translate(5 * svg.mm, 0)
        assert 'transform="translate(5)"' in doc.to_string()

    def test_inches_on_a_millimeter_page_and_pixel_pages(self) -> None:
        doc = svg.Document(size="a4")
        assert str(doc.rect(width=1, height=1).translate(svg.inch(1)).matrix) == "translate(25.4)"
        assert str(svg.Document(100, 50).rect(width=1, height=1).translate(svg.inch(1)).matrix) == "translate(96)"
        assert str(svg.rect(width=1, height=1).translate("1in").matrix) == "translate(96)"

    def test_nested_groups_rescale_when_the_outer_group_joins(self) -> None:
        inner = svg.rect(0, 0, 1, 1).translate(svg.mm(5))
        group = svg.group(inner)
        svg.Document(size="a4").add(group)
        assert str(inner.matrix) == "translate(5)"

    def test_assigning_a_matrix_drops_the_pending_part(self) -> None:
        r = svg.rect(0, 0, 1, 1).translate(svg.mm(5))
        r.matrix = "translate(3)"
        svg.Document(size="a4").add(r)
        assert str(r.matrix) == "translate(3)"

    def test_matrix_constructors_hold_floats(self) -> None:
        m = Matrix.translate(svg.inch(1), svg.px(96))
        assert (m.e, m.f) == (96.0, 96.0) and type(m.e) is float


@pytest.mark.parametrize("empty", [
    pytest.param(lambda: svg.Path(), id="path"),
    pytest.param(lambda: svg.Polyline([]), id="polyline"),
    pytest.param(lambda: svg.Polygon([]), id="polygon"),
    pytest.param(lambda: svg.Group(), id="group"),
    pytest.param(lambda: svg.Text(""), id="text"),
    pytest.param(lambda: svg.A(href="#x"), id="link"),
    pytest.param(lambda: svg.elements.Switch(), id="switch"),
])
def test_nothing_to_measure_gives_no_box(empty) -> None:
    element = empty().translate(5, 5)
    assert element.local_bbox is None
    assert element.bbox is None
    assert element.visual_bbox is None


@pytest.mark.parametrize("shape", [
    pytest.param(lambda: svg.Path("M0 0 L4 2"), id="path"),
    pytest.param(lambda: svg.Polyline([(0, 0), (4, 2)]), id="polyline"),
    pytest.param(lambda: svg.Group(svg.rect(0, 0, 4, 2)), id="group"),
    pytest.param(lambda: svg.rect(0, 0, 4, 2), id="rect"),
    pytest.param(lambda: svg.Line(0, 0, 4, 2), id="line"),
])
def test_measurable_elements_give_a_box(shape) -> None:
    assert shape().local_bbox == svg.BBox(0, 0, 4, 2)


def test_empty_shapes_survive_layout_fit_and_wireframe() -> None:
    doc = svg.Document(20, 20)
    doc.root.add(svg.Path())
    doc.rect(0, 0, 4, 2)
    doc.fit_to_content()
    assert "<path" in str(doc.wireframe())
    stack = svg.HStack(svg.Path(), svg.rect(0, 0, 4, 2), gap=1)
    assert stack.bbox is not None and stack.bbox.width == 4  # nothing to measure takes no slot


@pytest.mark.parametrize("factory", [lambda: svg.rect(0, 0, 40, 20), lambda: svg.circle(5, 5, 10),
                                     lambda: svg.ellipse(0, 0, 30, 10), lambda: svg.text("Fit", font_size=12),
                                     lambda: svg.group(svg.rect(0, 0, 10, 30), svg.circle(20, 0, 5))])
@pytest.mark.parametrize("padding", [0, 8, (4, 12), (1, 2, 3, 4)])
def test_fit_padding_keeps_the_space_clear_inside_the_box(factory, padding):
    box = svg.BBox(0, 0, 200, 120)
    plain, padded = factory().fit(box.inset(padding)), factory().fit(box, padding=padding)
    assert close(padded.bbox, plain.bbox, 1e-6)
    inner = box.inset(padding)
    assert inner.left - 1e-6 <= padded.bbox.left and padded.bbox.right <= inner.right + 1e-6
    assert inner.top - 1e-6 <= padded.bbox.top and padded.bbox.bottom <= inner.bottom + 1e-6


def test_fit_takes_a_document_page_and_a_view_box() -> None:
    doc = svg.Document(200, 100)
    on_page = doc.rect(0, 0, 10, 10).fit(doc, padding=10)
    assert on_page.bbox == svg.BBox(60.0, 10.0, 80.0, 80.0)
    assert svg.rect(0, 0, 10, 10).fit(doc.view_box, padding=10).bbox == on_page.bbox
    viewport = svg.group(svg.Svg(width=40, height=20))[0].fit(doc, padding=(0, 50))
    assert viewport.bbox == svg.BBox(50.0, 25.0, 100.0, 50.0)
    with pytest.raises(TypeError, match="ViewBox, a document"):
        svg.rect(0, 0, 1, 1).fit("page")  # type: ignore[arg-type]
