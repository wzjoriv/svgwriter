from __future__ import annotations

import io

import pytest
from lxml import etree

import svgwriter as svg
from svgwriter.errors import ExportLossWarning
from svgwriter.formats.export._office._constants import GUIDE_EMU, P15_NS, SLIDE_GUIDES_URI

pptx = pytest.importorskip("pptx")


def _guides(data: bytes, index: int = 0) -> list[dict[str, str]]:
    slide = pptx.Presentation(io.BytesIO(data)).slides[index]._element
    found = slide.findall(f".//{{*}}ext[@uri='{SLIDE_GUIDES_URI}']/{{{P15_NS}}}sldGuideLst/{{{P15_NS}}}guide")
    return [dict(guide.attrib) | {"clr": "".join(etree.tostring(c, encoding=str) for c in guide)} for guide in found]


def test_guides_become_slide_guides() -> None:
    doc = svg.Document(200, 100)
    doc.rect(0, 0, 10, 10)
    doc.guides = [svg.Guide.horizontal(40, label="base"), svg.Guide.vertical(100, color="#00ff00")]
    first, second = _guides(doc.export("pptx"))
    assert first["orient"] == "horz" and first["name"] == "base" and first["clr"] == ""
    assert first["pos"] == str(round(40 * 9525 / GUIDE_EMU))
    assert second["orient"] == "vert" and "00FF00" in second["clr"] and first["id"] != second["id"]


def test_guides_follow_the_view_box_and_the_letterbox() -> None:
    doc = svg.Document(100, 50, view_box=(0, 0, 50, 25))
    doc.guides = [svg.Guide.vertical(25)]
    deck = svg.Document(100, 200)
    (guide,) = _guides(svg.export.export([doc, deck], "pptx"))
    assert int(guide["pos"]) == round(50 * 9525 / GUIDE_EMU)


def test_slanted_guides_are_reported() -> None:
    doc = svg.Document(100, 100)
    doc.guides = [svg.Guide(10, 10, 45), svg.Guide.vertical(5)]
    with pytest.warns(ExportLossWarning, match="slanted guide"):
        data = doc.export("pptx")
    assert [guide["orient"] for guide in _guides(data)] == ["vert"]


def test_no_guides_no_extension() -> None:
    assert _guides(svg.Document(10, 10).export("pptx")) == []


def test_guides_sit_after_the_slide_timing() -> None:
    doc = svg.Document(100, 100)
    doc.rect(0, 0, 10, 10).animate.fade_in()
    doc.guides = [svg.Guide.horizontal(5)]
    slide = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]._element
    assert [etree.QName(child).localname for child in slide][-2:] == ["timing", "extLst"]
