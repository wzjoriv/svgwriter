"""Rendering gaps found by comparing raster output with a browser; each is a strict xfail until fixed."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg


@pytest.mark.xfail(strict=True, reason="mask content is drawn by skia's SVG pass, which cannot draw embedded images: "
                                       "a mask holding an <image> masks everything out")
def test_an_image_inside_a_mask_masks_by_its_luminance() -> None:
    doc = svg.Document(60, 60)
    mask = doc.mask(svg.Image(np.ones((4, 4, 3)), 0, 0, 30, 60), mask_units="userSpaceOnUse", x=0, y=0, width=60,
                    height=60)
    doc.rect(0, 0, 60, 60, fill="red", mask=mask)
    alpha = doc.rasterize()[..., 3]
    assert alpha[30, 5] == pytest.approx(1) and alpha[30, 45] == pytest.approx(0)


@pytest.mark.xfail(strict=True, reason="CSS 3D transform functions (rotateY, perspective, ...) read from a file are "
                                       "kept as text and not applied; only Matrix3D set from Python is drawn")
@pytest.mark.parametrize("where", ['transform="rotateY(60)"', 'style="transform: rotateY(60deg)"'])
def test_css_3d_transforms_in_a_file_are_drawn(where: str) -> None:
    doc = svg.Document.from_string(f'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20">'
                                   f'<rect width="10" height="10" {where}/></svg>')
    alpha = doc.rasterize()[..., 3]
    assert alpha[5, 2] == pytest.approx(1) and alpha[5, 8] == pytest.approx(0)  # rotateY(60) halves the width


SVG_IMAGE = ('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><image width="40" height="40" '
             'href="data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIx'
             'MCIgaGVpZ2h0PSIxMCI+PGNpcmNsZSBjeD0iNSIgY3k9IjUiIHI9IjUiIGZpbGw9InB1cnBsZSIvPjwvc3ZnPg=="/></svg>')


@pytest.mark.xfail(strict=True, raises=ValueError,
                   reason="an <image> holding an SVG data: URI is kept as pixels to decode; exporters decode the SVG "
                          "bytes as a raster and fail (could not decode the image data)")
@pytest.mark.parametrize("fmt", ["pdf", "eps", "pptx"])
def test_documents_with_an_embedded_svg_image_export(fmt: str) -> None:
    assert svg.Document.from_string(SVG_IMAGE).export(fmt)


@pytest.mark.xfail(strict=True, reason="PowerPoint export writes repeating and reflecting gradients as padded ones")
def test_a_repeating_gradient_keeps_repeating_in_powerpoint() -> None:
    pytest.importorskip("pptx")
    doc = svg.Document.from_string(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="20"><defs><linearGradient id="g" x1="0" x2="0.25" '
        'spreadMethod="repeat"><stop offset="0" stop-color="black"/><stop offset="1" stop-color="white"/>'
        '</linearGradient></defs><rect width="100" height="20" fill="url(#g)"/></svg>')
    back = svg.Document.from_string(doc.export("pptx"), format="pptx").rasterize(pixels=(100, 20))
    assert back[10, 30, 0] == pytest.approx(doc.rasterize()[10, 30, 0], abs=0.1)
