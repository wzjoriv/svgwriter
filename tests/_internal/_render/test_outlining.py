from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter._internal._render._rendering import renderable_copy
from svgwriter.model.attributes import rules
from svgwriter.ops._text_ops import GlyphBox

SHEET = '<style>.big { font-size: 40px }</style>'


def _page(texts: str) -> svg.Element:
    return svg.io.parse(f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">{SHEET}{texts}</svg>')


def test_outlining_many_texts_collects_the_sheets_once(monkeypatch: pytest.MonkeyPatch) -> None:
    doc = _page("".join(f'<text x="0" y="{30 * row + 30}" class="{"big" if row % 2 else ""}">row {row}</text>'
                        for row in range(6)))
    collected: list[int] = []
    real = rules._collect
    monkeypatch.setattr(rules, "_collect", lambda root, by_class: collected.append(1) or real(root, by_class))
    copy = renderable_copy(doc.root)
    assert copy.find(svg.Text) is None
    assert len(collected) <= 2


def test_outlined_text_keeps_its_sheet_size() -> None:
    doc = _page('<text x="0" y="50" class="big">W</text><text x="100" y="50">W</text>')
    copy = renderable_copy(doc.root)
    big, small = [group.bbox for group in copy.find_all(svg.Group) if group.children]
    assert big is not None and small is not None
    assert big.height > small.height * 2


def test_rendering_lays_each_text_out_once(monkeypatch: pytest.MonkeyPatch) -> None:
    doc = _page('<text x="0" y="50" class="big">Hi</text><text x="0" y="90">there</text>')
    laid: list[str] = []
    real = svg.Text.glyph_boxes

    def counting(self: svg.Text) -> list[GlyphBox]:
        laid.append(self.text_content)
        return real(self)

    monkeypatch.setattr(svg.Text, "glyph_boxes", counting)
    renderable_copy(doc.root, color_glyphs=True)
    assert sorted(laid) == ["Hi", "there"]
