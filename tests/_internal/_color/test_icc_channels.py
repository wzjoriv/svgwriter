from __future__ import annotations

import pytest

from svgwriter._internal._color._icc import channel_index, channel_names, colorant_names, normalized_domain

lcms2 = pytest.importorskip("lcms2")


def test_ink_ranges_are_normalised_but_lab_keeps_lcms2s():
    assert normalized_domain(lcms2.spaces.cmyk) == [(0.0, 1.0)] * 4
    assert normalized_domain(lcms2.Profile("Coated CMYK")) == [(0.0, 1.0)] * 4
    assert normalized_domain(lcms2.spaces.lch)[0] == (0.0, 100.0)
    assert normalized_domain(lcms2.Profile("Lab"))[1] == (-128.0, 127.0)


def test_names_of_spaces_and_profiles():
    assert channel_names(lcms2.spaces.cmyk) == ("c", "m", "y", "k")
    assert channel_names(lcms2.Profile("sRGB")) == ("r", "g", "b")
    assert colorant_names(lcms2.Profile("sRGB")) == ()


def test_index_is_case_insensitive_and_error_lists_names():
    assert channel_index(["Cyan", "PANTONE 185 C"], "pantone 185 c") == 1
    with pytest.raises(KeyError, match=r"'x'.*\['Cyan'"):
        channel_index(["Cyan", "Black"], "x")


def test_nclr_names_from_a_stub_table():
    class Stub:
        channel_names = ("ch1", "ch2")

        def colorant_table(self):
            return [("Spot A", None), ("Spot B", None)]

    assert colorant_names(Stub()) == ("Spot A", "Spot B")
    assert channel_names(Stub()) == ("ch1", "ch2")
