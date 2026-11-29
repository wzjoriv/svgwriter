from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.elements.structure import Pixels

RED = np.tile((1.0, 0.0, 0.0), (4, 4, 1))
BOX = {"x": 0, "y": 0, "width": 1, "height": 1, "preserve_aspect_ratio": "none"}


def centre(filter: svg.Filter) -> np.ndarray:
    doc = svg.Document(20, 20)
    doc.rect(0, 0, 20, 20, fill="white", filter=filter)
    return np.asarray(doc.rasterize())[10, 10]


@pytest.mark.parametrize("source", [RED, svg.Image(RED)])
def test_pictures_are_embedded_and_render(source: object) -> None:
    picture = svg.Filter.from_image(source, **BOX)
    assert isinstance(picture.primitives[0].get("xlink:href"), Pixels)
    assert np.allclose(centre(picture), (1, 0, 0, 1))


def test_a_local_file_is_embedded(tmp_path) -> None:
    path = tmp_path / "red.png"
    path.write_bytes(svg.Image(RED).encode("png"))
    for source in (path, str(path)):
        assert isinstance(svg.Filter.from_image(source).primitives[0].get("xlink:href"), Pixels)


def test_a_url_is_linked_and_draws_transparent() -> None:
    linked = svg.Filter.from_image("https://example.com/texture.png")
    assert linked.primitives[0].get("xlink:href") == "https://example.com/texture.png"
    assert centre(linked)[3] == 0


def test_an_element_is_referenced_and_renders() -> None:
    picture = svg.Filter.from_image(svg.rect(0, 0, 20, 20, fill="blue"))
    doc = svg.Document(20, 20)
    doc.rect(0, 0, 20, 20, fill="white", filter=picture)
    assert "<feImage xlink:href=\"#rect" in doc.to_string()
    assert np.allclose(np.asarray(doc.rasterize())[10, 10], (0, 0, 1, 1))


def test_image_composes_with_the_operators() -> None:
    picture = svg.Filter.from_image(RED, **BOX)
    over = picture + svg.Filter()
    assert np.allclose(centre(over), (1, 1, 1, 1))
    assert np.allclose(centre(svg.Filter() + picture), (1, 0, 0, 1))
    assert np.allclose(centre(svg.Filter().blend(picture, mode="multiply"))[:3], (1, 0, 0))


def test_an_image_keeps_its_aspect_setting() -> None:
    fitted = svg.Filter.from_image(svg.Image(RED, preserve_aspect_ratio="none"))
    assert str(fitted.primitives[0].get("preserveAspectRatio")) == "none"


def test_other_sources_raise() -> None:
    with pytest.raises(TypeError, match="pixel array"):
        svg.Filter.from_image(3)
