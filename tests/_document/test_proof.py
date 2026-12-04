from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.formats.export._units import dpi_scale


def swatches() -> svg.Document:
    doc = svg.Document("40mm", "20mm")
    doc.rect(0, 0, 20, 20, fill="#00ff00")
    doc.rect(20, 0, 20, 20, fill="#808080")
    return doc


def test_proof_keeps_the_page_size():
    preview = swatches().proof("srgb")
    assert str(preview.root.get("width")) == "40mm" and str(preview.root.get("height")) == "20mm"
    assert preview.rasterize().shape == swatches().rasterize().shape


def test_srgb_proof_looks_like_the_screen():
    pixels = swatches().proof("srgb").rasterize()
    assert pixels[5, 5, :3].tolist() == pytest.approx([0.0, 1.0, 0.0], abs=0.01)


def test_proof_dulls_colours_the_press_cannot_print(cmyk_press):
    pixels = swatches().proof(cmyk_press).rasterize()
    green, grey = pixels[5, 5, :3], pixels[5, -5, :3]
    assert green[1] - green[0] < 0.8
    assert grey.tolist() == pytest.approx([0.5, 0.5, 0.5], abs=0.02)


@pytest.mark.parametrize(("warning", "expected"), [(True, [1.0, 0.0, 1.0]), ("#00ffff", [0.0, 1.0, 1.0])])
def test_gamut_warning_paints_only_unprintable_colours(cmyk_press, warning, expected):
    pixels = swatches().proof(cmyk_press, gamut_warning=warning).rasterize()
    assert pixels[5, 5, :3].tolist() == pytest.approx(expected, abs=0.01)
    assert pixels[5, -5, :3].tolist() == pytest.approx([0.5, 0.5, 0.5], abs=0.02)


def test_proof_at_print_resolution(cmyk_press):
    preview = swatches().proof(cmyk_press, dpi=300)
    image = next(e for e in preview.root.iter() if e.tag == "image")
    expected = swatches().rasterize(scale=dpi_scale(swatches(), 300)).shape[:2]
    assert image.pixels.shape == expected and expected[1] == pytest.approx(40 / 25.4 * 300, abs=4)


def test_proof_rejects_unknown_intents(cmyk_press):
    with pytest.raises(ValueError, match="unknown rendering intent"):
        swatches().proof(cmyk_press, intent="vivid")


def test_transparent_areas_are_paper(cmyk_press):
    pixels = svg.Document(4, 4).proof(cmyk_press).rasterize()
    assert np.allclose(pixels, 1.0, atol=0.01)
