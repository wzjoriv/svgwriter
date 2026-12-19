from __future__ import annotations

import ctypes

import pytest

import svgwriter as svg

pdfium = pytest.importorskip("pypdfium2")


def _pdf(*docs: svg.Document) -> bytes:
    data = svg.Document.export_all(list(docs), "pdf")
    assert isinstance(data, bytes)
    return data


def _links(data: bytes, page: int = 0) -> list[tuple[str, tuple[float, ...], int | str]]:
    import pypdfium2.raw as raw  # type: ignore[import-not-found]

    document = pdfium.PdfDocument(data)
    leaf = document[page]
    position, link, found = ctypes.c_int(0), raw.FPDF_LINK(), []
    while raw.FPDFLink_Enumerate(leaf.raw, ctypes.byref(position), ctypes.byref(link)):
        rect = raw.FS_RECTF()
        raw.FPDFLink_GetAnnotRect(link, rect)
        action = raw.FPDFLink_GetAction(link)
        box = (rect.left, rect.bottom, rect.right, rect.top)
        if raw.FPDFAction_GetType(action) == raw.PDFACTION_URI:
            buffer = ctypes.create_string_buffer(200)
            raw.FPDFAction_GetURIPath(document.raw, action, buffer, 200)
            found.append(("uri", box, buffer.value.decode()))
        else:
            found.append(("goto", box, raw.FPDFDest_GetDestPageIndex(document.raw, raw.FPDFLink_GetDest(document.raw, link))))
    return found


def test_each_child_of_a_link_gets_its_own_area():
    doc = svg.Document(200, 100)
    doc.add(svg.A(svg.rect(10, 10, 30, 30), svg.circle(80, 20, 10), href="https://example.com"))
    found = _links(_pdf(doc))
    assert [(kind, target) for kind, _, target in found] == [("uri", "https://example.com")] * 2
    assert found[0][1] == pytest.approx((7.5, 45.0, 30.0, 67.5))


def test_a_link_to_an_element_jumps_to_it():
    doc = svg.Document(200, 100)
    target = doc.rect(100, 50, 20, 20, id="target")
    doc.add(svg.A(svg.rect(10, 60, 30, 30), href=target))
    assert _links(_pdf(doc)) == [("goto", pytest.approx((7.5, 7.5, 30.0, 30.0)), 0)]


def test_a_link_jumps_to_an_element_on_another_page():
    first, second = svg.Document(100, 100), svg.Document(100, 100)
    first.add(svg.A(svg.rect(0, 0, 20, 20), href="#there"))
    second.rect(10, 10, 5, 5, id="there")
    found = _links(_pdf(first, second))
    assert [(kind, target) for kind, _, target in found] == [("goto", 1)]


def test_a_link_to_nothing_writes_no_area():
    doc = svg.Document(100, 100)
    doc.add(svg.A(svg.rect(0, 0, 20, 20), href="#missing"))
    assert _links(_pdf(doc)) == []


def test_links_read_back_around_their_content():
    doc = svg.Document(100, 100)
    doc.add(svg.A(svg.rect(10, 10, 30, 30, fill="red"), href="https://example.com"))
    back = svg.formats.reader("pdf").read(_pdf(doc))
    assert back[0].tag == "a" and back[0].get("xlink:href") == "https://example.com"
