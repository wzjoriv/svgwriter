"""Kept boxes: reused while nothing changes, inside a layout pass only for that pass."""

import svgwriter as svg
from svgwriter._internal._boxes import cached_box
from svgwriter.model.layout._pass import layout_pass


def counter():
    calls = []
    return calls, lambda: calls.append(1) or len(calls)


def test_a_box_read_twice_in_one_pass_is_measured_once():
    dot = svg.circle(0, 0, 1)
    calls, compute = counter()
    with layout_pass():
        cached_box(dot, "test", compute)
        assert cached_box(dot, "test", compute) == 1
    assert len(calls) == 1


def test_a_box_from_a_pass_stays_in_it_and_one_from_outside_serves_every_pass():
    dot = svg.circle(0, 0, 1)
    calls, compute = counter()
    with layout_pass():
        cached_box(dot, "test", compute)
    assert cached_box(dot, "test", compute) == 2
    with layout_pass():
        assert cached_box(dot, "test", compute) == 2


def test_an_edit_inside_a_pass_measures_again():
    dot = svg.circle(0, 0, 1)
    with layout_pass():
        first = dot.local_bbox
        dot.r = 3
        assert dot.local_bbox.width == 6 != first.width
