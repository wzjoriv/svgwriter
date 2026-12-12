"""Pair kerning read through HarfBuzz."""

from svgwriter._internal._typography._fonts import font_for
from svgwriter._internal._typography._shaping import pair_kerning


def test_kerned_pairs_close_up_and_plain_pairs_stay():
    font = font_for("A", "sans-serif", 100)
    assert pair_kerning(font, "AV")[0] < 0
    assert pair_kerning(font, "To")[0] < 0
    assert pair_kerning(font, "AB") == (0.0, 0.0)


def test_kerning_scales_with_the_font_size():
    small, large = font_for("A", "sans-serif", 10), font_for("A", "sans-serif", 100)
    assert pair_kerning(large, "AV")[0] == 10 * pair_kerning(small, "AV")[0]
