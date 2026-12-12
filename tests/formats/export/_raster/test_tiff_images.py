from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._codecs._tiff import decode_tiff

pytest.importorskip("lcms2")


def photo() -> np.ndarray:
    return np.random.default_rng(7).integers(0, 256, (12, 16, 4)) / 255.0


def ink_of(values: np.ndarray) -> np.ndarray:
    return np.rint(values * 255).astype(np.uint8)


def plates(doc: svg.Document, press: bytes, **options) -> np.ndarray:
    pixels, space, _ = decode_tiff(doc.export("tiff", icc=press, **options))
    assert space == "CMYK"
    return pixels


def test_placed_image_keeps_every_ink_value(cmyk_press):
    values = photo()
    doc = svg.Document(40, 30)
    doc.rect(0, 0, 40, 30, fill="#88aacc")
    doc.add(svg.Image(svg.Color(values, space="cmyk"), 10, 5, 16, 12))
    assert np.array_equal(plates(doc, cmyk_press)[5:17, 10:26], ink_of(values))


def test_covered_pixels_are_separated_as_drawn(cmyk_press):
    values = photo()
    doc = svg.Document(16, 12)
    doc.add(svg.Image(svg.Color(values, space="cmyk"), 0, 0, 16, 12))
    doc.rect(0, 0, 8, 12, fill="red", opacity=0.5)
    result = plates(doc, cmyk_press)
    assert np.array_equal(result[:, 8:], ink_of(values)[:, 8:])
    assert not np.array_equal(result[:, :8], ink_of(values)[:, :8])


def test_scaled_image_keeps_its_ink_only_where_pixels_are_not_blended(cmyk_press):
    flat = np.zeros((4, 4, 4))
    flat[..., 0], flat[..., 3] = 0.25, 0.5
    flat[:, 2:, 1] = 0.75
    doc = svg.Document(8, 8)
    doc.add(svg.Image(svg.Color(flat, space="cmyk"), 0, 0, 8, 8))
    result = plates(doc, cmyk_press, scale=4)
    assert result[4, 4].tolist() == ink_of(flat[0, 0]).tolist()
    assert result[4, 28].tolist() == ink_of(flat[0, 3]).tolist()


def test_rgb_images_are_separated(cmyk_press):
    doc = svg.Document(4, 4)
    doc.add(svg.Image(np.full((4, 4, 3), 0.5), 0, 0, 4, 4))
    result = plates(doc, cmyk_press)
    assert len(np.unique(result.reshape(-1, 4), axis=0)) == 1


def test_document_is_left_as_it_was(cmyk_press):
    doc = svg.Document(16, 12)
    image = doc.add(svg.Image(svg.Color(photo(), space="cmyk"), 0, 0, 16, 12))
    before = doc.to_string()
    plates(doc, cmyk_press)
    assert doc.to_string() == before and image.get("image-rendering") is None

