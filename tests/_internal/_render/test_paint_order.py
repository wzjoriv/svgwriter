from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg

SQUARE = ('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><g opacity="0.5">'
          '<rect x="10" y="10" width="20" height="20" fill="yellow" stroke="black" stroke-width="10" {}/></g></svg>')


@pytest.mark.parametrize("order, inside", [("stroke", (1, 1, 0)), ("markers stroke", (1, 1, 0)),
                                           ("normal", (0, 0, 0)), ("fill stroke", (0, 0, 0))])
def test_paint_order_puts_the_stroke_under_the_fill(order: str, inside: tuple[int, int, int]) -> None:
    pixel = svg.Document.from_string(SQUARE.format(f'paint-order="{order}"')).rasterize()[20, 12]
    assert np.allclose(pixel, (*inside, 0.5), atol=0.01)  # group opacity once over both layers


def test_paint_order_is_inherited() -> None:
    doc = svg.Document.from_string(SQUARE.format("").replace("<g ", '<g paint-order="stroke" '))
    assert np.allclose(doc.rasterize()[20, 12][:3], (1, 1, 0), atol=0.01)


def test_text_outlines_keep_paint_order() -> None:
    def yellow(order: str) -> int:
        doc = svg.Document(60, 60)
        doc.text("H", x=5, y=50, font_size=50, fill="yellow", stroke="black", stroke_width=6,
                 attributes={"paint-order": order})
        pixels = doc.rasterize(scale=2)
        return int(((pixels[..., 0] > 0.9) & (pixels[..., 2] < 0.1) & (pixels[..., 3] > 0.9)).sum())

    assert yellow("normal") == 0 < yellow("stroke")
