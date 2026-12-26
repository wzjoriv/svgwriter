"""A ``<use>`` of a ``<symbol>`` measures what the symbol draws."""

from __future__ import annotations

import numpy as np
import pytest

import vecscript as vs


def painted(doc: vs.Document) -> tuple[float, float, float, float]:
    rows, columns = np.nonzero(np.asarray(doc.rasterize())[..., 3] > 0.5)
    return columns.min(), rows.min(), columns.max() + 1 - columns.min(), rows.max() + 1 - rows.min()


def placed(symbol: vs.Symbol, **size: float) -> tuple[vs.Document, vs.Use]:
    doc = vs.Document(width=96, height=96)
    doc.add(symbol)
    return doc, doc.add(vs.Use(symbol, **size))


@pytest.mark.parametrize("size", [{"x": 10, "y": 20, "width": 48, "height": 48}, {}])
def test_bbox_is_the_drawing_fitted_from_the_view_box(size: dict[str, float]) -> None:
    doc, use = placed(vs.Symbol(vs.rect(6, 6, 6, 12), view_box=(0, 0, 24, 24)), **size)
    np.testing.assert_allclose(tuple(use.bbox), painted(doc))


@pytest.mark.parametrize("overflow,width", [(None, 4.0), ("visible", 20.0)])
def test_bbox_is_cut_to_the_viewport_unless_it_overflows(overflow: str | None, width: float) -> None:
    symbol = vs.Symbol(vs.rect(20, 0, 20, 10), view_box=(0, 0, 24, 24), overflow=overflow)
    assert placed(symbol, width=24, height=24)[1].bbox.width == width


def test_bbox_follows_an_edit_of_the_symbol() -> None:
    mark = vs.rect(2, 2, 4, 4)
    use = placed(vs.Symbol(mark), x=10)[1]
    assert use.bbox == (12, 2, 4, 4)
    mark.width = 8
    assert use.bbox == (12, 2, 8, 4)


def test_an_empty_symbol_has_no_box() -> None:
    assert placed(vs.Symbol(), width=24, height=24)[1].bbox.empty
