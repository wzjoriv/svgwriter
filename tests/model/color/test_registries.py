"""The colour-space and ICC-profile registries (``svg.registry.color_space``, ``svg.registry.profile``) and their
catalogues (``svg.colors.spaces``, ``svg.colors.profiles``)."""

import pickle

import numpy as np
import pytest
from lcms2 import Profile, spaces

import svgwriter as svg
from svgwriter.errors import UnknownNameError

SCALE = np.array([2.0, 2.0, 2.0])


@pytest.fixture
def doubled():
    """A registered space: CIE XYZ with every channel doubled."""
    space = svg.registry.color_space("doubled", to_xyz=lambda v: v / SCALE, from_xyz=lambda v: v * SCALE,
                              channels=("X", "y", "z"), ranges=[(0, 2)] * 3)
    yield space
    if "doubled" in svg.registry.color_space.user:
        svg.registry.color_space.unregister("doubled")


@pytest.fixture
def press(tmp_path):
    """A registered CMYK press profile, from a file."""
    path = tmp_path / "press.icc"
    path.write_bytes(Profile.from_space(spaces.cmyk).to_bytes())
    svg.registry.profile("press", path)
    yield path
    svg.registry.profile.unregister("press")


def test_built_in_spaces_are_entries():
    names = svg.colors.spaces.list()
    for name in ("srgb", "srgb-linear", "display-p3", "a98-rgb", "rec2020", "xyz-d65", "xyz-d50", "lab", "lch",
                 "oklab", "oklch", "hsl", "hwb", "cmyk"):
        assert name in names
    oklch = svg.colors.spaces.get("oklch")
    assert oklch.channels == ("l", "c", "h") and oklch.hue == 2
    xyz = oklch.to_xyz(np.array([[1.0, 0.0, 0.0]]))
    assert xyz[0] == pytest.approx([0.9505, 1.0, 1.089], abs=1e-3)


def test_registered_space_converts_everywhere(doubled):
    red = svg.Color("red")
    xyz = svg.colors.convert_array([1.0, 0.0, 0.0], "srgb", "xyz")
    assert red.to("doubled").channels == pytest.approx(xyz * 2)
    assert red.to("doubled").space.channels == ("x", "y", "z")
    assert svg.colors.convert_array([[1.0, 0.0, 0.0]], "srgb", "doubled")[0] == pytest.approx(xyz * 2)
    assert red.to("doubled").to("srgb").channels == pytest.approx([1.0, 0.0, 0.0])
    assert red.mix("blue", space="doubled").hex == red.mix("blue", space="xyz").hex
    assert red.tint(0.4, space="doubled").hex == red.tint(0.4, space="xyz").hex
    assert red.shade(0.4, space="doubled").hex == red.shade(0.4, space="xyz").hex


def test_registered_space_values_arrays_and_pickle(doubled):
    colors = svg.Color(np.full((2, 3), 1.0), space="doubled")
    assert colors.shape == (2,) and colors.space == "doubled"
    one = svg.Color([1.0, 1.0, 1.0], space="doubled")
    assert pickle.loads(pickle.dumps(one)) == one


def test_css_output_falls_back(doubled):
    color = svg.Color("red").to("doubled")
    assert color.to_css().startswith("oklch(")
    assert color.to_css() == svg.Color("red").to_css("oklch")
    assert color.to_css("doubled") == color.to_css()
    svg.registry.color_space("doubled", to_xyz=lambda v: v / SCALE, from_xyz=lambda v: v * SCALE,
                      channels=("x", "y", "z"), css="display-p3", replace=True)
    assert svg.Color("red").to("doubled").to_css().startswith("color(display-p3 ")


def test_hue_channel_of_a_registered_space():
    svg.registry.color_space("polar", to_xyz=lambda v: svg.colors.convert_array(v, "oklch", "xyz"),
                      from_xyz=lambda v: svg.colors.convert_array(v, "xyz", "oklch"), channels=("l", "c", "h"), hue=2)
    try:
        mixed = svg.Color("red").mix("blue", space="polar", hue="longer")
        assert mixed.hex == svg.Color("red").mix("blue", space="oklch", hue="longer").hex
    finally:
        svg.registry.color_space.unregister("polar")


def test_unknown_and_refused_spaces(doubled):
    with pytest.raises(UnknownNameError, match="did you mean 'doubled'"):
        svg.Color("red").to("doubld")
    with pytest.raises(ValueError, match="built in"):
        svg.registry.color_space("oklab", to_xyz=abs, from_xyz=abs, channels=("a", "b", "c"))
    with pytest.raises(ValueError, match="already registered"):
        svg.registry.color_space("doubled", to_xyz=abs, from_xyz=abs, channels=("a", "b", "c"))
    with pytest.raises(ValueError, match="3 channel names"):
        svg.registry.color_space("two", to_xyz=abs, from_xyz=abs, channels=("a", "b"))
    with pytest.raises(ValueError, match="CSS colour space"):
        svg.registry.color_space("odd", to_xyz=abs, from_xyz=abs, channels=("a", "b", "c"), css="doubled")
    with pytest.raises(UnknownNameError):
        svg.registry.color_space.unregister("oklab")


def test_unregistering_forgets_the_space(doubled):
    svg.Color("red").to("doubled")
    svg.registry.color_space.unregister("doubled")
    with pytest.raises(UnknownNameError):
        svg.Color("red").to("doubled")


def test_add_takes_a_space():
    space = svg.registry.Space("halved", to_xyz=lambda v: v * 2, from_xyz=lambda v: v / 2, channels=("x", "y", "z"))
    svg.registry.color_space.add("halved", space)
    try:
        assert svg.Color("white").to("halved").channels[1] == pytest.approx(0.5)
    finally:
        svg.registry.color_space.unregister("halved")


