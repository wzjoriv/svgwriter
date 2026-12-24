"""PowerPoint and Word keep what DrawingML can hold: fill rules, paint order, pictures, groups, names and line details."""

from __future__ import annotations

import io
import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.errors import ExportLossWarning
from tests.formats import _roundtrip as rt

from .decks import deck_bytes

pptx = pytest.importorskip("pptx")
docx = pytest.importorskip("docx")

EMU = 9525
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
OFFICE = ("pptx", "docx")


def _data(doc: svg.Document, fmt: str) -> bytes:
    data = doc.export(fmt)
    assert isinstance(data, bytes)
    return data


def _read(data: bytes, fmt: str = "pptx") -> svg.Document:
    back = svg.formats.reader(fmt).read(data)
    assert isinstance(back, svg.Document)
    return back


def _elements(parent: svg.Element, tag: str | None = None) -> list[svg.Element]:
    found = [e for e in parent.iter() if isinstance(e, svg.Element) and e is not parent]
    return [e for e in found if tag is None or e.tag == tag]


def _children(parent: svg.Element) -> list[svg.Element]:
    return [e for e in parent.children if isinstance(e, svg.Element)]


def _back(doc: svg.Document, fmt: str) -> svg.Document:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ExportLossWarning)
        return _read(_data(doc, fmt), fmt)


def _same_look(doc: svg.Document, fmt: str, tolerance: float = 0.005) -> None:
    back = _back(doc, fmt)
    if fmt == "docx":
        back.root.set("viewBox", doc.root.get("viewBox"))
    assert rt.difference(rt.render(doc), rt.render(back, doc if fmt == "docx" else None)) <= tolerance


def _picture() -> np.ndarray:
    pixels = np.zeros((8, 8, 4), np.uint8)
    pixels[..., 2], pixels[..., 3] = 200, 255
    pixels[:4, :4, 0] = 255
    return pixels


@pytest.mark.parametrize("fmt", OFFICE)
@pytest.mark.parametrize("rule", ["nonzero", "evenodd"])
def test_overlapping_subpaths_fill_by_their_own_rule(fmt, rule):
    doc = svg.Document(100, 60)
    doc.path("M10 10 H90 V50 H10 Z M30 20 H70 V40 H30 Z", fill="teal", fill_rule=rule, stroke="black")
    _same_look(doc, fmt)


def test_a_custom_shape_reads_back_even_odd_as_powerpoint_fills_it():
    def build(slide):
        shape = slide.shapes.build_freeform(0, 0, scale=EMU)
        shape.add_line_segments([(100, 0), (100, 100), (0, 100)], close=True)
        shape.move_to(20, 20)
        shape.add_line_segments([(80, 20), (80, 80), (20, 80)], close=True)
        shape.convert_to_shape()

    back = _read(deck_bytes(build), "pptx")
    assert _elements(back.root, "path")[0].get("fill-rule") == "evenodd"


@pytest.mark.parametrize("fmt", OFFICE)
def test_text_keeps_its_paint_order(fmt):
    doc = svg.Document(100, 60)
    doc.text("Hidden", x=10, y=35, font_size=20)
    doc.rect(0, 0, 100, 60, fill="white")
    tags = [e.tag for e in _back(doc, fmt).root.iter() if e.tag in ("text", "path")]
    assert tags == ["text", "path"]


@pytest.mark.parametrize("fmt", OFFICE)
@pytest.mark.parametrize("placement", ["turned", "mirrored", "skewed", "clipped", "sliced", "faded"])
def test_pictures_are_placed_as_drawn(fmt, placement):
    doc = svg.Document(100, 60)
    doc.rect(0, 0, 100, 60, fill="yellow")
    image = doc.add(svg.Image(_picture(), 30, 10, 40, 40))
    if placement == "turned":
        image.rotate(30, about=(50, 30))
    elif placement == "mirrored":
        image.scale(-1, 1)
    elif placement == "skewed":
        image.skew(20)
    elif placement == "clipped":
        image.clip(svg.circle(50, 30, 15))
    elif placement == "sliced":
        image.set("height", 20)
        image.set("preserveAspectRatio", "xMidYMid slice")
    else:
        image.set("opacity", 0.4)
    _same_look(doc, fmt, 0.01 if placement == "skewed" else 0.005)


def test_powerpoint_turns_and_mirrors_pictures_natively():
    doc = svg.Document(100, 60)
    doc.add(svg.Image(_picture(), 30, 10, 40, 40)).rotate(90, about=(50, 30)).scale(-1, 1)
    picture = pptx.Presentation(io.BytesIO(_data(doc, "pptx"))).slides[0].shapes[0]
    transform = picture._element.spPr.find(f"{{{A_NS}}}xfrm")
    assert transform.get("rot") is not None and (transform.get("flipH") or transform.get("flipV")) == "1"


def test_powerpoint_flips_groups_and_arcs_read_back():
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE

    def build(slide):
        slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, 100 * EMU, 0, 0, 100 * EMU)
        triangle = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, 120 * EMU, 10 * EMU, 40 * EMU, 40 * EMU)
        triangle._element.spPr.xfrm.set("flipH", "1")
        group = slide.shapes.add_group_shape()
        group.shapes.add_shape(MSO_SHAPE.RECTANGLE, 10 * EMU, 60 * EMU, 20 * EMU, 20 * EMU)
        transform = group._element.grpSpPr.get_or_add_xfrm()
        transform.off.x, transform.ext.cx, transform.ext.cy = 50 * EMU, 40 * EMU, 40 * EMU

    back = _read(deck_bytes(build), "pptx")
    line, triangle, group = _children(back.root)[-3:]
    assert line.get("fill") == "none"
    start, end = line.matrix.map(0, 0), line.matrix.map(100, 100)
    assert (round(start[0]), round(end[0])) == (100, 0)
    assert round(triangle.matrix.map(120, 10)[0]) == 160
    assert group.matrix.map(10, 60) == pytest.approx((50, 60))
    assert group.matrix.map(30, 80) == pytest.approx((90, 100))


