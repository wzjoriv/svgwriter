from __future__ import annotations

import re

import pytest

import svgwriter as svg
from svgwriter.formats.export._vector._pdf_objects import Stream, _objects


def card() -> svg.Document:
    doc = svg.Document("85mm", "55mm")
    doc.rect(0, 0, 40, 40, fill="#0b3d91", opacity=0.6)
    mask = svg.Mask()
    mask.add(svg.Rect(0, 0, 50, 100, fill=svg.LinearGradient(svg.Stop(0, "white"), svg.Stop(1, "red"))))
    doc.rect(50, 0, 100, 100, fill="gold", mask=mask)
    doc.text("Ada", x=10, y=150, font_size=20)
    return doc


def subsections(data: bytes) -> dict[int, int]:
    offsets: dict[int, int] = {}
    for table in re.finditer(rb"(?m)^xref\s*\n(.*?)trailer", data, re.S):
        number = 0
        for line in table.group(1).splitlines():
            parts = line.split()
            if len(parts) == 2:
                number = int(parts[0])
            elif len(parts) == 3:
                if parts[2] == b"n":
                    offsets[number] = int(parts[0])
                number += 1
    return offsets


def test_pdf_x4_has_what_the_standard_requires(cmyk_press):
    data = card().export("pdf", icc=cmyk_press, standard="pdf/x-4", title="Card", author="Ada")
    assert data.startswith(b"%PDF-1.6")
    objects = _objects(data)
    trailer = data[data.rindex(b"trailer"):]
    root = objects[int(re.search(rb"/Root (\d+)", trailer).group(1))]
    info = objects[int(re.search(rb"/Info (\d+)", trailer).group(1))]
    assert info["GTS_PDFXVersion"] == b"PDF/X-4" and info["Trapped"] == "False"
    assert info["Title"] == b"Card" and info["CreationDate"] == info["ModDate"]
    intent = objects[root["OutputIntents"][0].number]
    assert intent["S"] == "GTS_PDFX" and isinstance(objects[intent["DestOutputProfile"].number], Stream)
    xmp = objects[root["Metadata"].number].raw.decode("utf-8")
    assert "<pdfxid:GTS_PDFXVersion>PDF/X-4</pdfxid:GTS_PDFXVersion>" in xmp
    assert ">Card<" in xmp and ">Ada<" in xmp and "<pdf:Trapped>False</pdf:Trapped>" in xmp
    assert re.search(rb"/ID \[<[0-9A-F]{32}> <[0-9A-F]{32}>\]", trailer)
    pages = [v for v in objects.values() if isinstance(v, dict) and v.get("Type") == "Page"]
    assert pages and all(p["TrimBox"] == p["BleedBox"] == p["MediaBox"] for p in pages)
    assert b"/DeviceRGB" not in data
    for number, offset in subsections(data).items():
        assert data[offset:offset + 20].startswith(b"%d 0 obj" % number)


def test_every_page_gets_its_boxes(cmyk_press):
    pages = [svg.Document(40, 20), svg.Document("30mm", "10mm")]
    data = svg.Document.export_all(pages, "pdf", icc=cmyk_press, standard="pdf/x-4")
    assert len(re.findall(rb"/TrimBox", data)) == 2 and len(re.findall(rb"/BleedBox", data)) == 2


def test_untitled_and_unicode_titles(cmyk_press):
    plain = svg.Document(10, 10).export("pdf", icc=cmyk_press, standard="PDF/X-4")
    assert b"/Title (Untitled)" in plain
    named = svg.Document(10, 10).export("pdf", icc=cmyk_press, standard="pdf/x-4", title="Café ☕")
    assert b"/Title <FEFF" in named and "Café ☕".encode() in named


def test_pdf_x4_is_reproducible(cmyk_press, monkeypatch):
    first = card().export("pdf", icc=cmyk_press, standard="pdf/x-4")
    assert card().export("pdf", icc=cmyk_press, standard="pdf/x-4") == first
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    stamped = card().export("pdf", icc=cmyk_press, standard="pdf/x-4")
    assert b"(D:20231114221320Z)" in stamped and b"2023-11-14T22:13:20Z" in stamped


@pytest.mark.parametrize(("icc", "standard", "message"), [
    (None, "pdf/x-4", "CMYK profile"),
    ("srgb", "pdf/x-4", "CMYK profile"),
    ("cmyk", "pdf/x-1a", "unknown PDF standard"),
])
def test_standard_is_checked(cmyk_press, icc, standard, message):
    with pytest.raises(ValueError, match=message):
        svg.Document(10, 10).export("pdf", icc=cmyk_press if icc == "cmyk" else icc, standard=standard)


def test_viewer_reads_the_boxes(cmyk_press):
    pdfium = pytest.importorskip("pypdfium2")
    document = pdfium.PdfDocument(card().export("pdf", icc=cmyk_press, standard="pdf/x-4"))
    page = document[0]
    assert document.get_version() == 16
    assert page.get_trimbox() == page.get_mediabox() == page.get_bleedbox()
    assert document.get_metadata_dict()["Title"] == "Untitled"
