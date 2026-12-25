"""Color grading looks (.cube LUTs) and gamut checks against RGB spaces and printer profiles."""

from __future__ import annotations

from pathlib import Path

import lcms2
import numpy as np
import pytest

import vecscript as vs
from vecscript.errors import UnknownNameError


def _swap(colors: vs.Color) -> np.ndarray:
    return np.asarray(colors.channels)[..., ::-1]


@pytest.fixture
def swap_cube(tmp_path: Path) -> Path:
    path = vs.colors.to_cube(_swap, tmp_path / "swap.cube", size=5, title="Swap")
    assert isinstance(path, Path)
    return path


def test_to_cube_writes_red_fastest_with_title():
    lines = vs.colors.to_cube(lambda c: c, size=2, title="Same").splitlines()
    assert lines[:2] == ['TITLE "Same"', "LUT_3D_SIZE 2"]
    assert lines[2:4] == ["0.000000 0.000000 0.000000", "1.000000 0.000000 0.000000"]
    assert len(lines) == 2 + 8


def test_to_cube_reads_back_in_lcms2(swap_cube):
    lut = lcms2.Profile(str(swap_cube))
    assert swap_cube.read_text(encoding="utf-8").startswith('TITLE "Swap"')
    out = lcms2.Transform(lut, normalized=True)(np.array([[1.0, 0.5, 0.0]]))
    assert np.allclose(out, [[0.0, 0.5, 1.0]], atol=2e-3)


def test_to_cube_resamples_a_look_and_rejects_bad_sizes(swap_cube):
    assert vs.colors.to_cube(swap_cube, size=3).splitlines()[0] == "LUT_3D_SIZE 3"
    with pytest.raises(ValueError, match="2 to 65"):
        vs.colors.to_cube(_swap, size=1)
    with pytest.raises(ValueError, match="one color per color"):
        vs.colors.to_cube(lambda c: np.zeros((2, 3)), size=2)


def test_grade_applies_paths_bytes_profiles_and_names(swap_cube):
    image = vs.Image(np.dstack([np.ones((2, 2)), np.full((2, 2), 0.5), np.zeros((2, 2))]), x=3, alpha=0.5)
    expected = [0.0, 0.5, 1.0]
    for look in (swap_cube, str(swap_cube), swap_cube.read_bytes(), lcms2.Profile(str(swap_cube))):
        graded = image.grade(look)
        assert np.allclose(graded.to_array()[0, 0], expected, atol=2e-3)
        assert graded.x == 3 and graded.alpha == 0.5
    vs.registry.profile("swap-look", swap_cube)
    try:
        assert np.allclose(image.grade("swap-look").to_array()[1, 1], expected, atol=2e-3)
    finally:
        vs.registry.profile.unregister("swap-look")
    assert np.allclose(image.to_array()[0, 0], [1.0, 0.5, 0.0])


def test_grade_amount_mixes_and_gray_pixels_become_rgb(swap_cube):
    pixels = vs.Pixels.from_array(np.array([[[1.0, 0.0, 0.0]]]))
    assert np.allclose(pixels.grade(swap_cube, amount=0.5).to_array()[0, 0], [0.5, 0.0, 0.5], atol=2e-3)
    assert np.allclose(pixels.grade(swap_cube, amount=0).to_array()[0, 0], [1.0, 0.0, 0.0])
    gray = vs.Pixels.from_array(np.full((1, 1, 1), 0.25))
    assert gray.grade(swap_cube).to_array().shape == (1, 1, 3)


def test_grade_rejects_missing_files_and_profiles_that_are_not_looks(tmp_path):
    pixels = vs.Pixels.from_array(np.zeros((1, 1, 3)))
    with pytest.raises(FileNotFoundError):
        pixels.grade(tmp_path / "missing.cube")
    with pytest.raises(ValueError, match="not a color grading look"):
        pixels.grade("coated-cmyk")
    with pytest.raises(ValueError, match="not a color grading look"):
        pixels.grade(lcms2.Profile("sRGB"))


def test_in_gamut_of_rgb_spaces_matches_to_gamut():
    colors = vs.Color(["teal", "color(display-p3 0 1 0)", "color(rec2020 0 1 0)"])
    assert colors.in_gamut_of("srgb").tolist() == np.asarray(colors.in_gamut).tolist() == [True, False, False]
    assert colors.in_gamut_of("display-p3").tolist() == [True, True, False]
    assert colors.to_gamut("display-p3").in_gamut_of("display-p3").all()
    with pytest.raises(ValueError, match="RGB space"):
        colors.in_gamut_of("oklch")


def test_in_gamut_of_a_press_takes_names_bytes_profiles_and_ink():
    press = lcms2.Profile("Coated CMYK")
    for target in ("coated-cmyk", press.to_bytes(), press):
        assert vs.Color(["gold", "lime", "black", "white"]).in_gamut_of(target).tolist() == [True, False, True, True]
    assert vs.Color([0.2, 0.6, 0.1, 0.1], space="cmyk").in_gamut_of("coated-cmyk") is True
    assert vs.colors.lime.in_gamut_of("coated-cmyk") is False
    with pytest.raises(UnknownNameError):
        vs.colors.lime.in_gamut_of("no-such-press")


def test_in_gamut_of_agrees_with_the_proof_warning():
    doc = vs.Document(30, 10)
    paints = ["gold", "#00c853", "#0b3d91"]
    for index, paint in enumerate(paints):
        doc.rect(index * 10, 0, 10, 10, fill=paint)
    warned = doc.proof("coated-cmyk", gamut_warning=(1, 0, 1)).rasterize()
    magenta = [bool(np.allclose(warned[5, index * 10 + 5, :3], [1, 0, 1], atol=0.02)) for index in range(3)]
    assert magenta == [not inside for inside in vs.Color(paints).in_gamut_of("coated-cmyk").tolist()]


def test_document_out_of_gamut_lists_paints_in_attributes_styles_and_stops():
    doc = vs.Document(40, 20)
    doc.rect(0, 0, 10, 10, fill="gold", stroke="black")
    vivid = doc.rect(10, 0, 10, 10, fill="lime", style="stroke: #0000ff")
    gradient = vs.LinearGradient(vs.Stop(0, "gold"), vs.Stop(1, "#00c853"))
    doc.rect(20, 0, 10, 10, fill=gradient)
    found = [(element.tag, name, color.hex) for element, name, color in doc.out_of_gamut("coated-cmyk")]
    assert ("rect", "fill", "#00ff00") in found and ("rect", "stroke", "#0000ff") in found
    assert ("stop", "stop-color", "#00c853") in found
    assert all(hex_ != "#ffd700" for _, _, hex_ in found)
    assert any(element is vivid for element, _, _ in doc.out_of_gamut("coated-cmyk"))
    assert vs.Document(10, 10).out_of_gamut("coated-cmyk") == []


def test_profiles_sheet_names_profiles_with_their_metadata():
    sheet = vs.colors.profiles.swatches().to_string()
    assert "Display P3" in sheet and "CMYK output" in sheet and "gamma 2.2" in sheet
