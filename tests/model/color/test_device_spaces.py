"""CMYK and ICC profile colors: device values kept, converted through LittleCMS only on request."""

from __future__ import annotations

import pickle

import numpy as np
import pytest
from lcms2 import Profile

import svgwriter as svg

INKS = ("Cyan", "Magenta", "PANTONE 185 C", "Black")


@pytest.fixture(scope="module")
def press() -> bytes:
    from lcms2.icc._io.colorant_tags import encode_colorant_table
    from lcms2.icc._pcs import encode_lab_pcs

    profile = Profile("Coated CMYK")
    labs = np.array([[50.0, -20.0, 30.0], [60.0, 40.0, 10.0], [45.0, 70.0, 40.0], [5.0, 0.0, 0.0]])
    codes = np.rint(encode_lab_pcs(labs) * 65535.0).astype(int)
    profile.write_tag_raw("clrt", encode_colorant_table(zip(INKS, codes.tolist(), strict=True)))
    return profile.to_bytes()


def test_cmyk_keeps_ink_and_previews_through_coated_cmyk():
    ink = svg.Color([0, 0, 0, 1], space="cmyk")
    assert ink.space == "cmyk" and ink.space.channels == ("c", "m", "y", "k")
    assert tuple(ink) == (0.0, 0.0, 0.0, 1.0)
    assert ink.luminance < 0.03 and ink.hex != "#000000"


def test_cmyk_arrays_and_alpha():
    inks = svg.Color(np.zeros((2, 3, 5)), space="cmyk")
    assert inks.shape == (2, 3) and inks.has_alpha
    assert inks.hex.shape == (2, 3)
    assert svg.Color("device-cmyk(0 .8 1 0 / 50%)").a == 0.5


def test_ink_arithmetic_stays_in_cmyk():
    black = svg.Color([0, 0, 0, 1], space="cmyk")
    assert (black * 0.5).channels.tolist() == [0.0, 0.0, 0.0, 0.5]
    assert (black + [0.2, 0, 0, 0]).channels.tolist() == [0.2, 0.0, 0.0, 1.0]
    plates = svg.Color(np.ones((2, 2, 4)), space="cmyk") * [1, 1, 1, 0.5]
    assert plates.channels[..., 3].tolist() == [[0.5, 0.5], [0.5, 0.5]]
    with pytest.raises(TypeError, match="cannot multiply a cmyk colour by a srgb colour"):
        black * svg.Color.from_string("red")


def test_black_converts_to_black_ink_only():
    ink = svg.Color.from_string("black").to("cmyk")
    assert ink.channels[:3] == pytest.approx([0, 0, 0], abs=1e-3) and ink["k"] > 0.9


def test_device_cmyk_equality_and_pickle():
    ink = svg.Color("device-cmyk(0% 80% 100% 0%)")
    assert ink == svg.Color([0, 0.8, 1, 0], space="cmyk")
    assert ink != ink.to("srgb")
    assert hash(ink) == hash(svg.Color([0, 0.8, 1, 0], space="cmyk"))
    assert pickle.loads(pickle.dumps(ink)) == ink
    assert repr(ink) == 'Color([0.0, 0.8, 1.0, 0.0], space="cmyk")'


def test_profile_channels_are_named_by_its_inks(press):
    spot = svg.Color({"PANTONE 185 C": 0.4}, profile=press)
    assert spot.space.channels == INKS
    assert spot.channels.tolist() == [0.0, 0.0, 0.4, 0.0]
    assert spot["pantone 185 c"] == 0.4
    assert (spot * 0.5)["PANTONE 185 C"] == 0.2
    with pytest.raises(KeyError, match="has no channel 'z'"):
        svg.Color({"z": 1}, profile=press)


def test_the_same_profile_loaded_twice_is_one_space(press):
    first = svg.Color([0, 0, 0, 1], profile=press)
    second = svg.Color([0, 0, 0, 1], profile=Profile.from_bytes(press))
    assert first == second
    assert first != svg.Color([0, 0, 0, 1], space="cmyk")
    assert pickle.loads(pickle.dumps(first)) == first


def test_profile_space_must_match(press):
    assert svg.Color([0, 0, 0, 1], space="cmyk", profile=press).space.profile is not None
    with pytest.raises(ValueError, match="does not match profile"):
        svg.Color([0, 0, 0], space="srgb", profile=press)
    with pytest.raises(ValueError, match=r"profile 'sRGB built-in' has 3 channels \(r, g, b\), got 5"):
        svg.Color([0, 0, 0, 0, 0], profile=Profile.srgb())


def test_to_a_profile_and_back(press):
    ink = svg.Color.from_string("#e0612a").to(profile=press)
    assert ink.space.profile is not None and ink.channels.shape == (4,)
    assert ink.delta("#e0612a") < 0.03


def test_icc_color_text_reads_profile_channels(press):
    ink = svg.Color("#f80 icc-color(press, 0, .47, 1, 0)", profiles={"press": press})
    assert ink.channels.tolist() == [0.0, 0.47, 1.0, 0.0]
    assert svg.Color("#f80 icc-color(other, 1)", profiles={"press": press}) == svg.Color.from_string("#f80")
    with pytest.raises(ValueError, match=r"has 4 channels"):
        svg.Color("icc-color(press, 1)", profiles={"press": press})


def test_inks_are_in_gamut_of_their_own_device():
    ink = svg.Color([0, 1, 1, 0], space="cmyk")
    assert ink.to_gamut() == ink
    assert ink.clamp() == ink
    assert (ink * 2).clamp() == svg.Color([0, 1, 1, 0], space="cmyk")


@pytest.mark.parametrize(("name", "full", "empty"), [
    ("lime", (0, 2), (1, 3)), ("springgreen", (0, 2), (1, 3)), ("chartreuse", (2,), (1, 3)),
    ("#22c55e", (0, 2), (1, 3)), ("red", (1, 2), (0, 3)), ("blue", (0, 1), (2, 3)), ("cyan", (0,), (1, 3)),
    ("magenta", (1,), (2, 3)), ("orange", (2,), (0, 3)),
])
def test_saturated_colours_keep_their_ink_in_cmyk(name, full, empty):
    color = svg.Color(name)
    ink = color.to("cmyk")
    assert all(ink.channels[i] > 0.6 for i in full) and all(ink.channels[i] < 0.05 for i in empty)
    assert ink.to("oklch").channels[1] > 0.4 * color.to("oklch").channels[1]


def test_cmyk_round_trips_printable_colours_and_keeps_paper_white():
    for name in ("#808080", "#e6b399", "#336699"):
        assert svg.Color(name).to("cmyk").to("srgb").hex == svg.Color(name).hex
    assert svg.Color("white").to("cmyk").channels.tolist() == [0, 0, 0, 0]
