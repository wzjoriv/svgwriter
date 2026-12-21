from __future__ import annotations

import pytest

import svgwriter as svg

pytestmark = pytest.mark.pure

RED = "#ff0000"


@pytest.mark.parametrize(("text", "expected"), [
    ("oklch(62.8% 0.2577 29.23)", RED),
    ("oklch(0.628 0.2577 29.23deg)", RED),
    ("oklab(0.628 0.2249 0.1258)", RED),
    ("lab(54.29 80.8 69.89)", RED),
    ("lch(54.29 106.84 40.85)", RED),
    ("color(srgb 1 0 0)", RED),
    ("color(display-p3 0.9175 0.2003 0.1386)", RED),
    ("color(a98-rgb 0.8584 0 0)", RED),
    ("color(rec2020 0.7919 0.2309 0.0739)", RED),
    ("color(xyz-d65 0.4124 0.2126 0.0193)", RED),
    ("color(xyz-d50 0.4361 0.2225 0.0139)", RED),
    ("color(srgb-linear 0.2158 0.2158 0.2158)", "#808080"),
    ("hwb(120 20% 30%)", "#33b233"),
    ("hwb(0 60% 60%)", "#808080"),
    ("hsv(240 100% 100%)", "#0000ff"),
    ("hsva(0, 0%, 100%, 0.5)", "#ffffff80"),
    ("rgb(255 0 0 / 50%)", "#ff000080"),
    ("rgb(none 128 255)", "#0080ff"),
    ("rgb(100% 0 0)", RED),
    ("rgb(1 0 0)", "#010000"),
    ("hsl(120 100 50)", "#00ff00"),
    ("hsl(0.5turn 100% 50%)", "#00ffff"),
])
def test_css_color_4_reference_values(text: str, expected: str) -> None:
    assert svg.Color.from_string(text).hex == expected


def test_out_of_gamut_colors_are_clipped() -> None:
    assert svg.Color.from_string("color(display-p3 0 1 0)").hex == "#00ff00"
    assert all(0.0 <= c <= 1.0 for c in svg.Color.from_string("lab(100 -200 200)").rgb)


@pytest.mark.parametrize("text", ["color(prophoto-rgb 1 0 0)", "oklch(1 2)", "lab(1 2 3 4 5)", "rgb(a b c)",
                                  "rgb(1 2 3 /)"])
def test_bad_functions_are_rejected(text: str) -> None:
    with pytest.raises(ValueError):
        svg.Color.from_string(text)


