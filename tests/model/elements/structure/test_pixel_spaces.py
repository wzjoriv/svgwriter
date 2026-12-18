from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.elements.structure import Pixels

lcms2 = pytest.importorskip("lcms2")

SPACES = ["srgb", "srgb-linear", "display-p3", "a98-rgb", "rec2020", "lab", "lch", "oklab", "oklch", "hsl", "hwb",
          "xyz", "xyz-d65", "xyz-d50", "cmyk"]
PHOTO = np.random.default_rng(3).random((4, 5, 3)).astype(np.float32) * 0.9 + 0.05


@pytest.fixture(scope="module")
def cmyk_profile() -> bytes:
    from lcms2 import Profile, spaces

    return Profile.from_space(spaces.cmyk).to_bytes()


@pytest.mark.parametrize("space", SPACES)
def test_every_space_round_trips(space):
    img = svg.Image(PHOTO)
    values = img.to_array(space)
    assert values.dtype == np.float32 and values.shape == (4, 5, 4 if space == "cmyk" else 3)
    source = PHOTO * 0.4 + 0.3 if space == "cmyk" else PHOTO
    values = svg.Image(source).to_array(space)
    assert svg.Image(values, space=space).to_array("srgb") == pytest.approx(source, abs=1e-4 if space != "cmyk" else 0.01)


def test_known_values_in_each_direction():
    red = svg.Image(np.array([[[1.0, 0.0, 0.0]]]))
    assert red.to_array("oklch")[0, 0] == pytest.approx([0.628, 0.2577, 29.234], abs=1e-3)
    assert red.to_array("cmyk")[0, 0] == pytest.approx([0.0, 0.99, 1.0, 0.0], abs=0.02)
    black = svg.Image(np.zeros((1, 1, 3)))
    assert black.to_array("cmyk")[0, 0].tolist() == [0.0, 0.0, 0.0, 1.0]
    assert svg.Image([[[50.0, 0.0, 0.0]]], space="lab").to_array("srgb")[0, 0] == pytest.approx([0.4663] * 3, abs=1e-3)
    assert svg.Image([[[0.0, 0.0, 0.0, 1.0]]], space="cmyk").to_array("srgb")[0, 0] == pytest.approx([0.17] * 3, abs=0.02)


def test_uint8_is_read_as_0_to_255_only_in_unit_spaces():
    img = svg.Image(np.array([[[0, 255, 255, 0]]], np.uint8), space="cmyk")
    assert img.to_array("srgb")[0, 0] == pytest.approx([0.89, 0.12, 0.15], abs=0.02)
    with pytest.raises(ValueError, match="pass floats"):
        svg.Image(np.zeros((1, 1, 3), np.uint8), space="lab")


def test_pixels_keep_their_own_space():
    ink = svg.Image(np.array([[[0.0, 0.6, 0.9, 1.0]]]), space="cmyk")
    assert ink.to_array().tolist() == [[[0.0, 0.6000000238418579, 0.8999999761581421, 1.0]]]
    assert ink.color.space == "cmyk" and ink.to_array(channel="k").tolist() == [[1.0]]
    lab = svg.Image([[[50.0, 10.0, -5.0]]], space="lab")
    assert lab.to_array()[0, 0].tolist() == [50.0, 10.0, -5.0]


def test_alpha_rides_last_or_separately():
    img = svg.Image(np.array([[[0.0, 0.0, 0.0, 0.0, 0.25]]]), space="cmyk")
    assert img.alpha == 0.25 and img.to_array("srgb")[0, 0] == pytest.approx([1.0, 1.0, 1.0], abs=1e-4)
    lab = svg.Image(np.zeros((2, 2, 3)), space="lab", alpha=np.linspace(0, 1, 2))
    assert lab.alpha.shape == (1, 2, 1)
    with pytest.raises(ValueError, match="twice"):
        svg.Image(np.zeros((2, 2, 4)), space="oklab", alpha=0.5)


def test_to_array_appends_alpha_on_request():
    img = svg.Image(np.zeros((2, 3)), alpha=np.linspace(0, 1, 3))
    assert img.to_array().shape == (2, 3, 1)
    both = img.to_array(alpha=True)
    assert both.shape == (2, 3, 2) and both[1, :, 1].tolist() == [0.0, 0.5, 1.0]
    assert img.to_array("oklab", alpha=True).shape == (2, 3, 4)
    assert img.to_array("cmyk", alpha=True).shape == (2, 3, 5)


def test_to_array_returns_a_copy():
    img = svg.Image(np.zeros((1, 1, 3)))
    img.to_array()[0, 0, 0] = 1.0
    assert img.to_array()[0, 0, 0] == 0.0


