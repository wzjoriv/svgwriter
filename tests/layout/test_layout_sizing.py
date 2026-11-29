"""Sizing in layouts: grow, limits, percentages, aspect ratio, own alignment, overlays, pins, clips, text blocks."""

import pytest

import svgwriter as svg

item = svg.layout.item


def square(size: float = 10) -> svg.Rect:
    return svg.rect(0, 0, size, size)


class TestGrow:
    def test_growing_child_takes_free_space(self):
        field = item(square(), grow=1)
        svg.HStack(square(20), field, width=100, gap=4)
        assert field.bbox.width == pytest.approx(76)

    def test_shares_split_by_weight_and_with_spacers(self):
        a, b = item(square(), grow=1), item(square(), grow=2)
        end = square()
        svg.HStack(a, b, svg.Spacer(), end, width=100)
        # 70 free: a 17.5, b 35, spacer 17.5
        assert a.bbox.width == pytest.approx(27.5)
        assert b.bbox.width == pytest.approx(45)
        assert end.bbox.x == pytest.approx(90)

    def test_max_caps_growth_and_rest_goes_to_others(self):
        capped, free = item(square(), grow=1, max_width=30), item(square(), grow=1)
        svg.HStack(square(), capped, free, width=100)
        assert capped.bbox.width == pytest.approx(30)
        assert free.bbox.width == pytest.approx(60)

    def test_vertical_grow(self):
        body = item(square(), grow=1)
        svg.VStack(square(), body, square(), height=100)
        assert body.bbox.height == pytest.approx(80)

    def test_shape_that_cannot_stretch_gets_a_wider_slot(self):
        dot, last = item(svg.circle(5, 5, 5), grow=1), square()
        svg.HStack(dot, last, width=50)
        assert dot.bbox.width == pytest.approx(10)
        assert last.bbox.x == pytest.approx(40)

    def test_nested_stack_grows(self):
        inner = item(svg.VStack(square(), background="box"), grow=1)
        svg.HStack(square(), inner, width=60)
        assert inner.bbox.width == pytest.approx(50)
        assert inner.background.bbox.width == pytest.approx(50)

    def test_no_growth_without_a_size(self):
        field = item(square(), grow=1)
        row = svg.HStack(square(), field)
        assert row.bbox.width == 20

    def test_relayout_is_stable(self):
        field = item(square(), grow=1)
        row = svg.HStack(square(20), field, width=100)
        first = svg.Document()
        first += row
        text = first.to_string()
        assert first.to_string() == text
        assert field.bbox.width == pytest.approx(80)

    def test_item_clears_and_validates(self):
        r = item(square(), grow=1)
        assert svg.model.layout._items.Item(grow=1) == svg.model.layout._items.options(r)
        item(r)
        assert svg.model.layout._items.options(r).grow == 0
        with pytest.raises(ValueError):
            item(square(), grow=-1)
        with pytest.raises(ValueError):
            item(square(), align="middle")
        with pytest.raises(ValueError):
            item(square(), pin="upper_left")
        with pytest.raises(ValueError):
            item(square(), min_width=20, max_width=10)


class TestLimits:
    def test_child_min_and_max(self):
        small, big = item(square(4), min_width=10), item(square(40), max_height=20)
        svg.HStack(small, big)
        assert small.bbox.width == 10
        assert big.bbox.height == 20

    def test_stretch_respects_max(self):
        bar = item(square(), max_width=30)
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
    def test_frame_width_percent_of_parent_inner_box(self):
        half = svg.VStack(square(), width="50%", background="box")
        svg.HStack(half, width=220, padding=10)
        assert half.bbox.width == 100

    def test_item_percent(self):
        r = item(square(), width="25%", height="100%")
        svg.HStack(r, width=80, height=40)
        assert (r.bbox.width, r.bbox.height) == (20, 40)

    def test_percent_ignored_while_parent_fits_content(self):
        half = svg.VStack(square(), width="50%")
        svg.HStack(half)
        assert half.bbox.width == 10
        assert svg.VStack(square(), width="50%").bbox.width == 10

    def test_percent_limits(self):
        r = item(square(100), max_width="50%")
        svg.HStack(r, width=60)
        assert r.bbox.width == 30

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


