"""Every catalog module browses alike: list(), get(name) and swatches()."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import UnknownNameError

SHEETS = [svg.patterns, svg.gradients, svg.filters, svg.markers, svg.effects, svg.paths, svg.path_effects]


@pytest.mark.parametrize("module", [*SHEETS, svg.interactions], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_list_and_get(module):
    names = module.list()
    assert names == sorted(names) and names
    for name in names:
        assert module.get(name) is not None
    assert {"list", "get"} <= set(module.__all__) and {"list", "get"} <= set(dir(module))
    with pytest.raises(UnknownNameError):
        module.get("no_such_entry")


@pytest.mark.parametrize("module", SHEETS, ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_swatches(module):
    sheet = module.swatches()
    assert isinstance(sheet, svg.Document) and sheet.width > 0 and sheet.height > 0
    assert "swatches" in module.__all__
    text = sheet.to_string()
    assert any(f">{name}<" in text for name in module.list())


def test_catalog_swatches():
    sheet = svg.themes.swatches()
    assert isinstance(sheet, svg.Document) and "paper" in sheet.to_string()


def test_sheet_names_follow_the_document_theme() -> None:
    sheet = svg.callouts.swatches()
    names = [text for text in sheet.find_all(svg.Text) if text.text_content in ("speech", "callout (9)")]
    assert names and all("role-text" in text.classes and "fill" not in text.style for text in names)
    default = svg.themes.get("default")
    for theme in (default.light, default.dark):
        sheet.theme = theme
        assert str(theme.to_css(["text"])).split("{")[1].split(";")[0] in sheet.to_string()
