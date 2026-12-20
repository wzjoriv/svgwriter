from __future__ import annotations

import io

import pytest

import svgwriter as svg


def _link(element: svg.Element) -> svg.A:
    link = element.parent
    assert isinstance(link, svg.A)
    return link


def test_link_wraps_the_element_in_place():
    doc = svg.Document(100, 100)
    first, second, third = doc.rect(0, 0, 5, 5), doc.rect(10, 0, 5, 5), doc.rect(20, 0, 5, 5)
    assert second.link("https://example.com") is second
    assert [c.tag for c in doc.root] == ["rect", "a", "rect"]
    link = _link(second)
    assert link.parent is doc.root and list(link) == [second]
    assert str(link.href) == "https://example.com"
    assert doc.root[0] is first and doc.root[2] is third


def test_link_keeps_the_element_id_and_chains():
    doc = svg.Document(100, 100)
    box = doc.rect(0, 0, 5, 5, id="box").link("#x", target="_blank").translate(1, 1)
    assert box.id == "box" and _link(box).get("target") == "_blank"


def test_link_to_an_element_gives_it_an_id():
    doc = svg.Document(100, 100)
    there = doc.circle(50, 50, 5)
    here = doc.rect(0, 0, 5, 5).link(there)
    assert str(_link(here).href) == f"#{there.id}"


def test_linking_again_updates_instead_of_nesting():
    doc = svg.Document(100, 100)
    box = doc.rect(0, 0, 5, 5).link("https://a.example", target="_blank")
    link = _link(box)
    box.link("https://b.example")
    assert box.parent is link and link.parent is doc.root
    assert str(link.href) == "https://b.example" and link.get("target") == "_blank"
    box.link("https://b.example", target="_self")
    assert link.get("target") == "_self"


def test_a_group_can_be_linked():
    doc = svg.Document(100, 100)
    group = doc.group(svg.rect(0, 0, 5, 5)).link("https://example.com")
    assert _link(group).tag == "a" and len(doc.root) == 1


def test_unlink_puts_the_element_back():
    doc = svg.Document(100, 100)
    first, second = doc.rect(0, 0, 5, 5), doc.rect(10, 0, 5, 5)
    first.link("#x").unlink()
    assert list(doc.root) == [first, second]
    assert first.parent is doc.root


def test_unlink_without_a_link_does_nothing():
    doc = svg.Document(100, 100)
    box = doc.rect(0, 0, 5, 5)
    assert box.unlink() is box and box.parent is doc.root
    assert svg.rect(0, 0, 1, 1).unlink().parent is None


def test_unlink_leaves_the_other_children_of_a_shared_link():
    doc = svg.Document(100, 100)
    first, second = svg.rect(0, 0, 5, 5), svg.rect(10, 0, 5, 5)
    link = doc.add(svg.A(first, second, href="#x"))
    first.unlink()
    assert list(doc.root) == [first, link] and list(link) == [second]


def test_a_detached_linked_element_adds_its_link():
    doc = svg.Document(100, 100)
    box = doc.add(svg.rect(0, 0, 5, 5).link("https://example.com"))
    assert _link(box).tag == "a" and _link(box).parent is doc.root


def test_a_group_wraps_instead_of_adding_a_link():
    group = svg.group().link("https://example.com")
    assert len(group) == 0 and _link(group).tag == "a"


def test_pdf_export_keeps_the_links():
    pdfium = pytest.importorskip("pypdfium2")
    doc = svg.Document(200, 100)
    there = doc.rect(100, 50, 20, 20)
    doc.rect(10, 10, 30, 30).link("https://example.com")
    doc.rect(10, 60, 30, 30).link(there)
    data = doc.export("pdf")
    assert isinstance(data, bytes)
    page = pdfium.PdfDocument(data)[0]
    import ctypes

    import pypdfium2.raw as raw  # type: ignore[import-not-found]

    position, link, count = ctypes.c_int(0), raw.FPDF_LINK(), 0
    while raw.FPDFLink_Enumerate(page.raw, ctypes.byref(position), ctypes.byref(link)):
        count += 1
    assert count == 2


def test_pptx_export_keeps_the_links():
    pptx = pytest.importorskip("pptx")
    doc = svg.Document(200, 100)
    there = doc.rect(100, 50, 20, 20, fill="blue")
    doc.rect(10, 10, 30, 30, fill="red").link("https://example.com")
    doc.rect(10, 60, 30, 30, fill="green").link(there)
    data = doc.export("pptx")
    assert isinstance(data, bytes)
    shapes = list(pptx.Presentation(io.BytesIO(data)).slides[0].shapes)
    addresses = [s.click_action.hyperlink.address for s in shapes]
    assert "https://example.com" in addresses
    assert any(s.click_action.target_slide is not None for s in shapes)