class TestOwnAlignment:
    def test_stack_child_overrides_align(self):
        a, b = square(), item(square(), align="end")
        svg.VStack(a, b, square(40))
        assert a.bbox.x == 0
        assert b.bbox.x == 30

    def test_stack_child_stretches_alone(self):
        a, b = square(), item(square(), align="stretch")
        svg.VStack(a, b, square(40))
        assert (a.bbox.width, b.bbox.width) == (10, 40)

    def test_grid_child_align_and_justify(self):
        r = item(square(), align="end", justify="center")
        svg.Grid(r, columns=[30], rows=[30])
        assert (r.bbox.x, r.bbox.y, r.bbox.width) == (10, 20, 10)

    def test_overlay_align_point_rejected_in_stack(self):
        r = item(square(), align="top_right")
        with pytest.raises(ValueError):
            svg.VStack(r).bbox  # noqa: B018


class TestOverlay:
    def test_children_stack_and_centre(self):
        dot = square()
        box = svg.Overlay(square(40), dot)
        assert box.bbox.width == 40
        assert dot.bbox.center.x == 20 and dot.bbox.center.y == 20

    def test_align_and_child_override(self):
        a, b = square(), item(square(), align="top_left")
        svg.Overlay(svg.rect(0, 0, 40, 20), a, b, align="bottom_right", padding=5)
        assert (a.bbox.x, a.bbox.y) == (35, 15)
        assert (b.bbox.x, b.bbox.y) == (5, 5)

    def test_fill_with_percent(self):
        fill = item(square(), width="100%", height="100%")
        svg.Overlay(fill, svg.rect(0, 0, 50, 30))
        assert (fill.bbox.width, fill.bbox.height) == (50, 30)

    def test_unknown_align(self):
        with pytest.raises(ValueError):
            svg.Overlay(align="middle")


class TestPin:
    def test_pin_ignores_size_and_lands_on_corner(self):
        badge = item(svg.circle(0, 0, 5), pin=("center", "top_right"))
        card = svg.VStack(svg.rect(0, 0, 40, 20), badge, padding=2)
        assert card.bbox.width == 44
        assert card.visual_bbox.width == 44
        assert badge.bbox.center.x == 44 and badge.bbox.center.y == 0

    def test_pin_inside_corner_with_offset(self):
        tag = item(square(), pin="bottom_left", offset=(3, -3))
        svg.Overlay(square(50), tag)
        assert (tag.bbox.x, tag.bbox.y) == (3, 37)

    def test_pinned_child_not_counted_by_parent(self):
        badge = item(svg.circle(0, 0, 10), pin=("center", "top_left"))
        card = svg.VStack(square(20), badge)
        right = square()
        svg.HStack(card, right)
        assert right.bbox.x == 20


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
        svg.layout.settle(window)
        window.width = 35
        svg.layout.settle(window)
        assert window.clip_region.children[0].get("width") == 35
        window.clipped = False
        assert window.clip_region is None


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

    def test_growing_text_block(self):
        block = item(svg.TextBlock("hi", font_size=12), grow=1)
        svg.HStack(square(), block, width=100)
        assert block.bbox.width == pytest.approx(90)

    def test_align_center_and_end(self):
        block = svg.TextBlock("a\nbb", width=100, align="end")
        svg.layout.settle(block)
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
    keys = [svg.VStack(svg.text(k, font_size=14), padding=8, align="center", background="box") for k in "1234"]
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
        return svg.VStack(legend, padding=6, background="box", measure=measure)

    visual, geometry = key("visual"), key("geometry")
    assert visual.bbox.height > geometry.bbox.height
    assert geometry.visual_bbox == geometry.bbox


@pytest.mark.parametrize(("size", "spacing"), [({}, 40), ({"background": "box"}, 22), ({"width": 20}, 22),
                                               ({"width": 20, "height": 20}, 22)])
def test_backgrounded_or_fixed_frames_keep_their_size_in_a_parent(size, spacing):
    def cap():
        face = svg.rect(0, 0, 20, 20)
        face.filter = svg.filters.glow(radius=3)
        return svg.VStack(face, measure="geometry", **size)

    a, b = cap(), cap()
    row = svg.HStack(a, b, gap=2)
    assert b.bbox.x == pytest.approx(spacing)
    assert a.visual_bbox.width == pytest.approx(32)  # the glow still paints, and is still reported
    held_height = "background" in size or "height" in size
    assert row.bbox.height == pytest.approx(20 if held_height else 32)


def test_a_glowing_backgrounded_frame_still_fits_the_canvas():
    doc = svg.Document()
    face = svg.rect(0, 0, 20, 20)
    face.filter = svg.filters.glow(radius=3)
    doc.add(svg.VStack(face, measure="geometry", background="box"))
    assert doc.content_bbox().width == pytest.approx(32)
