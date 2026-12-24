from __future__ import annotations

import math

import pytest

import svgwriter as svg


def box(element):
    b = element.bbox
    return tuple(round(v, 6) for v in (b.x, b.y, b.width, b.height))


@pytest.fixture
def frame():
    return svg.rect(0, 0, 40, 20)


class TestSides:
    @pytest.mark.parametrize(("align", "x"), [("center", 15.0), ("left", 0.0), ("right", 30.0)])
    def test_below(self, frame, align, x) -> None:
        assert box(svg.rect(0, 0, 10, 4).below(frame, gap=8, align=align)) == (x, 28.0, 10.0, 4.0)

    @pytest.mark.parametrize(("align", "x"), [("center", 15.0), ("left", 0.0), ("right", 30.0)])
    def test_above(self, frame, align, x) -> None:
        assert box(svg.rect(0, 0, 10, 4).above(frame, gap=2, align=align)) == (x, -6.0, 10.0, 4.0)

    @pytest.mark.parametrize(("align", "y"), [("center", 8.0), ("top", 0.0), ("bottom", 16.0)])
    def test_right_of(self, frame, align, y) -> None:
        assert box(svg.rect(0, 0, 10, 4).right_of(frame, gap=5, align=align)) == (45.0, y, 10.0, 4.0)

    @pytest.mark.parametrize(("align", "y"), [("center", 8.0), ("top", 0.0), ("bottom", 16.0)])
    def test_left_of(self, frame, align, y) -> None:
        assert box(svg.rect(0, 0, 10, 4).left_of(frame, gap=5, align=align)) == (-15.0, y, 10.0, 4.0)

    def test_chains_and_defaults_touch(self, frame) -> None:
        r = svg.rect(0, 0, 10, 4)
        assert r.below(frame).right_of(frame) is r
        assert box(r) == (40.0, 8.0, 10.0, 4.0)

    def test_takes_a_box(self) -> None:
        assert box(svg.rect(0, 0, 2, 2).below(svg.BBox(0, 0, 10, 10), gap=1)) == (4.0, 11.0, 2.0, 2.0)

    def test_across_spaces(self) -> None:
        doc = svg.Document(200, 200)
        frame = doc.add(svg.Group()).translate(50, 0).scale(2).add(svg.rect(0, 0, 10, 10))
        note = doc.add(svg.rect(0, 0, 4, 4)).below(frame, gap=3)
        assert box(note) == (58.0, 23.0, 4.0, 4.0)

    @pytest.mark.parametrize("method", ["below", "above"])
    def test_rejects_cross_axis_choice(self, frame, method) -> None:
        with pytest.raises(ValueError, match="align="):
            getattr(svg.rect(0, 0, 1, 1), method)(frame, align="top")

    def test_rejects_unknown_choice(self, frame) -> None:
        with pytest.raises(ValueError, match="'upper'"):
            svg.rect(0, 0, 1, 1).right_of(frame, align="upper")  # type: ignore[arg-type]

    @pytest.mark.parametrize(("method", "word"), [("below", "middle"), ("above", "centre"), ("right_of", "middle"),
                                                  ("left_of", "centre")])
    def test_middle_and_centre_mean_center(self, frame, method, word) -> None:
        assert box(getattr(svg.rect(0, 0, 2, 2), method)(frame, align=word)) == \
            box(getattr(svg.rect(0, 0, 2, 2), method)(frame, align="center"))

    def test_baseline_needs_text(self, frame) -> None:
        with pytest.raises(ValueError, match="no text"):
            svg.text("a", font_size=10).right_of(frame, align="baseline")


