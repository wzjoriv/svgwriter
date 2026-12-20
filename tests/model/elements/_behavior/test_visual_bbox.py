"""``visual_bbox``: the geometric box grown by stroke, markers and filter effects."""

import pytest

import svgwriter as svg


def square(**kwargs):
    return svg.rect(0, 0, 10, 10, **kwargs)


def test_plain_shape_matches_bbox():
    shape = square().translate(5, 5)
    assert shape.visual_bbox == shape.bbox


def test_stroke_adds_half_its_width_in_local_units():
    shape = square(stroke="black", stroke_width=4).scale(2, about="top_left")
    assert shape.visual_bbox == svg.BBox(-4, -4, 28, 28)
    assert shape.bbox == svg.BBox(0, 0, 20, 20)


def test_inherited_stroke_counts():
    group = svg.group(svg.circle(0, 0, 5), stroke="red", stroke_width=2)
    assert group.visual_bbox == svg.BBox(-6, -6, 12, 12)


def test_stroke_none_adds_nothing():
    assert square(stroke="none", stroke_width=8).visual_bbox == svg.BBox(0, 0, 10, 10)


def test_blur_grows_two_deviations():
    shape = svg.rect(0, 0, 40, 40)
    shape.filter = svg.filters.blur(1)
    assert shape.visual_bbox == svg.BBox(-2, -2, 44, 44)


def test_blur_is_clipped_to_the_filter_region():
    shape = square()
    shape.filter = svg.filters.blur(5)
    assert shape.visual_bbox == svg.BBox(-2, -2, 14, 14)


def test_default_region_is_minus_ten_percent():
    shape = square()
    shape.filter = svg.Filter(svg.elements.FeGaussianBlur(std_deviation=10))
    assert shape.visual_bbox == pytest.approx((-1, -1, 12, 12))


def test_drop_shadow_extends_towards_its_offset():
    shape = svg.rect(0, 0, 40, 20)
    shape.filter = svg.filters.drop_shadow(dx=3, dy=3, blur=1)
    assert shape.visual_bbox == svg.BBox(0, 0, 45, 24)
    assert shape.bbox == svg.BBox(0, 0, 40, 20)


def test_dilate_grows_by_radius():
    shape = square()
    shape.filter = svg.filters.dilate(1)
    assert shape.visual_bbox == svg.BBox(-1, -1, 12, 12)


def test_flood_fills_the_region():
    shape = square()
    shape.filter = svg.Filter(svg.elements.FeFlood(flood_color="red"), x="-50%", y="-50%", width="200%", height="200%")
    assert shape.visual_bbox == svg.BBox(-5, -5, 20, 20)


def test_color_only_filter_keeps_the_box():
    shape = square()
    shape.filter = svg.filters.grayscale()
    assert shape.visual_bbox == svg.BBox(0, 0, 10, 10)


def test_group_unions_children_and_applies_its_filter():
    group = svg.group(svg.rect(0, 0, 40, 40), svg.rect(0, 0, 40, 40).translate(60, 0))
    group.filter = svg.filters.blur(1)
    assert group.visual_bbox == svg.BBox(-2, -2, 104, 44)


def test_transformed_filter_box():
    shape = square().translate(100, 0)
    shape.filter = svg.filters.blur(1)
    assert shape.visual_bbox == svg.BBox(98, -2, 14, 14)


def test_markers_count():
    arrow = svg.Marker(svg.path("M0,0 L4,2 L0,4 z"), marker_width=4, marker_height=4, ref_x=0, ref_y=2,
                       id="tip")
    doc = svg.Document(100, 100)
    doc.add(arrow)
    line = doc.add(svg.line(10, 10, 50, 10, stroke="black", marker_end=arrow))
    box = line.visual_bbox
    assert box.x <= 10 - 4 and box.x + box.width >= 50 + 4


