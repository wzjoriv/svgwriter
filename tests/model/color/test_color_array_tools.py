"""Color arrays as numpy-like containers: shape tools, alpha forms, channels, arithmetic and compositing."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg


def _grid(alpha=None) -> svg.Color:
    return svg.Color(np.random.default_rng(5).random((4, 6, 3)), alpha=alpha)


class TestShapeTools:
    def test_sizes(self):
        grid = _grid()
        assert (grid.shape, grid.ndim, grid.size, len(grid)) == ((4, 6), 2, 24, 4)
        assert (svg.colors.red.shape, svg.colors.red.ndim, svg.colors.red.size) == ((), 0, 1)

    @pytest.mark.parametrize("op", [
        lambda c: c.reshape(3, 8), lambda c: c.ravel(), lambda c: c.flatten(), lambda c: c.T,
        lambda c: c.transpose(1, 0), lambda c: c.swapaxes(0, 1), lambda c: c[None].squeeze(0),
        lambda c: c.expand_dims(0), lambda c: c.copy(), lambda c: np.flip(c, 1), lambda c: np.rot90(c),
        lambda c: np.tile(c, (2, 1)), lambda c: np.repeat(c, 2, axis=0), lambda c: np.roll(c, 1, axis=1),
        lambda c: np.broadcast_to(c[0], (3, 6)), lambda c: np.transpose(c),
    ])
    def test_ops_match_numpy_on_channels_and_alpha(self, op):
        grid = _grid(alpha=np.linspace(0, 1, 6))
        got = op(grid)
        assert isinstance(got, svg.Color)
        expected = op(svg.Color(np.asarray(grid)))
        np.testing.assert_allclose(np.asarray(got), np.asarray(expected))

    def test_scalar_alpha_survives_every_op(self):
        grid = _grid(alpha=0.5)
        for got in (grid.reshape(-1), np.flip(grid, 0), grid[1:, ::2], grid[grid["r"] > 0.5], np.tile(grid, 2),
                    np.concatenate([grid, grid]), grid.T):
            assert got.alpha == 0.5 and isinstance(got.alpha, float)

    def test_broadcast_alpha_keeps_its_form(self):
        grid = _grid(alpha=np.linspace(0, 1, 6))
        assert np.flip(grid, 1)._alpha.shape == (1, 6) and grid.T._alpha.shape == (6, 1)
        assert grid.alpha.shape == (4, 6)

    def test_joining_converts_to_the_first_space(self):
        first, second = _grid().to("oklab"), _grid()
        joined = np.concatenate([first, second])
        assert joined.space == "oklab" and joined.shape == (8, 6)
        np.testing.assert_allclose(joined[4:].to("srgb").channels, second.channels, atol=1e-5)
        stacked = np.stack([second, svg.Color(np.zeros((4, 6, 3)), alpha=0.25)])
        assert stacked.shape == (2, 4, 6) and stacked.alpha[1, 0, 0] == 0.25 and stacked.alpha[0, 0, 0] == 1

    def test_where(self):
        grid = _grid()
        picked = np.where(grid["r"] > 0.5, grid, svg.colors.black)
        assert picked.shape == grid.shape
        assert ((picked.channels == 0).all(axis=-1) == ~(grid["r"] > 0.5)).all()

    def test_indexing_kinds(self):
        grid = _grid()
        assert grid[1:3].shape == (2, 6) and grid[[0, 2]].shape == (2, 6)
        assert grid[grid["g"] > 0.5].ndim == 1 and type(grid[0, 0]) is svg.Color
        assert grid[...].shape == grid.shape

    def test_setitem_converts_and_handles_alpha(self):
        grid = _grid().to("oklch")
        grid[0] = svg.colors.red
        assert grid[0, 3].hex == "#ff0000" and grid.alpha is None
        grid[:, :2] = svg.Color(["blue"] * 2)
        assert grid[3, 1].hex == "#0000ff"
        grid[grid["l"] > 0.9] = "#00ff0080"
        assert grid.alpha.shape == (4, 6) and grid.alpha.min() <= 1

    def test_alpha_writes(self):
        grid = _grid(alpha=0.5)
        grid.alpha[0, 0] = 0.25
        assert grid[0, 0].a == 0.25 and grid[1, 1].a == 0.5
        grid.alpha = 0.75
        assert grid.alpha == 0.75
        grid["alpha"] = np.full((4, 6), 0.5)
        assert grid.compact().alpha == 0.5 and isinstance(grid.alpha, float)

    def test_mean_and_unique(self):
        pair = svg.Color(["red", "blue"], alpha=[1.0, 0.0])
        assert pair.mean().hex == "#ff000080"
        hues = svg.Color([[0.5, 0.1, 350.0], [0.5, 0.1, 10.0]], "oklch")
        assert hues.mean().channels[2] == pytest.approx(0.0, abs=1e-9) or hues.mean().channels[2] == pytest.approx(360)
        assert svg.Color(["red", "red", "blue"]).unique().shape == (2,)
        assert _grid().mean(axis=0).shape == (6,)

    def test_tolist(self):
        rows = _grid().tolist()
        assert len(rows) == 4 and len(rows[0]) == 6 and type(rows[0][0]) is svg.Color


class TestChannels:
    def test_channel_axis_reads_and_writes_arrays(self):
        grid = _grid()
        red = grid[..., 0]
        assert isinstance(red, np.ndarray) and red.shape == (4, 6)
        grid[..., 0] *= 0
        assert (grid.channels[..., 0] == 0).all()
        assert isinstance(grid[:, :, 1], np.ndarray)
        with pytest.raises(IndexError, match="alpha"):
            grid[..., 3]

    @pytest.mark.parametrize(("space", "name", "index"), [
        ("srgb", "red", 0), ("srgb", "b", 2), ("oklch", "hue", 2), ("oklch", "l", 0), ("hsl", "saturation", 1),
        ("hwb", "blackness", 2), ("lab", "a", 1), ("xyz", "y", 1),
    ])
    def test_channels_by_name(self, space, name, index):
        grid = _grid().to(space)
        np.testing.assert_array_equal(grid[name], grid.channels[..., index])
        grid[name] = 0.25
        assert (grid.channels[..., index] == 0.25).all()

    def test_unknown_name(self):
        with pytest.raises(KeyError, match="hue"):
            _grid()["hue"]


class TestImages:
    def test_writes_through_image_color_edit_the_pixels(self):
        image = svg.Image(np.zeros((3, 4, 3)))
        image.color[image.color["r"] == 0] = "red"
        image.color[..., 2] = 1.0
        assert image.to_array()[0, 0].tolist() == [1.0, 0.0, 1.0]
        image.color.alpha = 0.5
        assert image.alpha == 0.5
        image.color.alpha[0, 0] = 0.25
        assert image.alpha.shape == (3, 4, 1) and image.alpha[0, 0, 0] == 0.25 and image.alpha[1, 1, 0] == 0.5

    def test_grey_image_becomes_rgb_when_read(self):
        image = svg.Image(np.full((2, 2), 0.5))
        image.color[0, 0] = "blue"
        assert image.channels == 3 and image.to_array()[0, 0].tolist() == [0.0, 0.0, 1.0]


class TestArithmetic:
    def test_channels_in_the_left_space(self):
        grid = _grid().to("oklch")
        np.testing.assert_allclose((grid + 0.1).channels, grid.channels + 0.1)
        np.testing.assert_allclose((grid * [1, 0.5, 1]).channels, grid.channels * [1, 0.5, 1])
        per_colour = np.arange(6)
        np.testing.assert_allclose((grid * per_colour).channels, grid.channels * per_colour[:, None])
        np.testing.assert_allclose((1 - grid).channels, 1 - grid.channels)
        np.testing.assert_allclose((-grid).channels, -grid.channels)
        np.testing.assert_allclose((grid - svg.colors.red.to("oklch")).channels,
                                   grid.channels - svg.colors.red.to("oklch").channels)
        with pytest.raises(TypeError, match="cannot subtract a srgb colour from a oklch colour"):
            grid - svg.colors.red

    def test_alpha_comes_from_the_left(self):
        left = svg.Color(np.zeros((2, 3)), alpha=0.5)
        assert (left + svg.colors.red.with_alpha(0.1)).alpha == 0.5
        assert (2 * left).alpha == 0.5

    @pytest.mark.parametrize("op", [lambda a, b: a + b, lambda a, b: a - b, lambda a, b: a * b,
                                    lambda a, b: a / b])
    def test_scalar_and_array_agree(self, op):
        names = ["tomato", "teal", "#80808080"]
        array = op(svg.Color(names), svg.colors.navy.with_alpha(1.0) + 0.5)
        for got, name in zip(array, names, strict=True):
            want = op(svg.Color.from_string(name), svg.colors.navy + 0.5)
            np.testing.assert_allclose(got.channels, want.channels, atol=1e-9)
            assert got.a == want.a

    def test_out_of_range_kept_then_clipped(self):
        bright = svg.colors.white * 2
        assert bright.channels.tolist() == [2.0, 2.0, 2.0] and bright.clamp().channels.tolist() == [1.0, 1.0, 1.0]
        hues = svg.Color([[0.5, -0.2, 400.0]], "oklch").clamp()
        assert hues.channels.tolist() == [[0.5, 0.0, 40.0]]

    def test_to_gamut(self):
        vivid = svg.Color(["color(display-p3 0 1 0)", "color(display-p3 1 0 0)", "teal"])
        mapped = vivid.to_gamut()
        assert mapped.in_gamut.all() and mapped[2].hex == "#008080"
        for got, name in zip(mapped, ["color(display-p3 0 1 0)", "color(display-p3 1 0 0)"], strict=False):
            single = svg.Color.from_string(name).to_gamut()
            assert single.in_gamut and got.hex == single.hex
            lost = abs(single.to("oklch").channels[0] - svg.Color.from_string(name).to("oklch").channels[0])
            assert lost < 0.05


class TestCompositing:
    @pytest.mark.parametrize("operator", ["over", "in", "out", "atop", "xor"])
    def test_composite_scalar_and_array_agree(self, operator):
        tops = svg.Color(["red", "#00ff0080", "#0000ff40"])
        under = svg.Color.from_string("#ffffff80")
        array = tops.composite(under, operator)
        for got, top in zip(array, tops, strict=True):
            want = top.composite(under, operator)
            np.testing.assert_allclose(got.rgba, want.rgba, atol=1e-6)

    @pytest.mark.parametrize("mode", ["normal", "multiply", "screen", "darken", "lighten"])
    def test_blend_matches_feblend(self, mode):
        from svgwriter.ops import composite_rgba

        top, under = svg.Color.from_string("#3366cc80"), svg.Color.from_string("#ccaa33")
        got = top.blend(under, mode)
        want = composite_rgba(np.asarray(top.rgba), np.asarray(under.rgba), mode)
        np.testing.assert_allclose(got.rgba, want, atol=1e-6)

    def test_over_broadcasts_and_takes_opacity(self):
        grid = _grid()
        painted = svg.colors.red.over(grid, opacity=np.linspace(0, 1, 6))
        assert painted.shape == (4, 6)
        np.testing.assert_allclose(painted[..., 0][:, -1], 1.0)
        np.testing.assert_allclose(painted.channels[:, 0], grid.channels[:, 0], atol=1e-6)

    def test_arithmetic_composite(self):
        got = svg.colors.red.composite("blue", "arithmetic", k=(0, 0.5, 0.5, 0))
        assert got.hex == "#800080"

    def test_raw_arrays_are_refused(self):
        for call in (lambda: svg.colors.red.mix(np.array([0, 0, 1.0])), lambda: svg.colors.red.over(np.zeros((2, 3))),
                     lambda: _grid().blend(np.zeros((4, 6, 3)), "multiply")):
            with pytest.raises(TypeError, match=r"svg\.Color\(array"):
                call()
