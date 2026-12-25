"""Every catalog module browses alike: list(), get(name) and swatches()."""

from __future__ import annotations

import pytest

import vecscript as vs
from vecscript.errors import UnknownNameError

SHEETS = [vs.patterns, vs.gradients, vs.filters, vs.markers, vs.effects, vs.paths, vs.path_effects]


@pytest.mark.parametrize("module", [*SHEETS, vs.interactions], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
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
    assert isinstance(sheet, vs.Document) and sheet.width > 0 and sheet.height > 0
    assert "swatches" in module.__all__
    text = sheet.to_string()
    assert any(f">{name}<" in text for name in module.list())


def test_catalog_swatches():
    sheet = vs.themes.swatches()
    assert isinstance(sheet, vs.Document) and "paper" in sheet.to_string()


def test_sheet_names_follow_the_document_theme() -> None:
    sheet = vs.callouts.swatches()
    names = [text for text in sheet.find_all(vs.Text) if text.text_content in ("speech", "callout (9)")]
    assert names and all("role-text" in text.classes and "fill" not in text.style for text in names)
    default = vs.themes.get("default")
    for theme in (default.light, default.dark):
        sheet.theme = theme
        assert str(theme.to_css(["text"])).split("{")[1].split(";")[0] in sheet.to_string()


def test_profile_cards_are_readable() -> None:
    sheet = vs.colors.profiles.swatches()
    texts = [t for t in sheet.find_all(vs.Text) if t.text_content.endswith(("display", "output"))]
    assert texts
    for text in texts:
        matrix = text.parent.parent.matrix if text.parent.parent is not None else None
        scale = 1.0 if matrix is None else matrix.a
        assert float(str(text.get("font-size"))) * scale >= 7


def test_long_names_never_reach_the_next_cell() -> None:
    sheet = vs.icons.swatches()
    rows: dict[float, list[vs.BBox]] = {}
    for text in sheet.find_all(vs.Text)[1:]:
        box = text.bbox
        assert not box.empty and float(str(text.get("font-size"))) >= 9 * 0.85 - 1e-6
        rows.setdefault(round(box.y), []).append(box)
    for boxes in rows.values():
        boxes.sort(key=lambda box: box.x)
        assert all(left.x + left.width < right.x for left, right in zip(boxes, boxes[1:], strict=False))