def test_shape_and_space_errors():
    with pytest.raises(ValueError, match=r"'cmyk' takes \(H, W, 4\) or \(H, W, 5\)"):
        svg.Image(np.zeros((1, 1, 3)), space="cmyk")
    with pytest.raises(ValueError, match="unknown colour space 'rgb'"):
        svg.Image(np.zeros((1, 1, 3)), space="rgb")
    with pytest.raises(ValueError, match="unknown colour space"):
        svg.Image(np.zeros((1, 1, 3))).to_array("nope")
    with pytest.raises(ValueError, match="already have a colour space"):
        Pixels.from_array(Pixels.from_array(np.zeros((1, 1, 3))), space="lab")


def test_cmyk_profile_goes_through_littlecms(cmyk_profile):
    img = svg.Image(np.array([[[0.0, 1.0, 1.0, 0.0]]]), space="cmyk", profile=cmyk_profile)
    assert img.to_array("srgb")[0, 0] == pytest.approx([1.0, 0.0, 0.0], abs=0.06)
    muted = svg.Image(PHOTO * 0.6 + 0.2)
    ink = muted.to_array(profile=cmyk_profile)
    assert ink.shape == (4, 5, 4) and 0 <= ink.min() and ink.max() <= 1
    assert svg.Image(ink, profile=cmyk_profile).to_array("srgb") == pytest.approx(muted.to_array("srgb"), abs=0.02)
    with pytest.raises(ValueError, match=r"the profile takes \(H, W, 4\)"):
        svg.Image(np.zeros((1, 1, 3)), profile=cmyk_profile)
    with pytest.raises(ValueError, match="not a readable ICC profile"):
        svg.Image(np.zeros((1, 1, 3)), profile=b"junk")


def test_rgb_profile_matches_the_css_space_in_gamut():
    p3 = lcms2.Profile.builtin("Display P3").to_bytes()
    values = np.array([[[0.6, 0.4, 0.3]]])
    by_profile = svg.Image(values, profile=p3).to_array()
    assert by_profile == pytest.approx(svg.Image(values, space="display-p3").to_array(), abs=2e-3)


class TestUnboundedCore:
    def test_wide_gamut_values_survive_until_encoding(self):
        img = svg.Image([[[1.0, 0.0, 0.0]]], space="display-p3")
        assert img.to_array("srgb")[0, 0, 0] > 1 and img.to_array("srgb")[0, 0, 1] < 0
        assert img.to_array("display-p3")[0, 0] == pytest.approx([1.0, 0.0, 0.0], abs=1e-5)
        img.alpha = 0.5
        assert img.to_array("srgb")[0, 0, 0] > 1
        decoded = Pixels.decode(img.encode())
        assert decoded.to_array().max() <= 1.0 and decoded.to_array().min() >= 0.0

    def test_srgb_floats_outside_0_1_are_kept(self):
        img = svg.Image(np.full((1, 1, 3), 1.5))
        img.color = svg.Color(img.to_array() * 2)
        assert img.to_array()[0, 0, 0] == 3.0

    def test_compositing_keeps_out_of_gamut_color(self):
        vivid = svg.Image([[[1.2, -0.1, 0.0]]])
        result = vivid.pixels | np.array([[[0.0, 0.0, 0.0, 1.0]]])
        assert result.to_array("srgb")[0, 0] == pytest.approx([1.2, -0.1, 0.0])

    def test_profiled_decoding_keeps_colours_outside_srgb(self):
        from svgwriter._internal._color._icc_embedded import embed_profile

        png = svg.Image(np.array([[[1.0, 0.0, 0.0]]])).encode()
        tagged = embed_profile(png, lcms2.Profile.builtin("Display P3").to_bytes())
        assert Pixels.decode(tagged).to_array()[0, 0, 0] > 1

    def test_raising_chroma_in_oklch_round_trips(self):
        img = svg.Image(PHOTO)
        lch = img.to_array("oklch")
        lch[..., 1] *= 1.6
        vivid = svg.Image(lch, space="oklch")
        assert vivid.to_array("oklch") == pytest.approx(lch, abs=1e-3)
        assert vivid.to_array("oklch")[..., 0] == pytest.approx(img.to_array("oklch")[..., 0], abs=1e-4)
        assert vivid.to_array().max() > 1 or vivid.to_array().min() < 0


class TestChannels:
    def test_channels_counts_color_only(self):
        assert svg.Image(np.zeros((2, 2))).channels == 1
        assert svg.Image(np.zeros((2, 2, 4))).channels == 3

    def test_grayscale_is_a_new_image_with_alpha_kept(self):
        img = svg.Image(np.full((2, 2, 3), [1.0, 1.0, 0.0]), 3, 4, alpha=np.array([[1.0, 0.5]]))
        grey = img.grayscale()
        assert grey is not img and img.channels == 3 and grey.channels == 1
        assert grey.to_array()[0, 0, 0] == pytest.approx(svg.Color.from_string("yellow").grayscale().r, abs=3e-3)
        assert grey.alpha.tolist() == img.alpha.tolist() and (grey.x, grey.y) == (3, 4)

    def test_grayscale_keeps_the_jpeg_choice(self):
        img = svg.Image(np.full((8, 8, 3), 0.5), format="jpeg")
        assert img.grayscale().pixels.svg_value().startswith("data:image/jpeg")

    def test_alpha_is_added_and_removed_by_assignment(self):
        img = svg.Image(np.zeros((2, 2, 3)))
        img.alpha = np.array([[0.0, 1.0]])
        assert img.to_array(alpha=True).shape == (2, 2, 4)
        img.alpha = 1.0
        assert img.alpha == 1.0 and img.channels == 3


