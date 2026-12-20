"""A spacer can have a fixed size besides the flexible default."""

import svgwriter as svg
from svgwriter.model.pathdata.data import BBox


def _box(element: svg.Element) -> BBox:
    box = element.bbox
    assert box is not None
    return box


def test_fixed_width_is_a_gap_in_a_row() -> None:
    a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
    row = svg.HStack(a, svg.Spacer(width=25), b, gap=5)
    assert _box(b).x == 10 + 5 + 25 + 5
    assert _box(row).width == 10 + 25 + 10 + 10


def test_fixed_height_is_a_gap_in_a_column() -> None:
    a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
    svg.VStack(a, svg.Spacer(height=7), b)
    assert _box(b).y == 17


def test_fixed_spacer_does_not_take_free_space() -> None:
    a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
    svg.HStack(a, svg.Spacer(width=5), svg.Spacer(), b, width=100)
    assert _box(b).x == 90


def test_cross_size_makes_the_stack_thicker() -> None:
    row = svg.HStack(svg.rect(0, 0, 10, 10), svg.Spacer(height=30))
    assert _box(row).height == 30


def test_size_is_kept_in_params() -> None:
    assert svg.Spacer(width=4).to_params() == {"grow": 1.0, "width": 4}
