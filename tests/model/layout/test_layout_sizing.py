"""Sizing in layouts: spacers, limits, percentages, aspect ratio, boxes, pins, clips, text blocks."""

import pytest

import svgwriter as svg


def square(size: float = 10) -> svg.Rect:
    return svg.rect(0, 0, size, size)


class TestSpacers:
    def test_spacers_share_the_free_space_by_weight(self):
        end = square()
        svg.HStack(square(), svg.Spacer(), svg.Spacer(3), end, width=100)
        assert end.bbox.x == pytest.approx(90)

    def test_relayout_is_stable(self):
        end = square()
        row = svg.HStack(square(20), svg.Spacer(), end, width=100)
        first = svg.Document()
        first += row
        text = first.to_string()
        assert first.to_string() == text
        assert end.bbox.x == pytest.approx(90)


class TestLimits:
    def test_stretch_respects_a_child_layouts_max(self):
        bar = svg.VStack(square(), max_width=30)
        svg.VStack(bar, square(80), align="stretch")
        assert bar.bbox.width == 30

    def test_frame_min_max(self):
        assert svg.HStack(square(), min_width=30).bbox.width == 30
        assert svg.HStack(square(50), max_width=30).bbox.width == 30
        assert svg.VStack(square(), min_height=25, max_height=40).bbox.height == 25

    def test_frame_limits_bind_fixed_and_stretched(self):
        assert svg.HStack(square(), width=100, max_width=60).bbox.width == 60
        inner = svg.VStack(square(), max_width=40)
        svg.VStack(inner, square(100), align="stretch")
        assert inner.bbox.width == 40

    def test_min_width_lets_justify_work(self):
        r = square()
        svg.HStack(r, min_width=50, justify="end")
        assert r.bbox.x == 40

    def test_negative_aspect_ratio_raises(self):
        with pytest.raises(ValueError):
            svg.VStack(aspect_ratio=0)


class TestPercent:
    def test_main_axis_percent_leaves_out_the_gaps(self):
        left, right = svg.VStack(square(), width="50%"), svg.VStack(square(), width="50%")
        row = svg.HStack(left, right, width=400, gap=10, padding=5)
        assert (left.bbox.width, right.bbox.width) == (190.0, 190.0)
        assert right.bbox.x + right.bbox.width == pytest.approx(row.bbox.width - 5)

    def test_cross_axis_percent_keeps_the_whole_inner_box(self):
        bar = svg.VStack(square(), width="50%")
        svg.VStack(bar, square(), width=100, gap=10)
        assert bar.bbox.width == 50.0

    def test_column_percent_heights_share_the_room_after_gaps(self):
        top, bottom = svg.VStack(square(), height="25%"), svg.VStack(square(), height="75%")
        column = svg.VStack(top, bottom, height=110, gap=10)
        assert (top.bbox.height, bottom.bbox.height, column.bbox.height) == (25.0, 75.0, 110.0)

    def test_frame_width_percent_of_parent_inner_box(self):
        half = svg.VStack(square(), width="50%", fill="box")
        svg.HStack(half, width=220, padding=10)
        assert half.bbox.width == 100

    def test_percent_on_both_sides(self):
        inner = svg.VStack(square(), width="25%", height="100%")
        svg.HStack(inner, width=80, height=40)
        assert (inner.bbox.width, inner.bbox.height) == (20, 40)

    def test_percent_ignored_while_parent_fits_content(self):
        half = svg.VStack(square(), width="50%")
        svg.HStack(half)
        assert half.bbox.width == 10
        assert svg.VStack(square(), width="50%").bbox.width == 10

    def test_percent_limits(self):
        inner = svg.Overlay(square(100), max_width="50%")
        svg.HStack(inner, width=60)
        assert inner.bbox.width == 30

    def test_percent_limits_on_a_stack_child(self):
        inner = svg.VStack(square(100), max_width="50%", fill="box")
        outer = svg.VStack(inner, width=80)
        assert inner.bbox.width == 40 and outer.bbox.width == 80

    def test_percent_gap_still_raises(self):
        with pytest.raises(ValueError):
            svg.HStack(gap="10%").bbox  # noqa: B018


