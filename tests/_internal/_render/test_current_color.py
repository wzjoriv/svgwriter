"""An inherited ``currentColor`` resolves against the color of the element that uses it, in every exporter."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._flat._flatten import flatten
from svgwriter._internal._render._rendering import renderable_copy


def _doc(name: str) -> svg.Document:
    doc = svg.Document(20, 20)
    group = doc.add(svg.Group(svg.Rect(0, 0, 20, 20, color="blue"), color="red"))
    group.attributes[name] = "currentColor"
    return doc


@pytest.mark.parametrize("name", ["fill", "stroke"])
def test_render_copy_uses_the_descendant_color(name: str) -> None:
    rect = next(renderable_copy(_doc(name).root).iter("rect"))
    assert str(rect.get(name)) == "#0000ff"


@pytest.mark.parametrize("name", ["fill", "stroke"])
def test_flattened_paint_uses_the_descendant_color(name: str) -> None:
    assert getattr(flatten(_doc(name)).items[0], name).hex == "#0000ff"


def test_raster_paints_the_descendant_color() -> None:
    pixels = np.asarray(_doc("fill").rasterize())
    assert tuple(np.round(pixels[10, 10, :3] * 255).astype(int)) == (0, 0, 255)


def test_own_color_falls_back_to_the_declaring_group() -> None:
    doc = svg.Document(20, 20)
    doc.add(svg.Group(svg.Rect(0, 0, 20, 20), color="red", fill="currentColor"))
    assert str(next(renderable_copy(doc.root).iter("g")).get("fill")) == "#ff0000"
    fill = flatten(doc).items[0].fill
    assert fill is not None and fill.hex == "#ff0000"


@pytest.mark.parametrize(("fmt", "blue", "red"), [("eps", "0 0 1", "1 0 0"), ("tikz", "{0,0,255}", "{255,0,0}")])
def test_vector_exports_write_the_descendant_color(fmt: str, blue: str, red: str) -> None:
    data = _doc("fill").export(fmt)
    text = data.decode("latin-1") if isinstance(data, bytes) else data
    assert blue in text
    assert red not in text
