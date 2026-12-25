from __future__ import annotations

import io

import pytest
from lxml import etree

import vecscript as vs
from vecscript.errors import ExportLossWarning
from vecscript.formats.export._office._constants import GUIDE_EMU, P15_NS, SLIDE_GUIDES_URI

pptx = pytest.importorskip("pptx")


def _guides(data: bytes, index: int = 0) -> list[dict[str, str]]:
    slide = pptx.Presentation(io.BytesIO(data)).slides[index]._element
    found = slide.findall(f".//{{*}}ext[@uri='{SLIDE_GUIDES_URI}']/{{{P15_NS}}}sldGuideLst/{{{P15_NS}}}guide")
    return [dict(guide.attrib) | {"clr": "".join(etree.tostring(c, encoding=str) for c in guide)} for guide in found]


def test_guides_become_slide_guides() -> None:
    doc = vs.Document(200, 100)
    doc.rect(0, 0, 10, 10)
    doc.guides = [vs.Guide.horizontal(40, label="base"), vs.Guide.vertical(100, color="#00ff00")]
    first, second = _guides(doc.export("pptx"))
    assert first["orient"] == "horz" and first["name"] == "base" and first["clr"] == ""
    assert first["pos"] == str(round(40 * 9525 / GUIDE_EMU))
    assert second["orient"] == "vert" and "00FF00" in second["clr"] and first["id"] != second["id"]


def test_guides_follow_the_view_box_and_the_letterbox() -> None:
    doc = vs.Document(100, 50, view_box=(0, 0, 50, 25))
    doc.guides = [vs.Guide.vertical(25)]
    deck = vs.Document(100, 200)
    (guide,) = _guides(vs.Document.export_all([doc, deck], "pptx"))
    assert int(guide["pos"]) == round(50 * 9525 / GUIDE_EMU)


def test_slanted_guides_are_reported() -> None:
    doc = vs.Document(100, 100)
    doc.guides = [vs.Guide(10, 10, 45), vs.Guide.vertical(5)]
    with pytest.warns(ExportLossWarning, match="slanted guide"):
        data = doc.export("pptx")
    assert [guide["orient"] for guide in _guides(data)] == ["vert"]


def test_no_guides_no_extension() -> None:
    assert _guides(vs.Document(10, 10).export("pptx")) == []


def test_guides_sit_after_the_slide_timing() -> None:
    doc = vs.Document(100, 100)
    doc.rect(0, 0, 10, 10).animate.fade_in()
    doc.guides = [vs.Guide.horizontal(5)]
    slide = pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]._element
    assert [etree.QName(child).localname for child in slide][-2:] == ["timing", "extLst"]


def test_guides_read_back_with_labels_and_colors() -> None:
    doc = vs.Document(200, 100)
    doc.rect(0, 0, 10, 10)
    doc.guides = [vs.Guide.horizontal(40, label="base"), vs.Guide.vertical(100, color="#00ff00")]
    back = vs.formats.reader("pptx").read(doc.export("pptx"))
    assert back.guides == doc.guides


def test_guides_survive_a_second_round_trip() -> None:
    doc = vs.Document(300, 200)
    doc.guides = [vs.Guide.vertical(12.5, label="left"), vs.Guide.horizontal(150, color="#123456")]
    once = vs.formats.reader("pptx").read(doc.export("pptx"))
    twice = vs.formats.reader("pptx").read(once.export("pptx"))
    assert twice.guides == once.guides == doc.guides


def test_letterboxed_guides_read_back_in_slide_units() -> None:
    doc = vs.Document(100, 50, view_box=(0, 0, 50, 25))
    doc.guides = [vs.Guide.vertical(25)]
    back = vs.formats.reader("pptx").read(vs.Document.export_all([doc, vs.Document(100, 200)], "pptx"), slide=0)
    (guide,) = back.guides
    assert guide.angle == 90 and guide.x == pytest.approx(back.root.view_box.min_x + back.root.view_box.width / 2)


def test_decks_without_guides_read_none() -> None:
    assert vs.formats.reader("pptx").read(vs.Document(10, 10).export("pptx")).guides == []
