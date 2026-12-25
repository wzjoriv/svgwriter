"""A spacer can have a fixed size besides the flexible default."""

import vecscript as vs
from vecscript.model.pathdata.data import BBox


def _box(element: vs.Element) -> BBox:
    box = element.bbox
    assert not box.empty
    return box


def test_fixed_width_is_a_gap_in_a_row() -> None:
    a, b = vs.rect(0, 0, 10, 10), vs.rect(0, 0, 10, 10)
    row = vs.HStack(a, vs.Spacer(width=25), b, gap=5)
    assert _box(b).x == 10 + 5 + 25 + 5
    assert _box(row).width == 10 + 25 + 10 + 10


def test_fixed_height_is_a_gap_in_a_column() -> None:
    a, b = vs.rect(0, 0, 10, 10), vs.rect(0, 0, 10, 10)
    vs.VStack(a, vs.Spacer(height=7), b)
    assert _box(b).y == 17


def test_fixed_spacer_does_not_take_free_space() -> None:
    a, b = vs.rect(0, 0, 10, 10), vs.rect(0, 0, 10, 10)
    vs.HStack(a, vs.Spacer(width=5), vs.Spacer(), b, width=100)
    assert _box(b).x == 90


def test_cross_size_makes_the_stack_thicker() -> None:
    row = vs.HStack(vs.rect(0, 0, 10, 10), vs.Spacer(height=30))
    assert _box(row).height == 30


def test_size_is_kept_in_params() -> None:
    assert vs.Spacer(width=4).to_params() == {"grow": 1.0, "width": 4}