class TestBaselinePoints:
    def test_text_points_sit_on_the_baseline(self) -> None:
        t = svg.text("Hello", x=10, y=30, font_size=12)
        b = t.bbox
        assert not b.empty
        assert t.baseline_left == (b.x, 30.0)
        assert t.baseline_center.x == pytest.approx(b.x + b.width / 2)
        assert t.baseline_right == (b.x + b.width, 30.0)

    @pytest.mark.parametrize("name", ["baseline_left", "baseline_center", "baseline_right"])
    def test_settable(self, name) -> None:
        t = svg.text("Hello", font_size=12)
        setattr(t, name, (100, 50))
        assert tuple(getattr(t, name)) == pytest.approx((100, 50))

    def test_follows_transform(self) -> None:
        t = svg.text("Hi", x=0, y=10, font_size=10).translate(0, 5)
        assert t.baseline_left.y == pytest.approx(15)

    def test_text_block_uses_first_line(self) -> None:
        block = svg.TextBlock("one two three four five", width=40, font_size=10, padding=4)
        first = block.baseline_left.y
        assert 4 < first < 4 + 10 * 1.2
        block.baseline_left = (0, 100)
        assert block.baseline_left.y == pytest.approx(100)
        assert not block.bbox.empty and block.bbox.y == pytest.approx(100 - first)

    def test_lines_up_baselines_side_by_side(self) -> None:
        name = svg.text("Name", x=0, y=20, font_size=12)
        value = svg.text("42", font_size=24).right_of(name, gap=6, align="baseline")
        assert value.baseline_left.y == pytest.approx(name.baseline_left.y)
        value_box, name_box = value.bbox, name.bbox
        assert not value_box.empty and not name_box.empty
        assert value_box.x == pytest.approx(name_box.x + name_box.width + 6)

    def test_names_work_as_pivots_and_in_align(self) -> None:
        t = svg.text("Hi", x=0, y=10, font_size=10)
        t.anchor = "baseline_center"
        assert t.anchor.y == pytest.approx(10)
        u = svg.text("Yo", font_size=20).align(t, "baseline_left")
        assert u.baseline_left == pytest.approx(tuple(t.baseline_left))

    def test_not_on_shapes(self) -> None:
        assert not hasattr(svg.rect(0, 0, 1, 1), "baseline_left")


class TestLineLength:
    @pytest.mark.parametrize(("angle", "end"), [(None, (40, 0)), (0, (40, 0)), (90, (0, 40)),
                                                (180, (-40, 0)), (45, (40 / math.sqrt(2), 40 / math.sqrt(2)))])
    def test_from_origin(self, angle, end) -> None:
        line = svg.line(length=40, angle=angle)
        assert (line.x1, line.y1) == (0, 0)
        assert (line.x2, line.y2) == pytest.approx(end)

    def test_from_a_start(self) -> None:
        line = svg.line((5, 5), length=10)
        assert (line.x1, line.y1, line.x2, line.y2) == (5, 5, 15, 5)

    def test_placed_by_points(self) -> None:
        rule = svg.line(length=60)
        rule.center = (100, 50)
        assert box(rule) == (70.0, 50.0, 60.0, 0.0)

    def test_rejects_both_ends(self) -> None:
        with pytest.raises(TypeError, match="not both"):
            svg.line(0, 0, 10, 10, length=5)

    def test_angle_needs_length(self) -> None:
        with pytest.raises(TypeError, match="only with length"):
            svg.line(angle=30)


class TestNestedSvgPoints:
    @pytest.fixture
    def view(self):
        return svg.Document(100, 100).add(svg.Svg(x=10, y=10, width=20, height=10))

    def test_readable(self, view) -> None:
        assert view.top_left == (10, 10)
        assert view.center == (20, 15)
        assert view.bottom_right == (30, 20)
        assert (view.left, view.top, view.right, view.bottom) == (10, 10, 30, 20)

    @pytest.mark.parametrize("name", ["center", "top_left", "top_center", "top_right", "center_left",
                                      "center_right", "bottom_left", "bottom_center", "bottom_right"])
    def test_settable(self, view, name) -> None:
        setattr(view, name, (60, 70))
        assert getattr(view, name) == (60, 70)
        assert "transform" not in str(view)

    def test_edges_settable(self, view) -> None:
        view.right = 50
        view.top = 0
        assert (view.x, view.y) == (30, 0)

    def test_place_align_and_sides(self, view) -> None:
        doc = view.parent
        frame = doc.add(svg.rect(0, 0, 40, 20))
        assert view.place(0, 0).top_left == (0, 0)
        assert box(view.below(frame, gap=4, align="left")) == (0.0, 24.0, 20.0, 10.0)
        assert box(svg.rect(0, 0, 4, 4).right_of(view, gap=1, align="top")) == (21.0, 24.0, 4.0, 4.0)

    def test_follows_a_scaled_parent(self) -> None:
        doc = svg.Document(200, 200)
        frame = doc.add(svg.Group()).scale(2).add(svg.rect(0, 0, 10, 10))
        view = doc.add(svg.Svg(width=4, height=4))
        view.top_left = frame.bottom_left
        assert (view.x, view.y) == (0, 20)


