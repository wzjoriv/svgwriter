from __future__ import annotations

import pytest

from vecscript.model.color._space_info import SPACE_INFO, space_info

pytestmark = pytest.mark.pure

lcms2 = pytest.importorskip("lcms2")

LCMS2_NAME = {"a98-rgb-linear": "a98-rgb", "rec2020-linear": "rec2020"}
IN_LCMS2 = [name for name in SPACE_INFO if name not in ("lab", "hsl")]


@pytest.mark.parametrize("name", IN_LCMS2)
def test_short_names_hue_and_ranges_come_from_lcms2(name):
    space = lcms2.spaces.get(LCMS2_NAME.get(name, name))
    info = SPACE_INFO[name]
    assert tuple(names[0] for names in info.names) == space.channel_names
    assert info.hue == min(space.circular_device_channels, default=None)
    for (low, high), (domain_low, domain_high) in zip(info.ranges, space.device_domain, strict=True):
        if low is not None:
            assert low >= domain_low
        if high is not None:
            assert high <= domain_high
    if info.names[0][0] == "r":
        assert list(info.ranges) == space.device_domain


@pytest.mark.parametrize(("space", "name", "index"), [
    ("srgb", "G", 1), ("display-p3", "blue", 2), ("lab", "A", 1), ("lab", "lightness", 0), ("oklch", "h", 2),
    ("oklch", "Chroma", 1), ("hsl", "saturation", 1), ("hwb", "whiteness", 1), ("xyz-d65", "z", 2),
])
def test_lookup_by_name_in_any_case_and_spelling(space, name, index):
    assert space_info(space).channel(name) == index


def test_lookup_error_lists_the_names():
    with pytest.raises(KeyError, match=r"oklab has no channel 'k'; it has l \(lightness\), a, b \(and 'alpha'\)"):
        space_info("oklab").channel("k")


def test_hue_spaces_wrap_and_others_clip():
    assert SPACE_INFO["hsl"].hue == 0
    assert SPACE_INFO["oklch"].hue == 2
    assert SPACE_INFO["srgb"].hue is None


def test_info_is_built_once_per_space():
    assert SPACE_INFO["oklab"] is SPACE_INFO["oklab"]
    with pytest.raises(KeyError):
        SPACE_INFO["nonsense"]
