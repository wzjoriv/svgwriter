from __future__ import annotations

import re
from typing import Any

import vecscript as vs
from vecscript import formats


def exported(doc: vs.Document, fmt: str) -> Any:
    return doc.export(fmt)


def opened(fmt: str, data: Any) -> Any:
    return formats.reader(fmt).read(data)

def layered() -> vs.Document:
    doc = vs.Document(100, 100)
    doc.rect(0, 0, 10, 10, fill="green")
    back = doc.layer("Back")
    back.rect(0, 0, 50, 50, fill="red")
    back.visible = False
    doc.layer("Fore ü").rect(50, 50, 50, 50, fill="blue")
    doc.circle(5, 95, 4, fill="black")
    return doc


def test_layers_become_optional_content_groups() -> None:
    data = exported(layered(), "pdf")
    assert data.startswith(b"%PDF-1.5")
    assert len(re.findall(rb"/Type /Page\b", data)) == 1
    assert data.count(b"/Type /OCG") == 2 and b"/OCProperties" in data
    assert re.search(rb"/OFF \[(\d+) 0 R\]", data) is not None


def test_layers_read_back_with_names_visibility_and_order() -> None:
    doc = layered()
    back = opened("pdf", exported(doc, "pdf"))
    assert [(e.tag, e.label) for e in back] == [
        ("path", None), ("g", "Back"), ("g", "Fore ü"), ("path", None)]
    assert [e.visible for e in back if isinstance(e, vs.Layer)] == [False, True]
    assert back[1][0].get("fill") == "#ff0000" and back[2][0].get("fill") == "#0000ff"


def test_hidden_layers_do_not_show() -> None:
    doc = layered()
    pixels = opened("pdf", exported(doc, "pdf")).rasterize()
    assert abs(pixels - doc.rasterize()).mean() < 0.01
    assert pixels[25, 25, 3] == 0


def test_links_inside_layers_are_kept() -> None:
    doc = vs.Document(100, 40)
    layer = doc.layer("Links")
    link = layer.add(vs.A(href="https://example.com"))
    link.rect(10, 10, 30, 20, fill="navy")
    back = opened("pdf", exported(doc, "pdf"))
    (layer_back,) = [e for e in back if isinstance(e, vs.Layer)]
    assert [e.tag for e in layer_back] == ["a"]


def test_pages_without_layers_are_unchanged() -> None:
    doc = vs.Document(20, 20)
    doc.rect(0, 0, 5, 5)
    assert b"/OCProperties" not in exported(doc, "pdf")
