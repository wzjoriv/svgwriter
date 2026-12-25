from __future__ import annotations

from typing import Any

import numpy as np
import pytest

import vecscript as vs
from vecscript import formats


def exported(doc: vs.Document, fmt: str) -> Any:
    return doc.export(fmt)


def opened(fmt: str, data: Any) -> Any:
    return formats.reader(fmt).read(data)

def read(data: Any) -> Any:
    return opened("eps", data.encode() if isinstance(data, str) else data)


def images(doc: Any) -> list[Any]:
    return [e for e in doc.root.iter() if e.tag == "image"]


def test_images_are_compressed_and_read_back() -> None:
    doc = vs.Document(100, 60)
    pixels = np.zeros((30, 50, 3))
    pixels[:, :25] = [1, 0, 0]
    doc.add(vs.Image(pixels, 10, 10, 50, 30))
    data = exported(doc, "eps")
    text = data.decode() if isinstance(data, bytes) else data
    assert "/FlateDecode filter" in text and "%%LanguageLevel: 3" in text
    assert len(text) < 2000
    (image,) = images(read(data))
    assert image.bbox == pytest.approx((10, 10, 50, 30), abs=0.5)
    rgba = image.to_array(alpha=True)
    assert rgba[0, 0].tolist() == pytest.approx([1, 0, 0, 1], abs=0.01)
    assert rgba[0, -1].tolist() == pytest.approx([0, 0, 0, 1], abs=0.01)


def test_masked_fallback_pictures_read_back_with_their_mask() -> None:
    doc = vs.Document(100, 60)
    doc.ellipse(50, 30, 30, 15, fill="teal", filter=vs.filters.blur(3))
    data = exported(doc, "eps")
    text = data.decode() if isinstance(data, bytes) else data
    assert "/ImageType 3" in text
    (image,) = images(read(data))
    alpha = image.to_array(alpha=True)[..., 3]
    assert alpha.min() == 0 and alpha.max() == 1


def test_partly_transparent_pixels_blend_onto_white() -> None:
    doc = vs.Document(40, 40)
    doc.rect(0, 0, 40, 40, fill="blue", filter=vs.filters.opacity(0.5))
    (image,) = images(read(exported(doc, "eps")))
    rgba = image.to_array(alpha=True)
    middle = rgba[rgba.shape[0] // 2, rgba.shape[1] // 2]
    assert middle.tolist() == pytest.approx([0.5, 0.5, 1, 1], abs=0.03)


def test_run_length_decode() -> None:
    from vecscript.formats.export._vector._eps_images import _run_length

    assert _run_length(bytes([2, 1, 2, 3, 254, 9, 128])) == bytes([1, 2, 3, 9, 9, 9])


def test_translucent_gradient_stops_are_reported() -> None:
    doc = vs.Document(40, 20)
    fade = vs.LinearGradient(vs.Stop(0, "red"), vs.Stop(1, "blue", stop_opacity=0.3))
    doc.rect(0, 0, 40, 20, fill=fade)
    with pytest.warns(vs.errors.ExportLossWarning, match="1 translucent shape written opaque"):
        doc.export("eps")