def test_custom_arcs_read_back():
    from pptx.oxml import parse_xml

    from svgwriter.formats.export._office._pptx_outline_read import _custom_path

    geometry = parse_xml(
        f'<a:custGeom xmlns:a="{A_NS}"><a:pathLst><a:path w="200" h="100"><a:moveTo><a:pt x="200" y="50"/>'
        '</a:moveTo><a:arcTo wR="100" hR="50" stAng="0" swAng="10800000"/><a:close/></a:path></a:pathLst>'
        "</a:custGeom>")
    assert svg.Path(_custom_path(geometry, 0, 0, 200, 100)).exact_bbox.height == pytest.approx(50, abs=0.1)


def test_groups_and_layers_become_named_powerpoint_groups():
    doc = svg.Document(100, 60)
    house = doc.add(svg.Group(id="house"))
    house.rect(10, 20, 30, 30, fill="tan", id="wall")
    house.polygon([(10, 20), (25, 5), (40, 20)], fill="brown")
    doc.add(svg.Layer(svg.Circle(70, 30, 5, fill="red"), label="Notes", visible=False))
    shapes = pptx.Presentation(io.BytesIO(_data(doc, "pptx"))).slides[0].shapes
    assert [shape.name for shape in shapes] == ["house", "Notes"]
    assert [shape.name for shape in shapes[0].shapes][0] == "wall"
    assert shapes[1]._element.nvGrpSpPr.cNvPr.get("hidden") == "1"
    back = _read(_data(doc, "pptx"), "pptx")
    groups = _elements(back.root, "g")
    assert [g.label for g in groups] == ["house", "Notes"] and groups[1].get("display") == "none"


@pytest.mark.parametrize("fmt", OFFICE)
def test_names_titles_and_alt_text_round_trip(fmt):
    doc = svg.Document(100, 60)
    doc.accessible_title("Reef survey")
    box = doc.rect(10, 10, 40, 40, fill="teal", id="box")
    box.add(svg.Title("Teal box"))
    box.add(svg.Desc("A box of teal"))
    back = _back(doc, fmt)
    path = _elements(back.root, "path")[0]
    assert path.label == "box"
    assert [(child.tag, child.text_content) for child in _children(path)] == [("title", "Teal box"),
                                                                            ("desc", "A box of teal")]
    assert _children(back.root)[0].text_content == "Reef survey"


@pytest.mark.parametrize("fmt", OFFICE)
def test_template_properties_are_cleared(fmt):
    module = pptx if fmt == "pptx" else docx
    opened = (module.Presentation if fmt == "pptx" else module.Document)(io.BytesIO(_data(svg.Document(10, 10), fmt)))
    properties = opened.core_properties
    assert (properties.comments, properties.author, properties.last_modified_by) == ("", "", "")


@pytest.mark.parametrize("fmt", OFFICE)
@pytest.mark.parametrize("feature", ["outline", "gradient line", "dash offset"])
def test_line_details_are_native(fmt, feature):
    doc = svg.Document(100, 60)
    if feature == "outline":
        doc.text("Out", x=10, y=45, font_size=36, fill="yellow", stroke="black", stroke_width=1.5)
    elif feature == "gradient line":
        doc.rect(10, 10, 80, 40, fill="none", stroke=svg.LinearGradient.horizontal("red", "blue"), stroke_width=6)
    else:
        doc.path("M10 30 H90", stroke="black", stroke_width=4, stroke_dasharray="10 5", stroke_dashoffset=12)
    _same_look(doc, fmt, 0.002)


def test_a_dash_offset_inside_a_gap_with_caps_is_reported():
    doc = svg.Document(100, 60)
    doc.path("M10 30 H90", stroke="black", stroke_width=4, stroke_dasharray="10 5", stroke_dashoffset=12,
             stroke_linecap="round")
    with pytest.warns(ExportLossWarning, match="dash offset approximated"):
        doc.export("pptx")


@pytest.mark.parametrize("target", ["shape", "text"])
def test_word_keeps_links(target):
    doc = svg.Document(100, 60)
    link = doc.add(svg.A(href="https://example.com/reef"))
    if target == "shape":
        link.rect(20, 10, 60, 40, fill="royalblue")
    else:
        link.text("reef", x=10, y=30, font_size=14)
    with warnings.catch_warnings():
        warnings.simplefilter("error", ExportLossWarning)
        data = _data(doc, "docx")
    links = _elements(_read(data, "docx").root, "a")
    assert [a.href for a in links] == ["https://example.com/reef"]


def test_word_pages_grow_to_fit_a_wide_drawing():
    doc = svg.Document(1200, 300)
    doc.rect(0, 0, 1200, 300, fill="teal")
    section = docx.Document(io.BytesIO(_data(doc, "docx"))).sections[0]
    assert section.orientation == docx.enum.section.WD_ORIENT.LANDSCAPE
    assert section.page_width - section.left_margin - section.right_margin >= 1200 * EMU
