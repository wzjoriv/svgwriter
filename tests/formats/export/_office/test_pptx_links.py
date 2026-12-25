from __future__ import annotations

import io
from typing import Any

import pytest

import vecscript as vs

pptx = pytest.importorskip("pptx")


def _pptx(*docs: vs.Document) -> bytes:
    data = vs.Document.export_all(list(docs), "pptx")
    assert isinstance(data, bytes)
    return data


def _slides(*docs: vs.Document) -> Any:
    return pptx.Presentation(io.BytesIO(_pptx(*docs))).slides


def test_shapes_and_text_runs_in_a_link_open_its_url():
    doc = vs.Document(200, 100)
    link = doc.add(vs.A(href="https://example.com"))
    link.add(vs.rect(10, 10, 40, 40, fill="red"))
    link.add(vs.Text("go", x=80, y=40))
    shapes = list(_slides(doc)[0].shapes)
    assert shapes[0].click_action.hyperlink.address == "https://example.com"
    assert shapes[1].text_frame.paragraphs[0].runs[0].hyperlink.address == "https://example.com"


def test_a_link_to_an_element_jumps_to_its_slide():
    first, second = vs.Document(100, 100), vs.Document(100, 100)
    first.add(vs.A(vs.rect(0, 0, 20, 20, fill="red"), href="#there"))
    second.rect(10, 10, 5, 5, id="there")
    slides = _slides(first, second)
    action = slides[0].shapes[0].click_action
    assert action.target_slide.slide_id == slides[1].slide_id


def test_a_link_to_an_element_on_no_slide_is_reported():
    doc = vs.Document(100, 100)
    doc.add(vs.A(vs.rect(0, 0, 20, 20, fill="red"), href="#missing"))
    with pytest.warns(vs.errors.ExportLossWarning, match="1 link dropped"):
        doc.export("pptx")


def test_links_read_back():
    doc = vs.Document(200, 100)
    link = doc.add(vs.A(href="https://example.com"))
    link.add(vs.rect(10, 10, 40, 40, fill="red"))
    link.add(vs.Text("go", x=80, y=40))
    back = vs.formats.reader("pptx").read(_pptx(doc))
    assert [(e.tag, e.get("xlink:href")) for e in back] == [("a", "https://example.com")] * 2
