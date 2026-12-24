import io
import re
import sys
import zipfile

import numpy as np
import pytest

import svgwriter as svg

pptx = pytest.importorskip("pptx")


def _doc():
    doc = svg.Document(200, 100)
    doc.rect(10, 10, 80, 40, fill=(1, 0, 0, 0.5), stroke="navy", stroke_width=4)
    doc.add(svg.Image(np.ones((4, 4, 3)) * [0, 1, 0], 120, 10, 40, 40))
    return doc


def test_pptx_shapes_keep_paint_alpha_and_pictures():
    deck = pptx.Presentation(io.BytesIO(_doc().export("pptx")))
    shapes = list(deck.slides[0].shapes)
    kinds = sorted(type(s).__name__ for s in shapes)
    assert kinds == ["Picture", "Shape"]
    back = svg.formats.reader("pptx").read(_doc().export("pptx"))
    path = next(e for e in back if e.tag == "path")
    assert path.get("fill-opacity") == pytest.approx(0.5) and path.get("stroke-width") == pytest.approx(4)
    assert any(e.tag == "image" for e in back)


def test_pptx_reads_text_boxes_and_presets():
    deck = pptx.Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    box = slide.shapes.add_textbox(pptx.util.Emu(9525 * 10), pptx.util.Emu(9525 * 10), pptx.util.Emu(9525 * 200),
                                   pptx.util.Emu(9525 * 40))
    box.text_frame.text = "Hello"
    oval = slide.shapes.add_shape(pptx.enum.shapes.MSO_SHAPE.OVAL, 0, 0, pptx.util.Emu(9525 * 50),
                                  pptx.util.Emu(9525 * 30))
    oval.fill.solid()
    oval.fill.fore_color.rgb = pptx.dml.color.RGBColor(0, 128, 0)
    buffer = io.BytesIO()
    deck.save(buffer)
    back = svg.formats.reader("pptx").read(buffer.getvalue())
    tags = [e.tag for e in back.root.iter() if e.tag in ("text", "path")]
    assert "text" in tags and "path" in tags
    with pytest.raises(IndexError, match=r"^the deck has 1 slide, not slide 3$"):
        svg.formats.reader("pptx").read(buffer.getvalue(), slide=3)


def test_excel_holds_editable_shapes_that_read_back():
    pytest.importorskip("openpyxl")
    data = _doc().export("xlsx")
    assert isinstance(data, bytes)
    drawing = zipfile.ZipFile(io.BytesIO(data)).read("xl/drawings/drawing1.xml")
    assert b"<xdr:sp>" in drawing and b"<xdr:pic>" in drawing and b"<xdr:oneCellAnchor>" in drawing
    back = svg.formats.reader("xlsx").read(data)
    assert isinstance(back, svg.Document)
    assert sorted(e.tag for e in back.root.iter() if e.tag in ("path", "image")) == ["image", "path"]
    assert (back.root.get("width"), back.root.get("height")) == (200, 100)
    with pytest.raises(IndexError, match=r"^the workbook has 1 sheet, not sheet 2$"):
        svg.formats.reader("xlsx").read(data, sheet=2)


def test_excel_shapes_are_placed_by_their_cell_anchors():
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    sheet, png = book.active, svg.Document(4, 4).export("png")
    assert isinstance(png, bytes)
    sheet.column_dimensions["A"].width = 20
    sheet.add_image(openpyxl.drawing.image.Image(io.BytesIO(png)), "B3")
    buffer = io.BytesIO()
    book.save(buffer)
    back = svg.formats.reader("xlsx").read(buffer.getvalue())
    assert isinstance(back, svg.Document)
    image = next(e for e in back.root.iter() if e.tag == "image")
    assert (image.get("x"), image.get("y")) == (145.0, 40.0)


def test_missing_library_explains_the_extra(monkeypatch):
    monkeypatch.setitem(sys.modules, "docx", None)
    with pytest.raises(ImportError, match=r"svgwriter\[office\]"):
        _doc().export("docx")


@pytest.mark.parametrize("size", [(136, 59), (200, 100), (6000, 4000), (60000, 40), (40, 60000), (5, 5), (10000, 10000)])
def test_pptx_read_back_keeps_the_page_size(size):
    doc = svg.Document(*size)
    doc.rect(10, 10, 30, 20, fill="red")
    data = doc.export("pptx")
    back = svg.formats.reader("pptx").read(data)
    assert (back.root.width, back.root.height) == pytest.approx(size)
    path = next(e for e in back if e.tag == "path")
    assert path.bbox.width / back.root.view_box.width * size[0] == pytest.approx(30, rel=0.01)


def test_docx_stacks_text_above_earlier_shapes_in_word_z_order():
    pytest.importorskip("docx")

    doc = svg.Document(100, 50)
    doc.rect(0, 0, 100, 50, fill="#ddeeff")
    doc.text("Hi", x=10, y=30)
    data = doc.export("docx")
    assert isinstance(data, bytes)
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    heights = [int(value) for value in re.findall(r'relativeHeight="(\d+)"', xml)]
    assert len(heights) == 2 and heights == sorted(heights)
    assert min(heights) >= 0x0F000000
    assert 'behindDoc="0"' in xml


def test_pptx_shape_ids_stay_unique_and_increasing_across_slides():
    pages = []
    for count in (40, 3):
        page = svg.Document(100, 100)
        for index in range(count):
            page.circle(index % 10 * 10 + 5, index // 10 * 10 + 5, 4, fill="teal")
        page.text("label", x=10, y=90)
        pages.append(page)
    data = svg.Document.export_all(pages, "pptx")
    assert isinstance(data, bytes)
    deck = pptx.Presentation(io.BytesIO(data))
    for slide, count in zip(deck.slides, (40, 3), strict=True):
        ids = [shape.shape_id for shape in slide.shapes]
        assert len(ids) == count + 1
        assert ids == sorted(set(ids)) and ids[0] == 2


def test_a_write_only_format_says_so_by_name_extension_and_content(tmp_path):
    path = _doc().save(tmp_path / "picture.emf")
    with pytest.raises(svg.errors.UnknownNameError, match="the emf format is write-only"):
        svg.Document.open(path)
    with pytest.raises(svg.errors.UnknownNameError, match="the data is emf, a write-only format"):
        svg.Document.from_string(path.read_bytes())
    with pytest.raises(svg.errors.UnknownNameError, match="the emf format is write-only"):
        svg.formats.reader("emf")


def test_excel_reports_each_loss_once():
    doc = _doc()
    doc.link(href="https://example.org").add(svg.Circle(5, 5, 2))
    doc.circle(20, 20, 3).animate.fade_in(duration=1)
    with pytest.warns(svg.errors.ExportLossWarning) as caught:
        doc.export("xlsx")
    assert len(caught) == 1
    message = str(caught[0].message)
    assert "1 animation dropped" in message and "link" not in message