def _inks_profile(names):
    from lcms2 import Profile
    from lcms2.icc._io.colorant_tags import encode_colorant_table
    from lcms2.icc._pcs import encode_lab_pcs

    profile = Profile("Coated CMYK")
    labs = np.array([[50.0, -20.0, 30.0], [60.0, 40.0, 10.0], [90.0, -5.0, 80.0], [5.0, 0.0, 0.0]])
    codes = np.rint(encode_lab_pcs(labs) * 65535.0).astype(int)
    profile.write_tag_raw("clrt", encode_colorant_table(zip(names, codes.tolist(), strict=True)))
    return profile.to_bytes()


def test_cmyk_k_channel_by_name():
    pixels = svg.Pixels.from_array(np.full((2, 3, 3), [0.8, 0.3, 0.2]))
    cmyk = pixels.to_array("cmyk")
    black = pixels.to_array("cmyk", channel="K")
    assert black.shape == (2, 3)
    assert black == pytest.approx(cmyk[..., 3])
    assert pixels.to_array("oklch", channel="lightness") == pytest.approx(pixels.to_array("oklch")[..., 0])


def test_rgb_channel_of_grey_pixels():
    grey = svg.Pixels.from_array(np.full((2, 2), 0.5))
    assert grey.to_array(channel="g").shape == (2, 2)


def test_unknown_channel_lists_the_names():
    pixels = svg.Pixels.from_array(np.zeros((1, 1, 3)))
    with pytest.raises(KeyError, match=r"'cmyk' has no channel 'x'.*\['c', 'm', 'y', 'k'\]"):
        pixels.to_array("cmyk", channel="x")


def test_profile_ink_names_from_the_colorant_table():
    from svgwriter.model.elements.structure._pixel_spaces import names_of

    names = ["Cyan", "Magenta", "Yellow", "PANTONE 185 C"]
    data = _inks_profile(names)
    assert names_of("cmyk", data) == tuple(names)
    pixels = svg.Pixels.from_array(np.full((2, 2, 3), [0.8, 0.3, 0.2]))
    spot = pixels.to_array(profile=data, channel="pantone 185 c")
    assert spot.shape == (2, 2)
    assert spot == pytest.approx(pixels.to_array(profile=data)[..., 3])


def test_wrong_channel_count_names_the_channels():
    with pytest.raises(ValueError, match=r"c, m, y, k"):
        svg.Pixels.from_array(np.zeros((1, 1, 6)), space="cmyk")


def test_bound_colour_edits_plates_in_place():
    img = svg.Image(np.full((2, 2, 4), [0.1, 0.2, 0.3, 0.4]), space="cmyk")
    img.color["k"] *= 0.5
    assert img.to_array()[0, 0] == pytest.approx([0.1, 0.2, 0.3, 0.2])
    img.color[0, 0] = svg.Color("red")
    assert img.color.space == "cmyk" and img.to_array()[0, 0, 3] == pytest.approx(0.0, abs=1e-3)
    assert img.color.lighten(0.1).space == "cmyk"


def test_cmyk_tiff_keeps_plates_through_an_edit(cmyk_profile):
    values = np.random.default_rng(5).integers(0, 256, (3, 4, 4)).astype(np.uint8)
    pixels = Pixels.from_array(values, profile=cmyk_profile)
    tiff = pixels.encode("tiff")
    opened = Pixels.decode(tiff)
    assert opened.color.space.profile is not None
    assert (np.rint(opened.to_array() * 255).astype(np.uint8) == values).all()
    opened.color["k"] *= 0.5
    again = Pixels.decode(opened.encode("tiff"))
    stored = np.rint(again.to_array() * 255).astype(np.uint8)
    assert (stored[..., :3] == values[..., :3]).all()
    assert (stored[..., 3] == np.rint(values[..., 3] / 2)).mean() > 0.9


def test_plain_cmyk_tiff_reopens_as_cmyk():
    pixels = Pixels.from_array(np.full((1, 2, 4), 0.5), space="cmyk", alpha=0.5)
    opened = Pixels.decode(pixels.encode("tiff"))
    assert opened.color.space == "cmyk" and opened.alpha == pytest.approx(0.5, abs=0.01)
