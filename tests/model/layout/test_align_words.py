from __future__ import annotations

import pytest

import svgwriter as svg

SIDES = {svg.VStack: ("left", "right"), svg.HStack: ("top", "bottom")}
ALONG = {svg.VStack: ("top", "bottom"), svg.HStack: ("left", "right")}


def stack(kind, **options):
    return kind(svg.rect(0, 0, 20, 20), svg.rect(0, 0, 10, 10), width=60, height=60, **options)


@pytest.mark.parametrize("kind", [svg.VStack, svg.HStack])
@pytest.mark.parametrize(("side", "word"), [(0, "start"), (1, "end")])
def test_a_stack_reads_the_sides_across_its_axis_as_start_and_end(kind, side, word):
    by_side, by_word = stack(kind, align=SIDES[kind][side]), stack(kind, align=word)
    assert by_side.align_items == word
    assert by_side[1].bbox == by_word[1].bbox
    later = stack(kind)
    later.align_items = SIDES[kind][side]
    assert later[1].bbox == by_word[1].bbox


@pytest.mark.parametrize("kind", [svg.VStack, svg.HStack])
@pytest.mark.parametrize(("side", "word"), [(0, "start"), (1, "end")])
def test_a_stack_reads_the_sides_along_its_axis_in_justify(kind, side, word):
    by_side, by_word = stack(kind, justify=ALONG[kind][side]), stack(kind, justify=word)
    assert by_side.justify_content == word
    assert by_side[0].bbox == by_word[0].bbox


@pytest.mark.parametrize("kind", [svg.VStack, svg.HStack])
@pytest.mark.parametrize("keyword", ["align", "justify"])
def test_a_side_of_the_wrong_axis_is_named_as_the_problem(kind, keyword):
    wrong = (ALONG if keyword == "align" else SIDES)[kind][0]
    with pytest.raises(ValueError, match=rf"{kind.__name__} takes {keyword}=.*'start' \(or '\w+'\).*not '{wrong}', which is a"):
        stack(kind, **{keyword: wrong})


@pytest.mark.parametrize("kind", [svg.VStack, svg.HStack])
@pytest.mark.parametrize("word", ["middle", "centre"])
def test_middle_and_centre_are_center_in_every_stack_keyword(kind, word):
    spelled = stack(kind, align=word, justify=word)
    assert (spelled.align_items, spelled.justify_content) == ("center", "center")
    assert spelled[1].bbox == stack(kind, align="center", justify="center")[1].bbox


def test_grid_align_is_vertical_and_justify_horizontal():
    def grid(**options):
        return svg.Grid(svg.rect(0, 0, 4, 4), columns=[10], rows=[10], **options)

    assert grid(align="bottom")[0].bbox == grid(align="end")[0].bbox
    assert grid(justify="right")[0].bbox == grid(justify="end")[0].bbox
    assert grid(align="top", justify="left").align_items == "start"
    with pytest.raises(ValueError, match="which is a horizontal side"):
        grid(align="left")
    with pytest.raises(ValueError, match="which is a vertical side"):
        grid(justify="bottom")


@pytest.mark.parametrize(("side", "word"), [("left", "start"), ("right", "end")])
def test_a_text_block_aligns_left_and_right(side, word):
    block = svg.TextBlock("two words", width=200, align=side)
    assert block.text_align == word
    with pytest.raises(ValueError, match="TextBlock takes align="):
        svg.TextBlock("x", align="top")  # type: ignore[arg-type]


@pytest.mark.parametrize(("name", "short"), [("top_center", "top"), ("center_left", "left"), ("bottom-middle", "bottom"),
                                             ("centre", "center"), ("bottom-right", "bottom_right")])
def test_an_overlay_takes_every_box_point_name(name, short):
    def overlay(align):
        dot = svg.rect(0, 0, 4, 4)
        svg.Overlay(svg.rect(0, 0, 20, 20), dot, align=align)
        return dot.bbox

    assert overlay(name) == overlay(short)
    assert svg.Overlay(svg.rect(0, 0, 4, 4), align=name).align_items == short
