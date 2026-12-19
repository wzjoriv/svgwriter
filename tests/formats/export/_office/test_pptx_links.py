from __future__ import annotations

import io
from typing import Any

import pytest

import svgwriter as svg

pptx = pytest.importorskip("pptx")


def _pptx(*docs: svg.Document) -> bytes:
    data = svg.Document.export_all(list(docs), "pptx")
    assert isinstance(data, bytes)
    return data


def _slides(*docs: svg.Document) -> Any:
    return pptx.Presentation(io.BytesIO(_pptx(*docs))).slides


def test_shapes_and_text_runs_in_a_link_open_its_url():
    doc = svg.Document(200, 100)
    link = doc.add(svg.A(href="https://example.com"))
    link.add(svg.rect(10, 10, 40, 40, fill="red"))
    link.add(svg.Text("go", x=80, y=40))
    shapes = list(_slides(doc)[0].shapes)
    assert shapes[0].click_action.hyperlink.address == "https://example.com"
    assert shapes[1].text_frame.paragraphs[0].runs[0].hyperlink.address == "https://example.com"


def test_a_link_to_an_element_jumps_to_its_slide():
    first, second = svg.Document(100, 100), svg.Document(100, 100)
    first.add(svg.A(svg.rect(0, 0, 20, 20, fill="red"), href="#there"))
    second.rect(10, 10, 5, 5, id="there")
    slides = _slides(first, second)
    action = slides[0].shapes[0].click_action
    assert action.target_slide.slide_id == slides[1].slide_id


def test_a_link_to_an_element_on_no_slide_is_reported():
    doc = svg.Document(100, 100)
    doc.add(svg.A(svg.rect(0, 0, 20, 20, fill="red"), href="#missing"))
    with pytest.warns(svg.errors.ExportLossWarning, match="1 link dropped"):
        doc.export("pptx")


def test_links_read_back():
    doc = svg.Document(200, 100)
    link = doc.add(svg.A(href="https://example.com"))
    link.add(svg.rect(10, 10, 40, 40, fill="red"))
    link.add(svg.Text("go", x=80, y=40))
    back = svg.formats.reader("pptx").read(_pptx(doc))
    assert [(e.tag, e.get("xlink:href")) for e in back] == [("a", "https://example.com")] * 2
