"""Path tools on laid-out elements: distributing along a placed path and rounding a stretched background."""

import pytest

import svgwriter as svg

RAIL_LENGTH = 60
OFFSET = 20
RADIUS = 3


def test_distribute_follows_a_path_placed_by_a_stack():
    rail = svg.path(f"M0 0 H{RAIL_LENGTH}")
    doc = svg.Document(100, 100)
    doc += svg.VStack(svg.rect(0, 0, RAIL_LENGTH, 10), rail, gap=OFFSET - 10)
    dots = svg.ops.distribute([doc.circle(0, 0, 2) for _ in range(3)], along=rail)
    boxes = [dot.bbox for dot in dots]
    centres = [(box.x + 2, box.y + 2) for box in boxes if box is not None]
    assert centres == [pytest.approx((x, OFFSET)) for x in (0, RAIL_LENGTH / 2, RAIL_LENGTH)]


def test_distributed_group_is_laid_out_by_its_bounds():
    dots = [svg.circle(0, 0, 2) for _ in range(5)]
    svg.ops.distribute(dots, along=svg.path("M0 0 C 20 -20 40 20 60 0"))
    row = svg.group(*dots)
    label = svg.text("Dots", font_size=10)
    stack = svg.VStack(label, row, gap=4)
    row_box, label_box, stack_box = row.bbox, label.bbox, stack.bbox
    assert row_box is not None and label_box is not None and stack_box is not None
    assert row_box.y >= label_box.y + label_box.height + 4
    assert stack_box.width == pytest.approx(row_box.width)


def test_round_corners_of_a_stretched_box():
    stack = svg.VStack(svg.rect(0, 0, 30, 10), padding=4, fill="surface")
    doc = svg.Document(100, 100)
    doc += stack
    rounded = stack.box.round_corners(RADIUS)
    assert rounded.bbox == stack.bbox
    text = doc.to_string()
    assert 'd=""' not in text and "role-surface" in text
    assert stack.box.bbox == svg.BBox(0, 0, 38, 18)
