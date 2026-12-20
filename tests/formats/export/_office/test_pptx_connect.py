from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

import svgwriter as svg
from svgwriter.formats.export._office._constants import A_NS, EMU_PER_UNIT

pptx = pytest.importorskip("pptx")

LINE_ORDER = ("noFill", "solidFill", "gradFill", "pattFill", "prstDash", "custDash", "round", "bevel", "miter",
              "headEnd", "tailEnd", "extLst")


def _slide(doc: svg.Document) -> object:
    return pptx.Presentation(io.BytesIO(doc.export("pptx"))).slides[0]


def _wired(**marks: Any) -> svg.Document:
    doc = svg.Document(200, 100)
    a, b = doc.rect(10, 10, 40, 30, fill="red", id="a"), doc.circle(150, 70, 20, fill="blue", id="b")
    (doc.path if "kind" in marks else doc.line)(a, b, stroke="black", stroke_width=2, **marks)
    return doc


def _line(slide: object) -> etree._Element:
    (wire,) = [shape for shape in slide.shapes if shape.shape_type == pptx.enum.shapes.MSO_SHAPE_TYPE.LINE]
    return wire._element.spPr.find(f"{{{A_NS}}}ln")


def _ends(slide: object) -> dict[str, dict[str, str]]:
    return {etree.QName(end).localname: dict(end.attrib) for end in _line(slide)
            if etree.QName(end).localname in ("headEnd", "tailEnd")}


@pytest.mark.parametrize(("marker", "kind"), [("arrow", "triangle"), ("open_arrow", "arrow"), ("dot", "oval"),
                                               ("diamond", "diamond")])
def test_end_markers_become_native_line_ends(marker: str, kind: str) -> None:
    slide = _slide(_wired(marker_end=marker))
    assert _ends(slide) == {"tailEnd": {"type": kind, "w": "lg", "len": "lg"}}
    assert len(slide.shapes) == 3


def test_both_ends_in_schema_order() -> None:
    slide = _slide(_wired(marker_start="arrow", marker_end=svg.markers.dot(3, color="black"), stroke_dasharray="4 2"))
    ends = _ends(slide)
    assert ends["headEnd"]["type"] == "triangle" and ends["tailEnd"] == {"type": "oval", "w": "med", "len": "med"}
    names = [etree.QName(child).localname for child in _line(slide)]
    assert names == sorted(names, key=LINE_ORDER.index)


@pytest.mark.parametrize("marks", [{"marker_end": "square"}, {"marker_end": svg.markers.arrow(color="red")},
                                   {"marker_start": svg.markers.arrow(orient="auto")},
                                   {"marker_mid": "dot", "kind": "elbow"}])
def test_markers_powerpoint_lacks_stay_shapes(marks: dict[str, object]) -> None:
    slide = _slide(_wired(**marks))
    assert _ends(slide) == {}
    assert len(slide.shapes) > 3


def test_connectors_keep_their_place_among_shapes() -> None:
    doc = _wired(marker_end="arrow")
    doc.rect(60, 30, 20, 20, fill="yellow", id="over")
    names = [shape.shape_type for shape in _slide(doc).shapes]
    line = pptx.enum.shapes.MSO_SHAPE_TYPE.LINE
    assert names.index(line) == 2 and len(names) == 4 and names[3] != line


def test_connectors_glue_to_shapes_drawn_after_them() -> None:
    doc = svg.Document(200, 100)
    a = svg.Rect(10, 10, 40, 30, fill="red")
    b = svg.Rect(140, 60, 40, 30, fill="blue")
    doc.add(a)
    doc.line(a, b, stroke="black")
    doc.add(b)
    slide = _slide(doc)
    wire = slide.shapes[1]
    xml = wire._element.xml
    assert wire.shape_type == pptx.enum.shapes.MSO_SHAPE_TYPE.LINE
    assert f'<a:endCxn id="{slide.shapes[2].shape_id}"' in xml and "<a:stCxn" in xml


def test_a_connector_to_an_undrawn_end_is_a_freeform() -> None:
    doc = svg.Document(200, 100)
    a, b = doc.rect(10, 10, 40, 30, fill="red"), doc.rect(140, 60, 40, 30, fill="blue")
    doc.line(a, b, stroke="black", marker_end="arrow")
    b.attributes["display"] = "none"
    slide = _slide(doc)
    assert all(shape.shape_type != pptx.enum.shapes.MSO_SHAPE_TYPE.LINE for shape in slide.shapes)
    assert len(slide.shapes) == 3


def test_deck_parts_are_well_formed_and_read_back(tmp_path: Path) -> None:
    data = _wired(marker_start="arrow", marker_end="diamond").export("pptx")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            if name.endswith(".xml") or name.endswith(".rels"):
                etree.fromstring(archive.read(name))
    wire = next(shape for shape in pptx.Presentation(io.BytesIO(data)).slides[0].shapes
                if shape.shape_type == pptx.enum.shapes.MSO_SHAPE_TYPE.LINE)
    assert wire.begin_x == 50 * EMU_PER_UNIT and wire.line.width == 2 * EMU_PER_UNIT
    (tmp_path / "wired.pptx").write_bytes(data)
    back = svg.Document.open(tmp_path / "wired.pptx")
    assert len([e for e in back.root.iter() if not isinstance(e, str) and e.tag in ("path", "rect", "line")]) >= 3
