"""The ``sprite`` format: several documents as the ``<symbol>`` elements of one SVG."""

from __future__ import annotations

import warnings

import pytest

import svgwriter as svg
from tests.conftest import wellformed


def _icon(name: str | None, role: str) -> svg.Document:
    doc = svg.Document(24, 24)
    doc.circle(12, 12, 8).as_role(role)
    if name:
        doc.root.set("id", name)
    return doc


def test_one_symbol_per_document_with_its_view_box() -> None:
    root = wellformed(svg.Document.export_all([_icon("dot", "shape"), _icon(None, "accent")], "sprite"))
    symbols = [element for element in root if element.tag.endswith("symbol")]
    assert [(symbol.get("id"), symbol.get("viewBox")) for symbol in symbols] == [("dot", "0 0 24 24"),
                                                                                  ("symbol-2", "0 0 24 24")]
    assert root.get("width") is None


def test_one_theme_sheet_for_every_symbol() -> None:
    with svg.themes.get("default").dark:
        icons = [_icon("a", "shape"), _icon("b", "accent")]
    text = svg.Document.export_all(icons, "sprite")
    assert text.count("<style") == 1 and ".role-shape" in text and ".role-accent" in text


def test_a_single_document_and_the_file_name() -> None:
    assert "<symbol" in _icon("dot", "shape").export("sprite")
    assert svg.formats.writer("sprite").extensions == (".sprite.svg",)


def test_the_sprite_extension_selects_the_sprite_format(tmp_path) -> None:
    assert svg.formats.writer(tmp_path / "icons.sprite.svg").name == "sprite"
    assert svg.formats.writer(tmp_path / "my.figure.svg").name == "svg"
    one = _icon("dot", "shape").save(tmp_path / "one.sprite.svg")
    assert '<symbol id="dot"' in one.read_text(encoding="utf-8")
    many = svg.Document.save_all([_icon("a", "shape"), _icon("b", "shape")], tmp_path / "many.sprite.svg")
    assert many.read_text(encoding="utf-8").count("<symbol") == 2
    plain = _icon("dot", "shape").save(tmp_path / "plain.svg")
    assert "<symbol" not in plain.read_text(encoding="utf-8")


def test_several_documents_to_a_single_page_format_point_to_the_multi_page_ones(tmp_path) -> None:
    with pytest.raises(ValueError, match=r"the png format holds one document; .*multi-page format: drawio, pdf, pptx, sprite"):
        svg.Document.save_all([_icon("a", "shape"), _icon("b", "shape")], tmp_path / "a.png")


def test_a_sprite_reads_back_as_its_icons_and_writes_the_same_sprite() -> None:
    icons = [_icon("dot", "shape"), _icon(None, "accent"), _icon("ring", "shape")]
    source = str(svg.Document.export_all(icons, "sprite"))
    back = svg.formats.reader("sprite").read(source.encode(), page=None)
    assert isinstance(back, list)
    assert [doc.root.get("id") for doc in back] == ["dot", None, "ring"]
    assert [doc.root.get("viewBox") for doc in back] == [icon.root.get("viewBox") for icon in icons]
    assert svg.Document.export_all(back, "sprite") == source
    one = svg.formats.reader("sprite").read(source.encode(), page=2)
    assert isinstance(one, svg.Document) and one.root.get("id") == "ring"
    with pytest.raises(ValueError, match="out of range"):
        svg.formats.reader("sprite").read(source.encode(), page=3)


def test_a_sprite_file_opens_as_its_icons_and_a_plain_svg_file_as_the_sheet(tmp_path) -> None:
    icons = [_icon("dot", "shape"), _icon("ring", "shape")]
    source = str(svg.Document.export_all(icons, "sprite"))
    found = svg.formats.detect(source.encode())
    assert found is not None and found.name == "sprite"
    assert svg.Document.from_string(source).root.get("id") == "dot"
    sprite = tmp_path / "icons.sprite.svg"
    sprite.write_text(source, encoding="utf-8")
    assert svg.Document.open(sprite).root.get("id") == "dot"
    assert [doc.root.get("id") for doc in svg.Document.open_all(sprite)] == ["dot", "ring"]
    sheet = tmp_path / "icons.svg"
    sheet.write_text(source, encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        opened = svg.Document.open(sheet)
    assert [child.tag for child in opened.root.children if not isinstance(child, str)].count("symbol") == 2


@pytest.mark.parametrize("source", [
    b'<svg xmlns="http://www.w3.org/2000/svg"><symbol id="a"/><use href="#a"/></svg>',
    b'<svg xmlns="http://www.w3.org/2000/svg"><defs><symbol id="a"/></defs><rect width="1" height="1"/></svg>',
    b'<svg xmlns="http://www.w3.org/2000/svg"><symbol><rect width="1" height="1"/></symbol></svg>',
])
def test_a_drawing_that_holds_symbols_is_still_svg(source: bytes) -> None:
    found = svg.formats.detect(source)
    assert found is not None and found.name == "svg"
    assert not svg.formats.get("sprite").recognizes(source)
