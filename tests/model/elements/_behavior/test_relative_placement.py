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
        with pytest.raises(ValueError, match="'middle'"):
            svg.rect(0, 0, 1, 1).right_of(frame, align="middle")

    def test_baseline_needs_text(self, frame) -> None:
        with pytest.raises(ValueError, match="no text"):
            svg.text("a", font_size=10).right_of(frame, align="baseline")


class TestBaselinePoints:
    def test_text_points_sit_on_the_baseline(self) -> None:
        t = svg.text("Hello", x=10, y=30, font_size=12)
        b = t.bbox
        assert b is not None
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
        assert block.bbox is not None and block.bbox.y == pytest.approx(100 - first)

    def test_lines_up_baselines_side_by_side(self) -> None:
        name = svg.text("Name", x=0, y=20, font_size=12)
        value = svg.text("42", font_size=24).right_of(name, gap=6, align="baseline")
        assert value.baseline_left.y == pytest.approx(name.baseline_left.y)
        value_box, name_box = value.bbox, name.bbox
        assert value_box is not None and name_box is not None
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
