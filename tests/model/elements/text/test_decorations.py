from __future__ import annotations

import pytest

import svgwriter as svg


@pytest.mark.parametrize("line", ["underline", "line-through", "overline"])
def test_decoration_lines_are_drawn(line: str) -> None:
    plain, marked = svg.Document(60, 30), svg.Document(60, 30)
    plain.text("ac", x=5, y=20, font_size=16)
    marked.text("ac", x=5, y=20, font_size=16, decoration=line)
    outline, lines = marked.root[0].run_outlines()
    assert lines.bbox.width > outline.bbox.width
    assert marked.rasterize(scale=4)[..., 3].sum() > plain.rasterize(scale=4)[..., 3].sum() + 100


def test_underline_bridges_letter_spacing() -> None:
    text = svg.Text("AV", x=5, y=20, font_size=16, letter_spacing=6, decoration="underline")
    boxes = text.glyph_boxes()
    lines = text.run_outlines()[1].bbox
    assert lines is not None
    assert lines.width == pytest.approx(boxes[-1].x + boxes[-1].advance - boxes[0].x)


def test_tspan_decoration_marks_only_its_run() -> None:
    text = svg.Text("plain ", x=0, y=20)
    text.span("marked", text_decoration="underline")
    assert [p.get("text-decoration") for p in text.run_outlines()] == [None, "underline", "underline"]