class TestAspectRatio:
    def test_from_width_or_height(self):
        assert svg.VStack(square(), width=40, aspect_ratio=2).bbox.height == 20
        assert svg.VStack(square(), height=40, aspect_ratio=0.5).bbox.width == 20

    def test_fitting_grows_short_side(self):
        assert svg.VStack(svg.rect(0, 0, 30, 10), aspect_ratio=1).bbox.width == 30
        assert svg.VStack(svg.rect(0, 0, 30, 10), aspect_ratio=1).bbox.height == 30
        box = svg.VStack(svg.rect(0, 0, 10, 30), aspect_ratio=2).bbox
        assert (box.width, box.height) == (60, 30)


class TestOverlay:
    def test_children_stack_and_center(self):
        dot = square()
        box = svg.Overlay(square(40), dot)
        assert box.bbox.width == 40
        assert dot.bbox.center.x == 20 and dot.bbox.center.y == 20

    def test_align(self):
        a = square()
        svg.Overlay(svg.rect(0, 0, 40, 20), a, align="bottom-right", padding=5)
        assert (a.bbox.x, a.bbox.y) == (35, 15)

    def test_fill_with_percent(self):
        fill = svg.VStack(width="100%", height="100%", fill="box")
        svg.Overlay(fill, svg.rect(0, 0, 50, 30))
        assert (fill.bbox.width, fill.bbox.height) == (50, 30)

    def test_unknown_align(self):
        with pytest.raises(ValueError, match="unknown point 'upper_left'"):
            svg.Overlay(align="upper_left")


class TestPin:
    def test_pin_ignores_size_and_lands_on_corner(self):
        badge = svg.circle(0, 0, 5)
        card = svg.VStack(svg.rect(0, 0, 40, 20), badge, padding=2)
        assert card.pin(badge, ("center", "top-right")) is badge
        assert card.bbox.width == 44
        assert card.visual_bbox.width == 44
        assert badge.bbox.center.x == 44 and badge.bbox.center.y == 0

    def test_pin_inside_corner_with_offset(self):
        tag = square()
        box = svg.Overlay(square(50), tag)
        box.pin(tag, "bottom_left", offset=(3, -3))
        assert (tag.bbox.x, tag.bbox.y) == (3, 37)

    def test_pinned_child_not_counted_by_parent(self):
        badge = svg.circle(0, 0, 10)
        card = svg.VStack(square(20), badge)
        card.pin(badge, ("center", "top-left"))
        right = square()
        svg.HStack(card, right)
        assert right.bbox.x == 20

    def test_unpin_puts_the_child_back_in_the_flow(self):
        a, b = square(), square()
        row = svg.HStack(a, b)
        row.pin(b, "top-right", offset=(5, 5))
        assert row.bbox.width == 10
        row.unpin(b)
        assert row.bbox.width == 20 and b.bbox.x == 10

    def test_pins_check_the_child_and_the_points(self):
        row = svg.HStack(square())
        elsewhere = svg.group(square())
        with pytest.raises(ValueError, match="belongs to another element"):
            row.pin(elsewhere[0], "top")
        fresh = row.pin(square(), "top")
        assert fresh.parent is row and row.bbox.width == 10
        with pytest.raises(ValueError, match="unknown point"):
            row.pin(row[0], "upper_left")
        with pytest.raises(ValueError, match="pair"):
            row.pin(row[0], ("top", "left", "right"))

    @pytest.mark.parametrize("make", [lambda point: svg.HStack(square()).pin(square(), point),
                                      lambda point: svg.Callout("Hi", tail=point)], ids=["pin", "tail"])
    def test_point_errors_spell_points_with_underscores(self, make):
        with pytest.raises(ValueError, match=r"^unknown point 'topleft'; did you mean 'top_left'\?$"):
            make("topleft")
        with pytest.raises(ValueError, match=r"choose one of 'center', 'top_left', 'top', 'top_right'"):
            make("nowhere")

    def test_a_callout_tail_reads_either_spelling_as_the_underscore_one(self):
        assert svg.Callout("Hi", tail="top-right").tail == svg.Callout("Hi", tail="top_right").tail == "top_right"

    def test_pins_work_in_every_layout(self):
        for make in (svg.VStack, svg.HStack, svg.Overlay, svg.Cascade, lambda *c: svg.Grid(*c, columns=1)):
            dot = svg.circle(0, 0, 2)
            layout = make(square(30), dot)
            layout.pin(dot, ("center", "bottom-right"))
            assert dot.bbox.center == svg.Point(30, 30)


