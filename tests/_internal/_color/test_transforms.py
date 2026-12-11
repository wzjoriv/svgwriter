from __future__ import annotations

import pickle

import numpy as np
from lcms2 import Profile, spaces

from svgwriter._internal._color._icc import coated_cmyk, load_profile
from svgwriter._internal._color._transforms import apply, profile_key, transform
from svgwriter.model.color._space import ColorSpace, css_space, profile_space


def test_each_pair_is_built_once():
    press = coated_cmyk()
    srgb = Profile.srgb()
    assert transform(press, srgb, "perceptual") is transform(press, srgb, "perceptual")
    assert transform(press, srgb, "perceptual") is not transform(press, srgb, "relative")
    assert transform(srgb, press, black=True) is not transform(srgb, press)


def test_black_preserving_transform_keeps_black_ink_only():
    press = coated_cmyk()
    ink = apply(Profile.srgb(), press, np.array([0.0, 0.0, 0.0]), black=True)
    assert np.allclose(ink[:3], 0.0, atol=1e-3)
    assert ink[3] > 0.9


def test_space_ends_stay_unbounded():
    p3_red = apply(Profile.builtin("Display P3"), spaces.srgb, np.array([1.0, 0.0, 0.0]))
    assert p3_red[0] > 1


def test_profile_key_is_the_same_for_the_same_bytes():
    data = Profile.srgb().to_bytes()
    assert profile_key(load_profile(data)) == profile_key(Profile.from_bytes(data))
    assert profile_key(Profile.srgb()) != profile_key(coated_cmyk())


def test_css_spaces_are_their_names():
    space = css_space("xyz")
    assert space == "xyz-d65" and space is css_space("xyz-d65")
    assert {"xyz-d65": 1}[space] == 1
    assert space.profile is None
    assert css_space("oklch").channels == ("l", "c", "h")
    assert pickle.loads(pickle.dumps(space)) is space


def test_profile_spaces_compare_by_profile():
    data = Profile.srgb().to_bytes()
    first, second = profile_space(Profile.from_bytes(data)), profile_space(Profile.from_bytes(data))
    assert first is second
    assert first != "sRGB built-in"
    assert first != profile_space(coated_cmyk())
    assert profile_space(coated_cmyk()).channels == ("c", "m", "y", "k")
    assert isinstance(pickle.loads(pickle.dumps(first)), ColorSpace)
    assert pickle.loads(pickle.dumps(first)) == first


def test_profiles_sharing_a_header_id_get_their_own_key():
    data = bytearray(coated_cmyk().to_bytes())
    assert bytes(data[84:100]).strip(b"\x00")
    edited = bytearray(data)
    edited[-1] ^= 0xFF
    first, second = load_profile(bytes(data)), load_profile(bytes(edited))
    assert second is not None and bytes(first.profile_id) == bytes(second.profile_id)
    assert profile_key(first) != profile_key(second)
    assert profile_space(first) is not profile_space(second)


def test_a_used_profile_keeps_the_key_of_its_bytes():
    data = coated_cmyk().to_bytes()
    loaded = load_profile(data)
    key = profile_key(Profile.from_bytes(data))
    apply(loaded, spaces.srgb, np.array([[0.1, 0.2, 0.3, 0.4]]))
    assert profile_key(loaded) == key == profile_key(Profile.from_bytes(data))
