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