class TestClip:
    def test_clip_writes_clip_path_sized_to_frame(self):
        window = svg.VStack(square(50), width=20, height=30, clip=True)
        doc = svg.Document()
        doc += window
        text = doc.to_string()
        assert "<clipPath" in text and 'width="20" height="30"' in text
        assert window.visual_bbox.width == 20

    def test_clip_follows_size_and_turns_off(self):
        window = svg.VStack(square(50), width=20, clip=True)
        svg.ops.settle(window)
        window.width = 35
        svg.ops.settle(window)
        assert window.clip_region.children[0].get("width") == 35
        window.clipped = False
        assert window.clip_region is None


def _width(element):
    box = element.bbox
    assert box is not None
    return box.width


class TestExplicitWidth:
    TEXT = "The quick brown fox jumps over the lazy dog"

    @pytest.mark.parametrize("align", ["start", "center", "end", "stretch"])
    def test_text_block_keeps_width_beside_short_sibling(self, align):
        block = svg.TextBlock(self.TEXT, width=120)
        svg.VStack(svg.text("Fox"), block, align=align)
        assert _width(block) == 120

    def test_stretch_keeps_width_in_a_wider_stack(self):
        block = svg.TextBlock(self.TEXT, width=120)
        svg.VStack(svg.text("Fox"), block, align="stretch", width=300)
        assert _width(block) == 120

    def test_block_without_width_still_follows_siblings(self):
        block = svg.TextBlock(self.TEXT)
        svg.VStack(svg.text("Fox"), block)
        assert _width(block) < 60

    def test_stretch_still_widens_block_without_width(self):
        block = svg.TextBlock(self.TEXT)
        svg.VStack(svg.rect(0, 0, 200, 4), block, align="stretch")
        assert _width(block) == 200

    def test_layout_with_width_is_not_stretched(self):
        inner = svg.VStack(svg.rect(0, 0, 10, 10), width=50)
        svg.VStack(svg.rect(0, 0, 200, 4), inner, align="stretch")
        assert _width(inner) == 50


