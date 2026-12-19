from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg

TEAL = svg.Color.from_string("#0f766e")


@pytest.mark.parametrize("method", ["tint", "shade"])
def test_tint_and_shade_keep_the_oklab_hue(method):
    _, _, hue = TEAL.to("oklch").channels
    for amount in (0.2, 0.5, 0.8):
        result = svg.Color(getattr(TEAL, method)(amount).to("oklab").channels, space="oklab")
        assert result.to("oklch").channels[2] == pytest.approx(hue, abs=1.5)


def test_tint_and_shade_reach_white_and_black_and_keep_alpha():
    assert TEAL.tint(1).hex == "#ffffff"
    assert TEAL.shade(1).hex == "#000000"
    assert TEAL.tint(0).hex == TEAL.hex
    assert TEAL.with_alpha(0.5).tint(0.3).a == 0.5


def test_tint_steps_are_even_in_oklab_lightness():
    lightness = [TEAL.tint(step / 4).to("oklab").channels[0] for step in range(5)]
    gaps = [b - a for a, b in zip(lightness, lightness[1:], strict=False)]
    assert gaps == pytest.approx([gaps[0]] * 4, rel=0.05)


def test_tint_of_a_wide_gamut_color_stays_wide():
    green = svg.Color.from_string("color(display-p3 0 1 0)")
    assert not green.tint(0.1).in_gamut
    assert green.tint(0.1).space == "oklab"


@pytest.mark.parametrize(("levels", "expected"), [(2, "#00ffff"), (3, "#8080ff"), (5, "#4080bf")])
def test_posterize_rounds_each_channel_to_even_levels(levels, expected):
    assert svg.Color.from_string("#5a9ad0").posterize(levels).hex == expected


def test_posterize_needs_two_steps():
    with pytest.raises(ValueError, match="at least 2"):
        TEAL.posterize(1)


def test_sepia_follows_the_css_filter_matrix():
    r, g, b = 0.2, 0.4, 0.8
    toned = svg.Color(r, g, b).sepia()
    assert toned.rgb == pytest.approx((0.393 * r + 0.769 * g + 0.189 * b, 0.349 * r + 0.686 * g + 0.168 * b,
                                       0.272 * r + 0.534 * g + 0.131 * b))
    assert svg.Color(r, g, b).sepia(0).rgb == pytest.approx((r, g, b))
    assert svg.Color(1, 1, 1).sepia().hex == "#ffffef"


def test_gamma_raises_channels_to_a_power():
    assert svg.Color(0.5, 0.25, 1, 0.3).gamma(2).rgba == pytest.approx((0.25, 0.0625, 1, 0.3))
    with pytest.raises(ValueError, match="above 0"):
        TEAL.gamma(0)


def test_tint_and_shade_take_a_space():
    blue = svg.Color.from_string("blue")
    assert blue.tint(0.5, space="srgb").hex == "#8080ff"
    assert blue.tint(0.5, space="srgb").hex != blue.tint(0.5).hex
    assert TEAL.shade(0.5, space="srgb").hex == "#083b37"
    assert TEAL.tint(0.5, space="oklab").hex == TEAL.tint(0.5).hex
    assert TEAL.tint(0.5, space="srgb-linear").hex != TEAL.tint(0.5).hex


def test_tint_space_on_an_array():
    colors = svg.Color(np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0]]), space="srgb")
    assert colors.tint(0.5, space="srgb")[0].hex == "#8080ff"


@pytest.mark.parametrize("method, args", [("posterize", (3,)), ("sepia", ()), ("gamma", (2,))])
def test_channel_tones_default_to_srgb_and_take_rgb_spaces(method, args):
    color = svg.Color.from_string("#3366cc")
    assert getattr(color, method)(*args, space="srgb").hex == getattr(color, method)(*args).hex
    assert getattr(color, method)(*args, space="srgb-linear").hex != getattr(color, method)(*args).hex
    assert getattr(color, method)(*args, space="display-p3").a == 1.0


@pytest.mark.parametrize("method, args", [("posterize", (3,)), ("sepia", ()), ("gamma", (2,))])
def test_channel_tones_reject_non_rgb_spaces(method, args):
    with pytest.raises(ValueError, match="not an RGB space"):
        getattr(TEAL, method)(*args, space="lab")


def test_gamma_in_linear_light():
    assert svg.Color(0.5, 0.5, 0.5).gamma(2, space="srgb-linear").hex == "#3c3c3c"