def test_built_in_profiles():
    assert svg.colors.profiles.list()[:3] == ["srgb", "display-p3", "coated-cmyk"]
    assert svg.colors.profiles.get("srgb").color_space is not None
    ink = svg.Color("red").to(profile="coated-cmyk")
    assert ink.space.channels == ("c", "m", "y", "k")


def test_registered_profile_by_name(press):
    ink = svg.Color("red").to(profile="press")
    assert ink.space.size == 4
    assert ink.space == svg.Color("red").to(profile=press).space
    assert svg.Color([0, 0.5, 1, 0], profile="press").space == ink.space


def test_profile_name_in_exports(press):
    doc = svg.Document(10, 10)
    doc.rect(0, 0, 10, 10, fill="red")
    data = svg.export.export(doc, "pdf", icc="press", standard="pdf/x-4")
    assert b"/GTS_PDFXVersion (PDF/X-4)" in data
    svg.registry.profile("wide", Profile.builtin("Display P3"))
    try:
        png = svg.export.export(doc, "png", icc="wide")
        stored = svg.Pixels.decode(png, profile="srgb").to_array()
        assert b"iCCP" in png
        assert np.array_equal(stored, svg.Pixels.decode(svg.export.export(doc, "png", icc="display-p3"), profile="srgb").to_array())
    finally:
        svg.registry.profile.unregister("wide")


def test_profiles_load_lazily(tmp_path):
    path = tmp_path / "late.icc"
    path.write_bytes(Profile.srgb().to_bytes())
    svg.registry.profile("late", path)
    try:
        path.write_bytes(Profile.from_space(spaces.cmyk).to_bytes())
        assert svg.Color("red").to(profile="late").space.size == 4
    finally:
        svg.registry.profile.unregister("late")


def test_unknown_profiles():
    with pytest.raises(UnknownNameError, match="did you mean 'coated-cmyk'"):
        svg.Color("red").to(profile="coated-cmy")
    with pytest.raises(UnknownNameError, match="unknown profile"):
        svg.export.export(svg.Document(4, 4), "png", icc="nothing")
    with pytest.raises(FileNotFoundError):
        svg.registry.profile("gone", "no/such/file.icc")
    with pytest.raises(ValueError, match="already registered"):
        svg.registry.profile("srgb", Profile.srgb())


def test_catalogues_browse_and_do_not_register():
    assert svg.colors.spaces.get("oklch") is svg.registry.color_space.get("oklch")
    assert svg.colors.spaces.oklab.channels == ("l", "a", "b")
    assert "coated-cmyk" in svg.colors.profiles
    assert not hasattr(svg.colors.spaces, "register") and not hasattr(svg.colors.profiles, "add")
    assert svg.registry.color_space.group == "svgwriter.color_space"
    assert svg.registry.profile.group == "svgwriter.profile"


def test_register_forms(tmp_path):
    space = svg.registry.Space("tripled", to_xyz=lambda v: v / 3, from_xyz=lambda v: v * 3, channels=("x", "y", "z"))
    svg.registry.color_space.register(space)
    path = tmp_path / "cmyk.icc"
    path.write_bytes(Profile.from_space(spaces.cmyk).to_bytes())
    svg.registry.profile.register(path, name="plates")
    try:
        assert "tripled" in svg.colors.spaces and "plates" in svg.colors.profiles
        assert svg.Color("red").to(profile="plates").space.size == 4
    finally:
        svg.registry.color_space.unregister("tripled")
        svg.registry.profile.unregister("plates")


PROFILE_TOLERANCE = 2e-3
"""How far LittleCMS's profile maths may sit from svgwriter's own maths for the same space (channel units)."""


@pytest.mark.parametrize("profile", ["display-p3", Profile.builtin("Display P3")], ids=["name", "profile"])
def test_space_from_a_profile_matches_the_built_in(profile):
    svg.registry.color_space("p3-icc", profile=profile)
    try:
        values = np.random.default_rng(3).random((500, 3))
        ours = svg.colors.convert_array(values, "display-p3", "srgb")
        assert np.abs(svg.colors.convert_array(values, "p3-icc", "srgb") - ours).max() < PROFILE_TOLERANCE
        assert svg.colors.spaces.get("p3-icc").channels == ("r", "g", "b")
        red = svg.Color("red")
        assert red.to("p3-icc").channels == pytest.approx(red.to("display-p3").channels, abs=PROFILE_TOLERANCE)
        assert red.mix("blue", space="p3-icc").hex == red.mix("blue", space="display-p3").hex
    finally:
        svg.registry.color_space.unregister("p3-icc")


def test_space_from_a_lab_profile_file(tmp_path):
    path = tmp_path / "lab.icc"
    path.write_bytes(Profile.lab().to_bytes())
    svg.registry.color_space("lab-icc", profile=path)
    try:
        space = svg.colors.spaces.get("lab-icc")
        assert space.channels == ("l", "a", "b") and space.ranges[0] == (0.0, 100.0)
        assert svg.Color("red").to("lab-icc").channels == pytest.approx(svg.Color("red").to("lab").channels, abs=0.05)
    finally:
        svg.registry.color_space.unregister("lab-icc")


def test_ink_profiles_do_not_become_spaces():
    with pytest.raises(ValueError, match="4 channels .*svg.registry.profile"):
        svg.registry.color_space("press-space", profile="coated-cmyk")
    with pytest.raises(ValueError, match="not both"):
        svg.registry.color_space("both", profile="srgb", to_xyz=abs, from_xyz=abs)
    with pytest.raises(TypeError, match="profile="):
        svg.registry.color_space("nothing")
