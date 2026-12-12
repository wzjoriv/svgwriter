"""Glyph outlines kept once per face and glyph, scaled exactly to every size."""

import pytest

from svgwriter._internal._typography import _outlines
from svgwriter._internal._typography._fonts import font_for
from svgwriter._internal._typography._outlines import glyph_outline
from svgwriter.ops import from_skia


@pytest.mark.parametrize("family", ["sans-serif", "serif", "monospace"])
@pytest.mark.parametrize("size", [0.5, 7, 13.37, 64, 101.3, 720])
def test_scaled_outlines_equal_the_paths_skia_makes(family, size):
    font = font_for("a", family, size)
    for glyph in font.textToGlyphs("aQ&W%g"):
        assert glyph_outline(font, glyph) == from_skia(font.getPath(glyph))


def test_one_outline_serves_every_size():
    _outlines._KEPT.clear()
    glyph = font_for("a", "sans-serif", 10).textToGlyphs("a")[0]
    for size in (8, 9, 10, 11.5):
        glyph_outline(font_for("a", "sans-serif", size), glyph)
    assert len(_outlines._KEPT) == 1


def test_a_glyph_without_a_path_has_no_outline():
    font = font_for(" ", "sans-serif", 12)
    outline = glyph_outline(font, font.textToGlyphs(" ")[0])
    assert outline is None or len(outline) == 0
