"""A colour keeps the channels of its own space: storage, constructors, equality and errors."""

from __future__ import annotations

import pickle

import numpy as np
import pytest

import svgwriter as svg

CMYK = pytest.mark.xfail(reason="CMYK and profile spaces arrive with the next step", strict=True)


@pytest.mark.parametrize(("values", "space", "shape"), [
    ([1, 0.5, 0], "srgb", ()),
    ([0.65, 0.2, 30], "oklch", ()),
    ([1, 0, 0], "display-p3", ()),
    (np.zeros((3, 3)), "oklab", (3,)),
    (np.zeros((2, 3, 3)), "lab", (2, 3)),
])
def test_one_class_for_every_shape(values, space, shape):
    color = svg.Color(values, space)
    assert type(color) is svg.Color
    assert color.shape == shape
    assert color.space == space
    assert color.channels.shape == (*shape, 3)


def test_single_colours_keep_unclipped_channels():
    p3 = svg.Color.parse("color(display-p3 0 1 0)")
    assert p3.channels.tolist() == [0.0, 1.0, 0.0]
    assert p3.hex == "#00ff00"
    assert not p3.in_gamut


def test_iteration_gives_own_channels_and_alpha_only_when_set():
    assert tuple(svg.Color(1, 0, 0)) == (1.0, 0.0, 0.0)
    assert tuple(svg.Color(1, 0, 0, 0.5)) == (1.0, 0.0, 0.0, 0.5)
    assert tuple(svg.Color([0.5, 0.1, 30], "oklch")) == (0.5, 0.1, 30.0)
    assert np.asarray(svg.Color(1, 0, 0, 0.5)).tolist() == [1.0, 0.0, 0.0, 0.5]


def test_a_single_colour_has_no_length():
    with pytest.raises(TypeError, match="a single colour has no length"):
        len(svg.Color(1, 0, 0))


def test_channels_by_name_and_index():
    color = svg.Color([0.6, 0.1, 40], "oklch")
    assert color["l"] == 0.6
    assert color["hue"] == 40
    assert color[..., 1] == pytest.approx(0.1)
    with pytest.raises(KeyError, match="oklch has no channel 'z'"):
        color["z"]


def test_single_colours_are_immutable():
    color = svg.Color(1, 0, 0)
    with pytest.raises(TypeError):
        color["r"] = 0.5
    with pytest.raises(ValueError):
        color.channels[0] = 0.5


@pytest.mark.parametrize(("first", "second", "equal"), [
    (svg.Color.parse("red"), svg.Color.parse("color(srgb 1 0 0)"), True),
    (svg.Color.parse("red"), svg.Color.parse("red").to("oklch"), False),
    (svg.Color.parse("red").to("srgb-linear").to("srgb"), svg.Color.parse("red"), True),
    (svg.Color(1, 0, 0), svg.Color(1, 0, 0, 1.0), True),
    (svg.Color(1, 0, 0), svg.Color(1, 0, 0, 0.5), False),
    (svg.Color(0.1, 0.2, 0.3), svg.Color(0.1 + 1e-12, 0.2, 0.3), True),
])
def test_equality_is_strict_on_space(first, second, equal):
    assert (first == second) is equal
    if equal:
        assert hash(first) == hash(second)


def test_equality_with_text_parses_it():
    assert svg.Color(1, 0, 0) == "red"
    assert svg.Color(1, 0, 0) != "blue"


def test_array_equality_is_false_across_spaces():
    colors = svg.Color(["red", "blue"])
    assert (colors == "red").tolist() == [True, False]
    assert (colors.to("oklch") == "red").tolist() == [False, False]


def test_arrays_are_unhashable():
    with pytest.raises(TypeError):
        hash(svg.Color(np.zeros((2, 3))))


def test_repr_round_trips():
    for color in (svg.Color.parse("red"), svg.Color.parse("#ff8000"), svg.Color([0.5, 0.1, 30], "oklch"),
                  svg.Color([0.5, 0.1, 30], "oklch", alpha=0.25)):
        assert eval(repr(color), {"Color": svg.Color}) == color


def test_pickle_keeps_space_and_channels():
    color = svg.Color([0.5, 0.1, 30], "oklch", alpha=0.25)
    assert pickle.loads(pickle.dumps(color)) == color
    colors = svg.Color(np.zeros((2, 3)), "lab")
    assert (pickle.loads(pickle.dumps(colors)) == colors).all()


def test_srgb_view_is_memoised():
    color = svg.Color([0.7, 0.1, 30], "oklch")
    assert color.rgb is color.rgb


@pytest.mark.parametrize("name", ["source", "icc", "with_icc", "coords"])
def test_old_names_are_gone(name):
    assert not hasattr(svg.Color(1, 0, 0), name)


@CMYK
def test_cmyk_has_four_channels():
    ink = svg.Color([0, 0.8, 1, 0], space="cmyk")
    assert ink.space == "cmyk"
    assert ink.channels.tolist() == [0.0, 0.8, 1.0, 0.0]
    assert ink["k"] == 0.0


@CMYK
def test_cmyk_channel_count_is_checked():
    with pytest.raises(ValueError, match=r"cmyk needs 4 channels \(5 with alpha\), got 3"):
        svg.Color([0, 1, 1], space="cmyk")


@CMYK
def test_device_cmyk_text_keeps_ink():
    ink = svg.Color("device-cmyk(0% 80% 100% 0%)")
    assert ink.space == "cmyk"
    assert ink.channels.tolist() == [0.0, 0.8, 1.0, 0.0]


@CMYK
def test_cross_space_arithmetic_raises():
    with pytest.raises(TypeError, match=r"cannot add a srgb colour to a cmyk colour; convert one first"):
        svg.Color([0, 0, 0, 1], space="cmyk") + svg.Color.parse("red")


@CMYK
def test_unknown_icc_profile_without_fallback_raises():
    with pytest.raises(ValueError, match="icc-color names profile 'press', which is not loaded"):
        svg.Color("icc-color(press, 0, 1)")