class TestMix:
    def test_spaces(self) -> None:
        red = svg.Color.from_string("red")
        assert red.mix("blue").hex == "#800080"
        assert red.mix("blue", space="srgb-linear").hex == "#bc00bc"
        assert red.mix("blue", space="srgb_linear").hex == "#bc00bc"
        assert red.mix("blue", space="xyz").hex == red.mix("blue", space="xyz-d50").hex == "#bc00bc"
        assert red.mix("blue", space="oklab").hex == "#8c53a2"
        assert red.mix("blue", space="oklch").hex == "#ba00c2"
        assert red.mix("blue", 0, space="oklch").hex == RED

    def test_unknown_space(self) -> None:
        with pytest.raises(ValueError, match="color space"):
            svg.Color.from_string("red").mix("blue", space="linear")  # type: ignore[arg-type]

    @pytest.mark.parametrize(("hue", "expected"), [("shorter", "#ff00ff"), ("longer", "#00ff00"),
                                                   ("increasing", "#00ff00"), ("decreasing", "#ff00ff")])
    @pytest.mark.parametrize("space", ["hsl", "hwb"])
    def test_hue_methods_in_hsl_and_hwb(self, space: str, hue: str, expected: str) -> None:
        # red is at 0 degrees and blue at 240: the short way passes 300 (magenta), the long way 120 (lime)
        assert svg.Color.from_string("red").mix("blue", space=space, hue=hue).hex == expected  # type: ignore[arg-type]

    @pytest.mark.parametrize(("hue", "expected"), [("shorter", 326.64), ("longer", 146.64),
                                                   ("increasing", 146.64), ("decreasing", 326.64)])
    def test_oklch_hue_methods_match_css(self, hue: str, expected: float) -> None:
        # CSS Color 4 values of red and blue in OKLCH; the mixed hue is the mean of the adjusted hues
        red, blue = svg.Color.from_string("oklch(0.62796 0.25768 29.2339)"), svg.Color.from_string("oklch(0.45201 0.31321 264.052)")
        lightness, chroma, mixed = red.mix(blue, space="oklch", hue=hue).to("oklch").channels  # type: ignore[arg-type]
        assert mixed == pytest.approx(expected, abs=0.01)
        assert (lightness, chroma) == pytest.approx((0.539985, 0.285445), abs=1e-5)

    def test_lch_mix_matches_css_color_5(self) -> None:
        # color-mix(in lch, peru 40%, palegoldenrod) is lch(79.7256 40.448 84.771) in CSS Color 5
        mixed = svg.Color.from_string("peru").mix("palegoldenrod", 0.6, space="lch")
        assert svg.Color([79.7256, 40.448, 84.771], space="lch").delta(mixed) < 1e-3

    def test_mix_premultiplies_alpha_like_css_color_5(self) -> None:
        # color-mix(in srgb, rgb(255 0 0 / .5), blue) is rgb(85 0 170 / .75): the half-transparent red weighs half
        mixed = svg.Color.from_string("rgb(255 0 0 / 0.5)").mix("blue")
        assert mixed.a == pytest.approx(0.75)
        assert tuple(round(c * 255) for c in mixed.rgb) == (85, 0, 170)
        # color-mix(in hsl, hsl(0 100% 50% / .5), hsl(240 100% 50%)) is hsl(300 100% 50% / .75)
        hsl = svg.Color.from_string("hsl(0 100% 50% / 0.5)").mix("hsl(240 100% 50%)", space="hsl")
        assert (hsl.hex, round(hsl.a, 2)) == ("#ff00ffbf", 0.75)
        # a fully transparent color adds alpha but no tint
        clear = svg.Color(0, 1, 0, 0).mix("red")
        assert (clear.hex, clear.a) == ("#ff000080", 0.5)
        assert svg.Color(0, 1, 0, 0).mix(svg.Color(0, 0, 1, 0)).a == 0

    def test_opaque_mix_is_unchanged_by_premultiplying(self) -> None:
        assert svg.Color.from_string("red").mix("blue", space="oklab").hex == "#8c53a2"

    def test_gray_takes_the_other_hue(self) -> None:
        tint = svg.Color.from_string("oklch(0.6 0.2 30)").mix("white", 0.5, space="oklch")
        assert tint.to("oklch").channels[2] == pytest.approx(30)

    def test_hue_method_needs_a_polar_space(self) -> None:
        with pytest.raises(ValueError, match="needs a space with a hue"):
            svg.Color.from_string("red").mix("blue", space="oklab", hue="longer")
        with pytest.raises(ValueError, match="hue method"):
            svg.Color.from_string("red").mix("blue", space="oklch", hue="sideways")  # type: ignore[arg-type]

    def test_to_css_takes_mix_names(self) -> None:
        red = svg.Color.from_string("red")
        assert red.to_css("srgb_linear") == red.to_css("srgb-linear") == "color(srgb-linear 1 0 0)"
        assert red.to_css("xyz").startswith("color(xyz ")
        with pytest.raises(ValueError):
            red.to_css("linear")  # type: ignore[arg-type]


class TestAdjust:
    def test_hue_and_saturation(self) -> None:
        red = svg.Color.from_string("red")
        assert red.hue_rotate(240).hex == "#0000ff" and red.complement().hex == "#00ffff"
        assert red.desaturate(1).hex == "#808080" and red.desaturate(1).saturate(1).hex == RED

    def test_gray_and_invert(self) -> None:
        gray = svg.Color.from_string("#3366cc").grayscale()
        assert gray.uint8[0] == gray.uint8[1] == gray.uint8[2]
        assert svg.Color.from_string("white").invert().hex == "#000000"

    def test_contrast_and_readable(self) -> None:
        navy, yellow = svg.Color.from_string("navy"), svg.Color.from_string("yellow")
        assert navy.contrast(yellow) == pytest.approx(yellow.contrast(navy))
        assert svg.Color.from_string("white").contrast("white") == pytest.approx(1.0)
        assert navy.is_dark and yellow.is_light
        assert navy.readable().hex == "#ffffff" and yellow.readable().hex == "#000000"
        assert navy.readable("#111111", "#eeeeee").hex == "#eeeeee"
