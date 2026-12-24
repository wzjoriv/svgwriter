"""``HStack(align="baseline")`` lines the first baselines of text up."""

import pytest

import svgwriter as svg
from svgwriter.model.pathdata.data import BBox


def _box(element: svg.Element) -> BBox:
    box = element.bbox
    assert box is not None
    return box


def test_texts_of_different_sizes_share_a_baseline() -> None:
    small, large = svg.text("Pricing", font_size=12), svg.text("Plan", font_size=30)
    svg.HStack(small, large, align="baseline")
    assert small.baseline_left.y == pytest.approx(large.baseline_left.y)
    assert _box(small).y != _box(large).y


def test_same_size_words_with_descenders_line_up() -> None:
    first, second = svg.text("Pricing"), svg.text("Product")
    svg.HStack(first, second, align="baseline", gap=6)
    assert first.baseline_left.y == pytest.approx(second.baseline_left.y)


def test_a_shape_sits_on_the_baseline_with_its_bottom() -> None:
    label, dot = svg.text("Total", font_size=20), svg.rect(0, 0, 8, 8)
    svg.HStack(label, dot, align="baseline")
    assert _box(dot).y + _box(dot).height == pytest.approx(label.baseline_left.y)


def test_row_height_covers_the_children() -> None:
    small, large = svg.text("a", font_size=12), svg.text("B", font_size=30)
    row = svg.HStack(small, large, align="baseline")
    assert _box(row).height >= _box(large).height


def test_columns_cannot_align_to_a_baseline() -> None:
    with pytest.raises(ValueError, match="HStack"):
        svg.VStack(svg.text("a"), align="baseline")


def test_unknown_alignment_names_baseline() -> None:
    with pytest.raises(ValueError, match="baseline"):
        svg.HStack(align="upper")  # type: ignore[arg-type]