def _box(element: svg.Element | None) -> svg.BBox:
    assert isinstance(element, svg.types.Drawable)
    box = element.bbox
    assert not box.empty
    return box


class TestKeep:
    def test_align_keep_follows(self) -> None:
        doc = svg.Document(200, 200)
        base, note = doc.rect(0, 0, 40, 20), doc.rect(0, 0, 10, 10)
        note.align(base, "center_left", to="center_right", offset=(5, 0), keep=True)
        base.translate(30, 40)
        assert _box(note).x == 75 and _box(note).center.y == 50

    def test_placers_keep(self) -> None:
        doc = svg.Document(200, 200)
        base, tag = doc.rect(0, 0, 40, 20), doc.rect(0, 0, 10, 10)
        tag.below(base, gap=4, keep=True)
        base.width = 80
        doc.to_string()
        assert _box(tag).center.x == 40 and _box(tag).y == 24

    def test_snapshot_places_kept_elements_first(self) -> None:
        doc = svg.Document(200, 200)
        base, tag = svg.rect(0, 0, 40, 20), svg.rect(0, 0, 10, 10, id="tag")
        tag.right_of(base, gap=4, keep=True)
        doc.add(base.translate(50, 50))
        doc.add(tag)
        placed = doc.snapshot(0).get_element_by_id("tag")
        assert placed is not None
        assert placed.bbox.x == 94

    def test_place_keep_with_an_offset_point(self) -> None:
        doc = svg.Document(200, 200)
        base, dot = doc.rect(0, 0, 40, 20), doc.circle(0, 0, 2)
        dot.place(base.bottom_right + (3, 1), keep=True)
        base.translate(10, 10)
        assert dot.position == (53, 31)

    def test_place_keep_needs_a_point_read_from_an_element(self) -> None:
        with pytest.raises(TypeError, match="keep=True"):
            svg.Document(10, 10).circle(0, 0, 1).place(5, 5, keep=True)
        with pytest.raises(TypeError, match="keep=True"):
            svg.rect(0, 0, 1, 1).align((5, 5), keep=True)

    def test_placing_again_stops_following(self) -> None:
        doc = svg.Document(200, 200)
        base, note = doc.rect(0, 0, 40, 20), doc.rect(0, 0, 10, 10)
        note.right_of(base, keep=True)
        note.place(100, 100)
        base.translate(0, 50)
        assert note.position == (100, 100)

    def test_cycles_raise_and_leave_no_follower(self) -> None:
        doc = svg.Document(200, 200)
        a, b = doc.rect(0, 0, 10, 10), doc.rect(0, 0, 10, 10)
        b.right_of(a, keep=True)
        with pytest.raises(svg.errors.FollowCycleError, match="follows itself"):
            a.right_of(b, keep=True)
        b.translate(0, 0)
        a.translate(20, 0)
        assert _box(b).x == 30

    def test_chains_settle_in_order(self) -> None:
        doc = svg.Document(300, 100)
        a, b, c = doc.rect(0, 0, 10, 10), doc.rect(0, 0, 10, 10), doc.rect(0, 0, 10, 10)
        c.right_of(b, gap=5, keep=True)
        b.right_of(a, gap=5, keep=True)
        a.translate(100, 0)
        doc.to_string()
        assert (_box(b).x, _box(c).x) == (115, 130)


