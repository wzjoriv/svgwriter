"""The ``sprite`` format: several documents as the ``<symbol>`` elements of one SVG."""

from __future__ import annotations

import svgwriter as svg

from tests.conftest import wellformed


def _icon(name: str | None, role: str) -> svg.Document:
    doc = svg.Document(24, 24)
    doc.circle(12, 12, 8).as_role(role)
    if name:
        doc.root.set("id", name)
    return doc


def test_one_symbol_per_document_with_its_view_box() -> None:
    root = wellformed(svg.export.export([_icon("dot", "shape"), _icon(None, "accent")], "sprite"))
    symbols = [element for element in root if element.tag.endswith("symbol")]
    assert [(symbol.get("id"), symbol.get("viewBox")) for symbol in symbols] == [("dot", "0 0 24 24"),
                                                                                  ("symbol-2", "0 0 24 24")]
    assert root.get("width") is None


def test_one_theme_sheet_for_every_symbol() -> None:
    with svg.themes.get("dark"):
        icons = [_icon("a", "shape"), _icon("b", "accent")]
    text = svg.export.export(icons, "sprite")
    assert text.count("<style") == 1 and ".role-shape" in text and ".role-accent" in text


def test_a_single_document_and_the_file_name() -> None:
    assert "<symbol" in svg.export.export(_icon("dot", "shape"), "sprite")
    assert svg.formats.writer("sprite").extensions == (".sprite.svg",)
