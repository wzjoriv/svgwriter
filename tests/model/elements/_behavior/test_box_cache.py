"""Kept boxes: bbox, local_bbox, visual_bbox and exact_bbox are free on a repeated read and never stale."""

import pytest

import svgwriter as svg
import svgwriter.ops.measure as measure
from svgwriter.model.elements.shapes._circle import Circle
from svgwriter.model.elements.shapes._rect import Rect
from svgwriter.model.layout._layout import Layout
from tests.model.layout.test_layout_cache import (
    edit_add_child,
    edit_attribute_dict,
    edit_css_rule,
    edit_css_text,
    edit_frame_option,
    edit_inline_style,
    edit_remove,
    edit_text,
    edit_transform,
    edit_width,
    keyboard,
)

BOXES = ("bbox", "local_bbox", "visual_bbox", "exact_bbox")


def boxes(element):
    return tuple(getattr(element, name) for name in BOXES)


@pytest.fixture
def computed(monkeypatch):
    """Counts of the underlying computations, by box."""
    calls = {"local": 0, "exact": 0}
    local, exact = Circle._local_bbox, measure.exact_bbox

    def counted_local(self):
        calls["local"] += 1
        return local(self)

    def counted_exact(item):
        calls["exact"] += 1
        return exact(item)

    monkeypatch.setattr(Circle, "_local_bbox", counted_local)
    monkeypatch.setattr(measure, "exact_bbox", counted_exact)
    return calls


def test_a_repeated_read_computes_nothing(computed):
    dots = [svg.circle(i, i, 1 + i % 3, stroke="black", stroke_width=2).rotate(i) for i in range(50)]
    first = [boxes(dot) for dot in dots]
    counts = dict(computed)
    assert counts["exact"] == 50
    assert [boxes(dot) for dot in dots] == first
    assert computed == counts


def test_boxes_live_on_the_class_as_properties():
    for name in BOXES:
        assert isinstance(getattr(Circle, name), property)


@pytest.mark.parametrize("change", [
    lambda dot, group: setattr(dot, "r", 4),
    lambda dot, group: dot.attributes.update(cx=9),
    lambda dot, group: dot.rotate(30),
    lambda dot, group: setattr(dot, "stroke_width", 6),
    lambda dot, group: setattr(dot, "filter", svg.filters.drop_shadow(dx=3, dy=3, blur=1)),
    lambda dot, group: group.add(svg.rect(-20, -20, 5, 5)),
    lambda dot, group: setattr(group, "transform", svg.Matrix.scale(2)),
    lambda dot, group: setattr(dot, "style", {"stroke-width": "9px"}),
])
def test_every_change_measures_again(change, computed):
    dot = svg.circle(0, 0, 2, stroke="black")
    group = svg.group(dot)
    before = boxes(dot), boxes(group)
    change(dot, group)
    after = boxes(dot), boxes(group)
    assert after != before
    assert after == (boxes(dot.clone()), boxes(group.clone()))


@pytest.mark.parametrize("edit", [edit_add_child, edit_width, edit_attribute_dict, edit_text, edit_transform,
                                  edit_frame_option, edit_remove, edit_inline_style, edit_css_rule, edit_css_text])
def test_every_layout_change_measures_again(edit):
    doc = svg.Document()
    grid, keys = keyboard(12)
    doc.add(grid)
    _ = [(key.bbox, key.local_bbox, key.visual_bbox) for key in keys], grid.visual_bbox
    edit(grid, keys, doc)
    copy = doc.root.clone()
    fresh = [(key.bbox, key.local_bbox, key.visual_bbox) for key in copy.iter() if isinstance(key.parent, svg.Grid)]
    assert [(key.bbox, key.local_bbox, key.visual_bbox) for key in grid] == fresh
    assert grid.visual_bbox == next(el for el in copy.iter() if isinstance(el, svg.Grid)).visual_bbox


def test_a_layout_box_is_kept_once_arranged(monkeypatch):
    calls = []
    original = Layout._arrange_now
    monkeypatch.setattr(Layout, "_arrange_now", lambda self: calls.append(self) or original(self))
    stack = svg.VStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), gap=5)
    assert stack.bbox == svg.BBox(0, 0, 10, 25)
    rects = []
    monkeypatch.setattr(Rect, "_local_bbox", lambda self, base=Rect._local_bbox: rects.append(self) or base(self))
    _ = stack.bbox, stack.visual_bbox, stack[1].bbox
    _ = stack.bbox, stack.visual_bbox, stack[1].bbox
    assert stack[1].bbox.y == 15
    calls.clear()
    rects.clear()
    _ = stack.bbox, stack.visual_bbox, stack[1].bbox
    assert calls == [] and rects == []


def test_a_theme_switch_measures_again():
    label = svg.VStack(svg.text("Title").as_role("title"))
    before = label.bbox
    big = svg.themes.get("default").replace(name="big", fonts=svg.Theme.current().fonts.replace(sizes={"title": 200}))
    with big:
        assert label.bbox == label.clone().bbox
        _ = label.bbox  # the clone moved the generation, so this read arranges again
        assert label.bbox is label.bbox and label.__dict__["_boxes"][1] is big
        assert label.visual_bbox == label.clone().visual_bbox
    assert label.bbox == before


def test_a_clone_keeps_no_boxes():
    dot = svg.circle(0, 0, 2)
    _ = boxes(dot)
    assert "_boxes" in dot.__dict__ and "_boxes" not in dot.clone().__dict__
