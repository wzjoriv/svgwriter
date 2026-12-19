"""Pair kerning in text layout: on by default as in browsers, off with ``font-kerning: none``."""

import pytest

import svgwriter as svg
from svgwriter.ops import text_outline, text_width
from svgwriter.ops._text_ops import glyph_shape, layout_glyphs


def advances(text):
    return [box.advance for box in text.glyph_boxes()]


def plain(chars, size=100):
    return [glyph_shape(char, "sans-serif", size)[1] for char in chars]


def test_text_kerns_by_default():
    kerned = advances(svg.Text("AV", font_size=100))
    assert kerned[0] < plain("AV")[0]
    assert kerned[1] == plain("AV")[1]


@pytest.mark.parametrize("where", ["style", "attribute", "parent"])
def test_font_kerning_none_turns_it_off(where):
    if where == "parent":
        text = svg.Text("AV", font_size=100)
        svg.Group(text, style="font-kerning: none")
    elif where == "style":
        text = svg.Text("AV", font_size=100, style="font-kerning: none")
    else:
        text = svg.Text("AV", font_size=100)
        text.set("font-kerning", "none")
    assert advances(text) == plain("AV")


def test_a_new_position_breaks_the_pair():
    assert advances(svg.Text("AV", x=[0, 200], font_size=100)) == plain("AV")
    assert advances(svg.Text("AV", dx=[0, 5], font_size=100))[0] < plain("AV")[0]


def test_a_kerned_run_fits_the_box_and_the_anchor():
    text = svg.Text("AVAV", font_size=100, text_anchor="end")
    boxes = text.glyph_boxes()
    assert boxes[-1].x + boxes[-1].advance == pytest.approx(0)
    assert boxes[0].x == pytest.approx(-text_width("AVAV", font_size=100))


@pytest.mark.parametrize("sample", ["AVATAR To", "AVATAR Tô"])
def test_measuring_and_outlines_agree_with_the_layout(sample):
    boxes = svg.Text(sample, font_size=40, xml_space="preserve").glyph_boxes()
    width = boxes[-1].x + boxes[-1].advance - boxes[0].x
    assert text_width(sample, font_size=40) == pytest.approx(width)
    assert text_width(sample, font_size=40, font_kerning="none") > width
    assert text_outline(sample, font_size=40).bbox.width < text_outline(sample, font_size=40, font_kerning="none").bbox.width


def test_layout_glyphs_kerns_unless_told_not_to():
    kerned = layout_glyphs("AV", size=100)
    loose = layout_glyphs("AV", size=100, font_kerning="none")
    assert kerned[1].x < loose[1].x
    assert layout_glyphs("AV", size=100, x=(0, 70))[0].advance == loose[0].advance


def test_text_blocks_wrap_by_kerned_widths():
    words = "AVATAR To Ty " * 4
    kerned = svg.TextBlock(words, font_size=20)
    loose = svg.TextBlock(words, font_size=20, style="font-kerning: none")
    assert kerned.bbox.width < loose.bbox.width