class TestAlignWords:
    @pytest.mark.parametrize(("method", "word", "side"), [("below", "start", "left"), ("below", "end", "right"),
                                                          ("above", "start", "left"), ("above", "end", "right"),
                                                          ("right_of", "start", "top"), ("right_of", "end", "bottom"),
                                                          ("left_of", "start", "top"), ("left_of", "end", "bottom")])
    def test_start_and_end_are_the_sides_across(self, frame, method, word, side) -> None:
        by_word = getattr(svg.rect(0, 0, 10, 4), method)(frame, gap=3, align=word)
        by_side = getattr(svg.rect(0, 0, 10, 4), method)(frame, gap=3, align=side)
        assert box(by_word) == box(by_side)

    def test_the_same_words_as_a_stack(self, frame) -> None:
        tag = svg.rect(0, 0, 10, 4).below(frame, align="end")
        column = svg.VStack(svg.rect(0, 0, 40, 20), svg.rect(0, 0, 10, 4), align="end")
        assert tag.bbox.right == frame.bbox.right and column[1].bbox.right == column[0].bbox.right  # type: ignore[union-attr]

    @pytest.mark.parametrize(("method", "wrong"), [("right_of", "left"), ("below", "bottom")])
    def test_a_side_of_the_other_axis_says_so(self, frame, method, wrong) -> None:
        with pytest.raises(ValueError, match=rf"{method}\(\) takes align=.*not '{wrong}', which is a"):
            getattr(svg.rect(0, 0, 1, 1), method)(frame, align=wrong)


SHAPES = {"rect": lambda: svg.rect(0, 0, 40, 10), "circle": lambda: svg.circle(5, 5, 8),
          "ellipse": lambda: svg.ellipse(0, 0, 20, 6), "path": lambda: svg.path("M0 0 L30 0 L20 15 Z"),
          "text": lambda: svg.text("Tilt", font_size=12),
          "group": lambda: svg.group(svg.rect(0, 0, 10, 10), svg.circle(30, 0, 4))}
TURNS = {"rotate30": lambda e: e.rotate(30), "rotate90": lambda e: e.rotate(90), "rotate-135": lambda e: e.rotate(-135),
         "skew": lambda e: e.skew(20, 0), "flip": lambda e: e.flip_x()}


class TestPlaceAtOnTurnedElements:
    @pytest.mark.parametrize("shape", list(SHAPES))
    @pytest.mark.parametrize("turn", list(TURNS))
    @pytest.mark.parametrize("name", ["top_left", "bottom_right", "top", "center_left", "center"])
    def test_the_named_point_of_the_element_itself_lands(self, shape, turn, name) -> None:
        element = TURNS[turn](SHAPES[shape]())
        element.place((100, 50), at=name)
        drawn = element.matrix.map(*element.local_bbox.point(name))
        assert drawn == pytest.approx((100, 50))

    @pytest.mark.parametrize("shape", list(SHAPES))
    @pytest.mark.parametrize("name", ["top_left", "bottom_right", "top", "center"])
    def test_upright_elements_still_use_their_bbox(self, shape, name) -> None:
        element = SHAPES[shape]().translate(7, -3).scale(2)
        element.place(100, 50, at=name)
        assert element.bbox.point(name) == pytest.approx((100, 50))

    def test_a_turned_label_hangs_from_its_own_corner(self) -> None:
        doc = svg.Document(200, 200)
        post = doc.rect(95, 20, 10, 160)
        sign = doc.rect(0, 0, 60, 16).rotate(20).place(post.top_right, at="top_left")
        assert sign.matrix.map(0, 0) == pytest.approx(post.bbox.top_right)  # type: ignore[union-attr]
        assert sign.bbox.top_left != pytest.approx(post.bbox.top_right)  # type: ignore[union-attr]

    def test_turned_text_keeps_its_baseline_point(self) -> None:
        label = svg.text("Axis", font_size=12).rotate(-90)
        label.place(20, 80, at="baseline_left")
        assert label.matrix.map(*label._local_point("baseline_left")) == pytest.approx((20, 80))

    def test_keep_follows_with_the_turned_point(self) -> None:
        doc = svg.Document(200, 200)
        base = doc.rect(10, 10, 20, 20)
        tag = doc.rect(0, 0, 30, 8).rotate(45).place(base.bottom_right, at="top_left", keep=True)
        base.translate(50, 0)
        assert not tag.bbox.empty
        assert tag.matrix.map(0, 0) == pytest.approx(base.bbox.bottom_right)  # type: ignore[union-attr]

    def test_inside_a_moved_group(self) -> None:
        doc = svg.Document(200, 200)
        frame = doc.add(svg.Group()).translate(40, 40)
        anchor = doc.circle(150, 150, 2)
        arrow = frame.add(svg.rect(0, 0, 20, 4)).rotate(60).place(anchor.center, at="center_right")
        assert arrow.to_page(arrow.local_bbox.center_right) == pytest.approx((150, 150))  # type: ignore[union-attr]
