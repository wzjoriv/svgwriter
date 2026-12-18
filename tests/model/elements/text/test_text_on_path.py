from __future__ import annotations

import pytest

import svgwriter as svg

PAGE = ('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="40"><defs><path id="p" d="M0 20 H200"/></defs>'
        '<text font-size="10" {text}><textPath href="#p" startOffset="50%" {path}>Middle</textPath></text></svg>')


def _span(text: str = "", path: str = "") -> tuple[float, float]:
    doc = svg.Document.from_string(PAGE.format(text=text, path=path))
    boxes = [box for box in doc.root.iter() if box.tag == "text"][0].glyph_boxes()
    return boxes[0].x, boxes[-1].x + boxes[-1].advance


@pytest.mark.parametrize("where", ["text", "path"])
@pytest.mark.parametrize("anchor, side", [("start", 0.0), ("middle", 0.5), ("end", 1.0)])
def test_text_anchor_places_text_around_the_start_offset(where: str, anchor: str, side: float) -> None:
    left, right = _span(**{where: f'text-anchor="{anchor}"'})
    assert left + side * (right - left) == pytest.approx(100, abs=0.01)
