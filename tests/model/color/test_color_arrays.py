"""Color with a shape: arrays of colors matching single colors element by element."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.elements.structure import Pixels

NAMES = ["red", "#80808080", "teal", "white", "black", "oklch(0.7 0.1 200)", "hsl(30 60% 40%)"]
SPACES = ["srgb", "oklab", "oklch", "lab", "lch", "hsl", "hwb", "display-p3", "xyz-d50"]
POLAR = ("hsl", "hwb", "lch", "oklch")


def _same(array: svg.Color, colors: list[svg.Color]) -> None:
    assert array.shape == (len(colors),)
    for got, want in zip(array, colors, strict=True):
        assert got.hex == want.hex
        np.testing.assert_allclose(got.rgba, want.rgba, atol=1e-6)


class TestShapes:
    def test_one_color_stays_plain(self):
        for one in (svg.Color([1.0, 0.0, 0.0]), svg.Color("red"), svg.Color(svg.colors.red)):
            assert one.shape == () and type(one) is svg.Color and one.hex == "#ff0000"
        assert svg.Color([0.0, 0.0, 1.0, 0.5]).a == 0.5

    def test_list_of_colors(self):
        colors = svg.Color(NAMES)
        assert colors.shape == (len(NAMES),) and len(colors) == len(NAMES) and colors.has_alpha
        assert colors.hex.tolist() == [svg.Color.from_string(name).hex for name in NAMES]
        assert isinstance(colors, svg.Color)

    def test_grid_with_alpha_last(self):
        grid = svg.Color(np.random.default_rng(1).random((2, 3, 4)))
        assert grid.shape == (2, 3) and grid.channels.shape == (2, 3, 3) and grid.alpha.shape == (2, 3)
        assert grid[1].shape == (3,) and type(grid[1, 2]) is svg.Color
        assert grid[1, 2].a == pytest.approx(grid.alpha[1, 2])
        assert np.asarray(grid).shape == (2, 3, 4) and len(list(grid)) == 2

    def test_wrong_channels_name_the_space(self):
        with pytest.raises(ValueError, match=r"oklab needs 3 channels \(4 with alpha\), got 5"):
            svg.Color(np.zeros((2, 5)), "oklab")

    def test_scalar_alpha_stays_scalar(self):
        many = svg.Color(np.zeros((1000, 3)), alpha=0.5)
        assert many.alpha == 0.5 and many[3:5].alpha == 0.5 and many[3].a == 0.5
        assert np.asarray(many).shape == (1000, 4) and many.to("oklab").alpha == 0.5
        assert np.asarray(svg.Color(np.zeros((4, 3)))).shape == (4, 3)

    def test_alpha_broadcasts_or_raises(self):
        grid = svg.Color(np.zeros((2, 3, 3)), alpha=np.array([0.0, 0.5, 1.0]))
        assert grid[1, 1].a == 0.5 and grid[1].alpha.tolist() == [0.0, 0.5, 1.0]
        with pytest.raises(ValueError, match="broadcast"):
            svg.Color(np.zeros((2, 3, 3)), alpha=np.ones(2))
        with pytest.raises(ValueError, match="0..1"):
            svg.Color(np.zeros((2, 3)), alpha=2)
        with pytest.raises(ValueError, match="twice"):
            svg.Color(np.zeros((2, 4)), alpha=0.5)

    def test_writable_channels_and_unhashable(self):
        colors = svg.Color(np.zeros((2, 3)))
        colors.channels[0, 0] = 1
        assert colors[0].hex == "#ff0000"
        with pytest.raises(TypeError):
            hash(colors)

    def test_equality_is_per_color(self):
        colors = svg.Color(["red", "blue"])
        assert (colors == svg.colors.red).tolist() == [True, False]
        assert (svg.colors.red == colors).tolist() == [True, False]
        assert (colors != svg.Color(["red", "lime"])).tolist() == [False, True]
        assert svg.colors.red == svg.Color.from_string("red")


class TestScalarOnly:
    def test_attributes_take_one_color(self):
        with pytest.raises(ValueError, match=r"one color.*\(2,\)"):
            svg.Rect(0, 0, 1, 1, fill=svg.Color(["red", "blue"]))
        with pytest.raises(ValueError, match="one color"):
            svg.colors.as_color(svg.Color(["red", "blue"]))

    def test_text_output_needs_one_color(self):
        colors = svg.Color(["red", "blue"])
        for method in (colors.to_css, colors.svg_value):
            with pytest.raises(TypeError, match="single color"):
                method()
        assert "shape=(2,)" in str(colors)


class TestMatchesColor:
    @pytest.mark.parametrize("space", SPACES)
    def test_to_round_trips(self, space):
        colors = svg.Color(NAMES)
        there = colors.to(space)
        assert there.space == svg.Color([0, 0, 0], space).to(space).space
        for got, name in zip(there.channels, NAMES, strict=True):
            np.testing.assert_allclose(got, svg.Color.from_string(name).to(space).channels, atol=1e-6)
        np.testing.assert_allclose(there.to("srgb").channels, colors.channels, atol=1e-5)
        single = svg.Color.from_string("teal").to(space)
        assert single.space == there.space and single.hex == "#008080"

    @pytest.mark.parametrize("amount", [-0.3, 0.1, 0.6])
    def test_lighten_and_darken(self, amount):
        colors = svg.Color(NAMES)
        _same(colors.lighten(amount), [svg.Color.from_string(n).lighten(amount) for n in NAMES])
        _same(colors.darken(amount), [svg.Color.from_string(n).darken(amount) for n in NAMES])

    @pytest.mark.parametrize("space", SPACES)
    @pytest.mark.parametrize("hue", ["shorter", "longer", "increasing", "decreasing"])
    def test_mix(self, space, hue):
        if hue != "shorter" and space not in POLAR:
            pytest.skip("hue methods need a polar space")
        others = list(reversed(NAMES))
        weights = np.linspace(0, 1, len(NAMES))
        mixed = svg.Color(NAMES).mix(svg.Color(others), weights, space=space, hue=hue)
        expected = [svg.Color.from_string(a).mix(b, w, space=space, hue=hue)
                    for a, b, w in zip(NAMES, others, weights, strict=True)]
        _same(mixed, expected)

    @pytest.mark.parametrize("name", ["saturate", "tint", "hue_rotate", "delta", "contrast"])
    def test_other_methods_run_color_by_color(self, name):
        colors = svg.Color(NAMES)
        argument = "navy" if name in ("delta", "contrast") else 0.3
        got = getattr(colors, name)(argument)
        want = [getattr(svg.Color.from_string(n), name)(argument) for n in NAMES]
        if isinstance(want[0], svg.Color):
            _same(got, want)
        else:
            np.testing.assert_allclose(got, want)
        np.testing.assert_allclose(colors.luminance, [svg.Color.from_string(n).luminance for n in NAMES])


class TestBroadcasting:
    def test_single_color_with_a_grid(self):
        grid = svg.Color(np.random.default_rng(3).random((4, 5, 3)))
        for mixed in (svg.colors.red.mix(grid, 0.25), grid.mix(svg.colors.red, 0.75)):
            assert mixed.shape == (4, 5)
            assert mixed[2, 3].hex == svg.colors.red.mix(grid[2, 3], 0.25).hex

    def test_weights_and_amounts_as_arrays(self):
        t = np.linspace(0, 1, 6).reshape(2, 3)
        colormap = svg.colors.red.mix("blue", t, space="oklab")
        assert colormap.shape == (2, 3) and colormap[1, 2].hex == "#0000ff"
        assert svg.colors.gray.lighten(np.array([0.1, 0.2])).hex.tolist() == [
            svg.colors.gray.lighten(0.1).hex, svg.colors.gray.lighten(0.2).hex]

    def test_mix_interpolates_alpha(self):
        mixed = svg.Color(np.zeros((2, 3)), alpha=0.2).mix(svg.Color(np.ones((2, 3))), 0.5)
        assert mixed.alpha == pytest.approx(0.6)


class TestPixels:
    def test_round_trip(self):
        rng = np.random.default_rng(2)
        photo = svg.Image(rng.random((4, 5, 3)), alpha=rng.random((4, 5)))
        pixels = photo.pixels
        colors = pixels.color.to("oklch")
        assert colors.shape == (4, 5) and colors.space == "oklch" and colors.alpha.shape == (4, 5)
        back = svg.Image(colors)
        np.testing.assert_allclose(back.to_array("srgb"), photo.to_array(), atol=1e-5)
        np.testing.assert_allclose(np.broadcast_to(back.alpha, (4, 5, 1)), np.broadcast_to(photo.alpha, (4, 5, 1)))

    def test_setter_keeps_or_replaces_alpha(self):
        pixels = Pixels.from_array(np.full((2, 2, 3), 0.5), alpha=0.25)
        pixels.color = pixels.color.opaque.to("oklab").darken(0.5)
        assert pixels.alpha == 0.25 and np.allclose(pixels.to_array(), 0.0, atol=1e-6)
        pixels.color = svg.Color(np.ones((2, 2, 3)), alpha=0.5)
        assert pixels.alpha == 0.5
        with pytest.raises(TypeError):
            pixels.color = svg.colors.red

    def test_gray_pixels_read_as_three_channels(self):
        colors = Pixels.from_array(np.full((2, 2), 0.5)).color
        assert colors.channels.shape == (2, 2, 3) and colors.alpha is None

    def test_alpha_given_twice(self):
        with pytest.raises(ValueError, match="twice"):
            Pixels.from_array(svg.Color(np.zeros((1, 1, 3)), alpha=0.5), alpha=0.5)

    def test_batch_fill(self):
        dots = svg.batch.circles([0, 1], 0, 1, fill=svg.Color(["red", "blue"], alpha=[1, 0.5]).to("oklab"))
        text = dots.to_string()
        assert 'fill="#ff0000"' in text and 'fill="#0000ff"' in text and 'fill-opacity="0.5"' in text


class TestGradients:
    @pytest.mark.parametrize("kind", [svg.LinearGradient, svg.RadialGradient])
    def test_stops_from_a_color_array(self, kind):
        colors = svg.Color(["red", "lime", "blue"], alpha=[1, 0.5, 1])
        for gradient in (kind(colors), kind.from_colors(colors), kind.from_colors(colors, offsets=[0, 0.2, 1])):
            assert [s.get("stop-opacity") for s in gradient] == [1, 0.5, 1]
        assert [s.get("offset") for s in kind.from_colors(colors, offsets=[0, 0.2, 1])] == [0, 0.2, 1]
        with pytest.raises(ValueError, match="one value per stop"):
            kind.from_colors(colors, offsets=[0, 1])
        with pytest.raises(ValueError, match="at least two stops"):
            kind(svg.colors.red)
        with pytest.raises(ValueError, match="1-D"):
            kind(svg.Color(np.zeros((2, 2, 3))))

    @pytest.mark.parametrize("kind", [svg.LinearGradient, svg.RadialGradient])
    def test_at_samples_like_a_color_map(self, kind):
        gradient = kind.from_stops([(0, "black"), (0.5, "red", 0.5), (1, "white")])
        assert gradient.at(0).hex == "#000000" and gradient.at(2).hex == "#ffffff"
        middle = gradient.at(0.25)
        assert middle.shape == () and middle.hex == "#800000bf"
        gray = np.random.default_rng(4).random((3, 4))
        mapped = gradient.at(gray)
        assert mapped.shape == (3, 4) and mapped[1, 2].hex == gradient.at(float(gray[1, 2])).hex
        assert svg.Image(mapped).pixels.shape == (3, 4)

    def test_at_in_linear_light(self):
        gradient = svg.LinearGradient.horizontal(svg.Color(["black", "white"]))
        assert gradient.at(0.5).hex == "#808080"
        gradient.set("color-interpolation", "linearRGB")
        assert gradient.at(0.5).hex == "#bcbcbc"


@pytest.mark.parametrize("space", POLAR)
def test_translucent_gray_takes_the_other_hue(space):
    hue = {"hsl": 0, "hwb": 0, "lch": 2, "oklch": 2}[space]
    gray = svg.Color.from_string("rgb(128 128 128 / 0.5)")
    blended = gray.mix("blue", 0.5, space=space)
    assert blended.to(space).channels[hue] == pytest.approx(svg.colors.blue.to(space).channels[hue], abs=1e-4)
    array = svg.Color([gray, gray]).mix("blue", 0.5, space=space)
    assert array.hex.tolist() == [blended.hex, blended.hex]
    np.testing.assert_allclose(array.to(space).channels[:, hue], blended.to(space).channels[hue], atol=1e-4)