class TestTextBlock:
    TEXT = "The quick brown fox jumps over the lazy dog again and again"

    def test_natural_is_one_line_per_paragraph(self):
        block = svg.TextBlock("one two\nthree", font_size=10)
        assert block.lines == ["one two", "three"]
        assert block.bbox.height == pytest.approx(24)

    def test_wraps_to_width(self):
        block = svg.TextBlock(self.TEXT, width=100, font_size=12)
        assert len(block.lines) > 1
        assert " ".join(block.lines) == self.TEXT
        assert block.bbox.width == 100
        assert block.bbox.height == pytest.approx(len(block.lines) * 14.4)

    def test_writes_real_text_with_tspans(self):
        doc = svg.Document()
        doc += svg.TextBlock("alpha beta gamma", width=50, font_size=12)
        text = doc.to_string()
        assert text.count("<tspan") >= 2 and "<text" in text

    def test_max_lines_and_ellipsis(self):
        block = svg.TextBlock(self.TEXT, width=80, font_size=12, max_lines=2)
        assert len(block.lines) == 2
        assert block.lines[-1].endswith("…")
        cut = svg.TextBlock(self.TEXT, width=80, font_size=12, max_lines=1, ellipsis="")
        assert not cut.lines[0].endswith("…")

    def test_vstack_width_wraps(self):
        block = svg.TextBlock(self.TEXT, font_size=12)
        below = square()
        svg.VStack(block, below, width=100, gap=4)
        assert block.bbox.width <= 100
        assert len(block.lines) > 1
        assert below.bbox.y == pytest.approx(block.bbox.height + 4)

    def test_column_fitting_content_wraps_to_widest_sibling(self):
        block = svg.TextBlock(self.TEXT, font_size=12)
        column = svg.VStack(svg.rect(0, 0, 120, 10), block, align="stretch")
        assert column.bbox.width == 120
        assert block.bbox.width == 120
        assert len(block.lines) > 1

    def test_max_width_wraps(self):
        block = svg.TextBlock(self.TEXT, font_size=12)
        card = svg.VStack(block, max_width=90, padding=5)
        assert card.bbox.width == 90
        assert len(block.lines) > 1

    def test_crowded_hstack_narrows_to_longest_word(self):
        block = svg.TextBlock("alpha beta gamma delta", font_size=12)
        row = svg.HStack(svg.rect(0, 0, 80, 10), block, width=120)
        assert row.bbox.width == 120
        words = [svg.TextBlock(word, font_size=12) for word in "alpha beta gamma delta".split()]
        longest = max(word.bbox.width for word in words)
        assert block.bbox.width == pytest.approx(max(40, longest), abs=0.5)
        assert len(block.lines) > 1

    def test_align_center_and_end(self):
        block = svg.TextBlock("a\nbb", width=100, align="end")
        svg.ops.settle(block)
        assert block.slots[0].get("text-anchor") == "end"
        assert block.slots[0].children[0].get("x") == 100
        with pytest.raises(ValueError):
            svg.TextBlock("a", align="justify")

    def test_text_change_relays_out(self):
        block = svg.TextBlock("short", font_size=12)
        width = block.bbox.width
        block.text_content = "a much longer line of text"
        assert block.bbox.width > width

    def test_clone(self):
        block = svg.TextBlock("one two three", width=40, font_size=10)
        twin = block.clone()
        assert twin.lines == block.lines

    def test_validation(self):
        with pytest.raises(ValueError):
            svg.TextBlock("a", max_lines=0)
        with pytest.raises(ValueError):
            svg.TextBlock("a", line_height=0)


def test_unused_features_keep_output():
    keys = [svg.VStack(svg.text(k, font_size=14), padding=8, align="center", fill="box") for k in "1234"]
    card = svg.VStack(svg.Grid(*keys, columns=2, gap=4),
                      svg.HStack(square(), svg.Spacer(), square(), width=80), gap=6, align="stretch")
    doc = svg.Document()
    doc += card
    text = doc.to_string()
    assert "clipPath" not in text and "tspan" not in text


def test_effects_grow_frames_unless_measured_by_geometry():
    def key(measure):
        legend = svg.text("A", font_size=12)
        legend.filter = svg.filters.glow(radius=3)
        return svg.VStack(legend, padding=6, fill="white", sizing=measure)

    visual, geometry = key("visual"), key("geometry")
    assert visual.bbox.height > geometry.bbox.height
    assert geometry.visual_bbox == geometry.bbox


@pytest.mark.parametrize(("size", "spacing"), [({}, 40), ({"fill": "white"}, 22), ({"width": 20}, 22),
                                               ({"width": 20, "height": 20}, 22)])
def test_backgrounded_or_fixed_frames_keep_their_size_in_a_parent(size, spacing):
    def cap():
        face = svg.rect(0, 0, 20, 20)
        face.filter = svg.filters.glow(radius=3)
        return svg.VStack(face, sizing="geometry", **size)

    a, b = cap(), cap()
    row = svg.HStack(a, b, gap=2)
    assert b.bbox.x == pytest.approx(spacing)
    assert a.visual_bbox.width == pytest.approx(32)  # the glow still paints, and is still reported
    held_height = "fill" in size or "height" in size
    assert row.bbox.height == pytest.approx(20 if held_height else 32)


def test_a_glowing_backgrounded_frame_still_fits_the_canvas():
    doc = svg.Document()
    face = svg.rect(0, 0, 20, 20)
    face.filter = svg.filters.glow(radius=3)
    doc.add(svg.VStack(face, sizing="geometry", fill="box"))
    assert doc.content_bbox().width == pytest.approx(32)
