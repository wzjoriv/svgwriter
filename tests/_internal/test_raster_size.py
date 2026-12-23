import pytest

import svgwriter as svg
from svgwriter._internal._raster_size import raster_size


@pytest.mark.parametrize(("pixels", "size", "expected"), [
    (400, (200, 100), (400, 200)),
    (400, (100, 200), (200, 400)),
    (300, (100, 100), (300, 300)),
    (10, (1000, 1), (10, 1)),
    (64, (0, 0), (64, 64)),
    ((64, 48), (200, 100), (64, 48)),
])
def test_one_int_is_the_longer_side(pixels, size, expected) -> None:
    assert raster_size(pixels, *size) == expected


def test_every_raster_output_reads_one_int_as_the_longer_side() -> None:
    doc = svg.Document(200, 100)
    doc.rect(0, 0, 200, 100, fill="red")
    assert doc.rasterize(pixels=400).shape == (200, 400, 4)
    assert doc.rasterize(pixels=100, padding=50).shape == (67, 100, 4)
    assert svg.Pixels.decode(doc.export("png", pixels=40)).shape == (20, 40)
    assert svg.rect(0, 0, 8, 4).rasterize(pixels=40).shape == (20, 40, 4)
