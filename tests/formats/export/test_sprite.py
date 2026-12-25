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


SHADED = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 24 24">
<defs><linearGradient id="shade"><stop offset="0" stop-color="red"/></linearGradient></defs>
<circle id="dot" cx="12" cy="12" r="8" fill="url(#shade)" aria-labelledby="label">
<animate attributeName="r" to="4" dur="1s" begin="dot.click"/></circle>
<use xlink:href="#dot"/><g id="{inner}"/><title id="label">An icon</title></svg>"""


def _ids(root) -> list[str]:
    return [str(element.get("id")) for element in root.iter() if element.get("id") is not None]


def _symbol(root, name: str):
    return next(element for element in root if element.tag.endswith("symbol") and element.get("id") == name)


def test_icons_sharing_inner_ids_get_unique_ids_whose_references_resolve() -> None:
    icons = [svg.Document.from_string(SHADED.format(inner=inner)) for inner in ("pin", "home")]
    root = wellformed(str(svg.Document.export_all(icons, "sprite", names=["home", "pin"])))
    ids = _ids(root)
    assert len(ids) == len(set(ids))
    assert [symbol.get("id") for symbol in root if symbol.tag.endswith("symbol")] == ["home", "pin"]
    for name in ("home", "pin"):
        symbol = _symbol(root, name)
        inside = set(_ids(symbol)) - {name}
        references = [value for element in symbol.iter() for key, value in element.attrib.items()
                      if key != "id" and ("#" in value or key.endswith("labelledby") or key == "begin")]
        targets = {value.removeprefix("url(#").removesuffix(")").removeprefix("#").split(".")[0]
                   for value in references}
        assert len(references) == 4 and len(targets) == 3 and targets <= inside
    assert {"shade", "shade-2", "dot", "dot-2", "label", "label-2"} <= set(ids)
    assert {"pin-2", "home-2"} <= set(ids)


def test_a_symbol_name_inside_its_own_icon_is_renamed() -> None:
    icon = svg.Document(24, 24)
    icon.circle(12, 12, 8, id="dot")
    root = wellformed(str(svg.Document.export_all([icon], "sprite", names=["dot"])))
    circle = _symbol(root, "dot").find("{*}circle")
    assert _ids(root).count("dot") == 1 and circle is not None and circle.get("id") == "dot-2"


def test_names_name_the_symbols_over_the_root_ids() -> None:
    root = wellformed(str(svg.Document.export_all([_icon("a", "shape"), _icon(None, "shape")], "sprite",
                                                  names=["first", ""])))
    assert [symbol.get("id") for symbol in root if symbol.tag.endswith("symbol")] == ["first", "symbol-2"]
    root = wellformed(str(svg.Document.export_all([_icon("symbol-2", "shape"), _icon(None, "shape")], "sprite")))
    names = [symbol.get("id") for symbol in root if symbol.tag.endswith("symbol")]
    assert names[0] == "symbol-2" and len(set(names)) == 2


def test_names_must_match_the_documents_and_be_unique() -> None:
    with pytest.raises(ValueError, match="one name per document"):
        svg.Document.export_all([_icon(None, "shape")], "sprite", names=["a", "b"])
    with pytest.raises(ValueError, match="two sprite symbols are named 'a'"):
        svg.Document.export_all([_icon(None, "shape"), _icon(None, "shape")], "sprite", names=["a", "a"])


def test_style_sheets_inside_symbols_follow_their_renamed_ids() -> None:
    first, second = svg.Document(10, 10), svg.Document(10, 10)
    for doc, color in ((first, "red"), (second, "blue")):
        doc.root.add(svg.StyleTag(f"#a{{fill:{color}}}"))
        doc.rect(0, 0, 5, 5, id="a")
    text = svg.Document.export_all([first, second], "sprite", names=["one", "two"])
    assert isinstance(text, str) and "#a{fill:red}" in text and "#a-2{fill:blue}" in text and 'id="a-2"' in text
