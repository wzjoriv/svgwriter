"""Perceptual operations on ink colours: worked in Oklab, kept in their own space, black kept on its plate."""

from __future__ import annotations

import numpy as np
import pytest
from lcms2 import Profile

import svgwriter as svg

BLACK = svg.Color([0, 0, 0, 0.8], space="cmyk")
ORANGE = svg.Color([0, 0.6, 0.9, 0], space="cmyk")


def _black_only(color: svg.Color, black: int = 3) -> bool:
    return bool(np.allclose(np.delete(color.channels, black, axis=-1), 0.0, atol=1e-6))


@pytest.mark.parametrize("operation", [
    lambda c: c.lighten(0.2), lambda c: c.darken(0.1), lambda c: c.mix("white", 0.3), lambda c: c.mix("black", 0.3),
    lambda c: c.tint(0.4), lambda c: c.shade(0.4),
])
def test_black_only_stays_black_only(operation):
    result = operation(BLACK)
    assert result.space == "cmyk" and _black_only(result)


def test_black_only_steps_are_exact():
    assert BLACK.lighten(0.3).channels.tolist() == pytest.approx([0, 0, 0, 0.5])
    assert BLACK.mix("white", 0.5).channels.tolist() == pytest.approx([0, 0, 0, 0.4])


def test_black_only_on_a_named_ink_profile():
    from lcms2.icc._io.colorant_tags import encode_colorant_table
    from lcms2.icc._pcs import encode_lab_pcs

    profile = Profile("Coated CMYK")
    labs = np.array([[50.0, -20.0, 30.0], [60.0, 40.0, 10.0], [90.0, -5.0, 80.0], [5.0, 0.0, 0.0]])
    codes = np.rint(encode_lab_pcs(labs) * 65535.0).astype(int)
    names = ("Cyan", "Magenta", "Yellow", "Black")
    profile.write_tag_raw("clrt", encode_colorant_table(zip(names, codes.tolist(), strict=True)))
    black = svg.Color({"Black": 0.6}, profile=profile.to_bytes())
    assert _black_only(black.lighten(0.2)) and _black_only(black.tint(0.5))


def test_colours_stay_in_their_space_and_change_lightness():
    lighter = ORANGE.lighten(0.1)
    assert lighter.space == "cmyk"
    assert lighter.to("oklab").channels[0] > ORANGE.to("oklab").channels[0]
    assert ORANGE.mix("blue").space == "cmyk"
    assert ORANGE.saturate(0.1).space == "cmyk" and ORANGE.grayscale().space == "cmyk"


def test_mix_converts_the_other_colour_into_this_space():
    assert svg.Color.from_string("white").mix(BLACK).space == "srgb"
    assert BLACK.mix(svg.Color.from_string("white")).space == "cmyk"


def test_arrays_match_single_colours():
    inks = svg.Color(np.array([[0, 0, 0, 0.8], [0, 0.6, 0.9, 0]]), space="cmyk")
    np.testing.assert_allclose(inks.lighten(0.1).channels[0], BLACK.lighten(0.1).channels, atol=1e-6)
    np.testing.assert_allclose(inks.lighten(0.1).channels[1], ORANGE.lighten(0.1).channels, atol=1e-6)
    np.testing.assert_allclose(inks.mix("white", 0.25).channels[0], BLACK.mix("white", 0.25).channels, atol=1e-6)


def test_grey_mix_in_oklab_stays_neutral():
    grey = svg.Color.from_string("#808080").mix("white", 0.5, space="oklab").to("oklab").channels
    assert grey[1:] == pytest.approx([0, 0], abs=1e-6)


def test_gradient_of_inks_interpolates_ink():
    ramp = svg.LinearGradient.from_colors(svg.Color([[0, 0, 0, 0], [0, 0, 0, 1]], space="cmyk"))
    middle = ramp.at(0.5)
    assert middle.space == "cmyk"
    assert middle.channels.tolist() == pytest.approx([0, 0, 0, 0.5])


def test_cmyk_profile_to_cmyk_keeps_black_ink_alone():
    from lcms2 import Profile

    press = Profile("Coated CMYK")
    tint = svg.Color([0, 0, 0, 0.4], profile=press).to("cmyk")
    assert tint.space == "cmyk" and tint.channels.tolist() == [0.0, 0.0, 0.0, 0.4]
    assert svg.Color([0.1, 0.5, 0.9, 0], profile=press).to("cmyk").channels[2] > 0.5
