from __future__ import annotations

import warnings

import pytest

import svgwriter as svg
from svgwriter._internal._losses import lost, reporting


def _doc() -> svg.Document:
    doc = svg.Document(120, 80)
    doc.rect(10, 10, 40, 20, id="b", fill="teal").interact.hover(fill="tomato")
    doc.circle(100, 60, 8, filter=svg.filters.blur(2))
    doc.circle(60, 60, 8, filter=svg.filters.drop_shadow())
    doc.text("Neon", x=60, y=40).effect.neon()
    return doc


def _losses(doc: svg.Document, format: str, **options: object) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        doc.export(format, **options)
    return [str(w.message) for w in caught if w.category is svg.errors.ExportLossWarning]


def test_one_grouped_report_per_export() -> None:
    pytest.importorskip("pptx")
    doc = _doc()
    [message] = _losses(doc, "pptx")
    assert message.startswith("pptx: ")
    assert "2 elements with filters or masks drawn as images" in message
    assert "1 text effect dropped" in message and "1 hover interaction dropped (resting state)" in message


def test_drop_fallback_counts_elements_not_leaves() -> None:
    pytest.importorskip("pptx")
    [message] = _losses(_doc(), "pptx", fallback="drop")
    assert "2 filters dropped" in message and "drawn as" not in message


@pytest.mark.parametrize("format", ["pdf", "png"])
def test_still_formats_report_hover(format: str) -> None:
    doc = svg.Document(20, 20)
    doc.rect(0, 0, 10, 10, id="a").interact.hover(fill="red")
    doc.rect(10, 0, 10, 10, id="b").interact.highlight()
    assert _losses(doc, format) == [f"{format}: 2 hover interactions dropped (resting state)"]


@pytest.mark.parametrize("format", ["svg", "html"])
def test_interactive_formats_keep_everything(format: str) -> None:
    assert _losses(_doc(), format) == []


def test_flattened_vector_formats_count_dropped_filters() -> None:
    [message] = _losses(_doc(), "dxf")
    assert message.startswith("dxf: 3 filters dropped") and "hover" in message


def test_nested_reports_join_the_outer_one() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with reporting("demo"):
            lost("thing dropped", "things dropped")
            with reporting("inner"):
                lost("thing dropped", "things dropped", 2)
    assert [str(w.message) for w in caught] == ["demo: 3 things dropped"]
    assert caught[0].filename == __file__