def test_markers_on_a_group_grow_only_the_shapes_that_take_markers():
    arrow = svg.Marker(svg.path("M0,0 L4,2 L0,4 z"), marker_width=4, marker_height=4, ref_x=0, ref_y=2,
                       id="tip")
    doc = svg.Document(100, 100)
    doc.add(arrow)
    rect, circle = svg.rect(10, 10, 40, 20), svg.circle(70, 70, 5)
    group = doc.add(svg.group(rect, circle, marker_end=arrow, stroke="black"))
    assert rect.visual_bbox == svg.BBox(9.5, 9.5, 41, 21)
    assert circle.visual_bbox == svg.BBox(64.5, 64.5, 11, 11)
    group.add(svg.line(10, 90, 50, 90))
    box = group.visual_bbox
    assert box is not None and box.x + box.width >= 50 + 4


def test_none_without_extent():
    assert svg.group().visual_bbox is None


def test_document_fit_includes_the_shadow():
    doc = svg.Document()
    card = doc.add(svg.rect(0, 0, 40, 20))
    card.filter = svg.filters.drop_shadow(dx=3, dy=3, blur=1)
    assert doc.content_bbox() == svg.BBox(0, 0, 45, 24)



def test_measuring_nested_layouts_arranges_in_linear_time(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each child's box settles its parent; one measure keeps one layout pass instead of one per child."""
    from svgwriter.model.layout._layout import Layout

    calls = []
    original = Layout._arrange_now
    monkeypatch.setattr(Layout, "_arrange_now", lambda self: (calls.append(self), original(self))[1])
    cells = [svg.VStack(svg.VStack(svg.rect(0, 0, 4, 4)), padding=1) for _ in range(24)]
    doc = svg.Document()
    doc += svg.VStack(svg.Grid(*cells, columns=3))
    doc.content_bbox()
    assert len(calls) < 10 * len(cells)


def test_a_clip_cuts_the_painted_box_and_leaves_the_geometry():
    art = svg.rect(0, 0, 100, 100, stroke="black", stroke_width=4).clip(svg.rect(10, 20, 30, 40)).translate(5, 0)
    assert art.visual_bbox == svg.BBox(15, 20, 30, 40)
    assert art.bbox == svg.BBox(5, 0, 100, 100)


def test_a_clip_in_bounding_box_units_measures_against_the_element():
    art = svg.rect(0, 0, 80, 40).clip(svg.rect(0, 0, 0.5, 0.5), units="objectBoundingBox")
    assert art.visual_bbox == svg.BBox(0, 0, 40, 20)


def test_a_clip_larger_than_the_content_changes_nothing():
    art = svg.group(svg.circle(0, 0, 10)).clip(svg.rect(-50, -50, 100, 100))
    assert art.visual_bbox == svg.BBox(-10, -10, 20, 20)


def test_content_clipped_away_paints_nothing():
    doc = svg.Document()
    doc.add(svg.rect(0, 0, 10, 10))
    doc.add(svg.rect(50, 50, 10, 10).clip(svg.rect(0, 0, 5, 5)))
    assert doc.content_bbox() == svg.BBox(0, 0, 10, 10)


def test_fit_to_content_keeps_a_clipped_pattern_to_its_clip():
    doc = svg.Document()
    pattern = svg.group(*(svg.circle(x, x, 8) for x in range(-40, 140, 20)))
    doc.add(pattern.clip(svg.rect(0, 0, 100, 60, rx=8)))
    assert doc.fit_to_content(padding=2).root.view_box == svg.ViewBox(-2, -2, 104, 64)


def test_a_group_paints_only_what_its_clipped_children_show():
    rings = svg.group(*(svg.circle(50, 50, r, fill="none", stroke="red") for r in (20, 60, 100)))
    card = svg.group(svg.rect(0, 0, 100, 100), rings.clip(svg.rect(0, 0, 100, 100, rx=5)))
    assert card.visual_bbox == svg.BBox(0, 0, 100, 100)
    assert card.bbox == svg.BBox(-50, -50, 200, 200)


def test_editing_the_clip_moves_the_box():
    doc = svg.Document()
    shape = svg.rect(0, 0, 10, 10)
    art = doc.add(svg.rect(0, 0, 100, 100).clip(svg.ClipPath(shape)))
    assert art.visual_bbox == svg.BBox(0, 0, 10, 10)
    shape.width = 30
    assert art.visual_bbox == svg.BBox(0, 0, 30, 10)
    art.unclip()
    assert art.visual_bbox == svg.BBox(0, 0, 100, 100)
