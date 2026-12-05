"""Every catalogue module browses alike: list(), get(name) and swatches()."""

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


def test_catalogue_swatches():
    sheet = svg.themes.swatches()
    assert isinstance(sheet, svg.Document) and "dark" in sheet.to_string()
