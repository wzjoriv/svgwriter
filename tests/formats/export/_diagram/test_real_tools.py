"""The diagram importers against the real programs (run in CI's weekly ``tools`` job); the calling contract is in test_diagram.py."""

from __future__ import annotations

import warnings

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.formats.export._diagram import read_d2, read_dot, read_mermaid, read_plantuml

SHAPES = frozenset({"rect", "polygon", "ellipse", "circle", "path"})
INK_ALPHA = 0
MIN_NODE_INK = 0.02
"""The least share of the picture that drawn boxes and lines cover; text alone stays far below it."""


def _words(doc: svg.Document) -> list[str]:
    """The text of every ``<text>``, whitespace collapsed, in document order."""
    return [" ".join(text.text_content.split()) for text in doc.root.iter("text")]


def _center(doc: svg.Document, word: str) -> svg.Point:
    """The page position of the middle of the first text reading *word*."""
    text = next(text for text in doc.root.iter("text") if " ".join(text.text_content.split()) == word)
    box = text.local_bbox
    assert box is not None, word
    return text.to_page((box.x + box.width / 2, box.y + box.height / 2))


def _shapes(doc: svg.Document) -> int:
    return sum(1 for element in doc.root.iter() if element.tag in SHAPES)


def _ink(doc: svg.Document) -> float:
    """The share of the rendered picture that is not transparent or white."""
    pixels = doc.rasterize()
    drawn = (pixels[..., 3] > INK_ALPHA) & (pixels[..., :3].min(axis=-1) < 1)
    return float(np.mean(drawn))


def _quiet(read: object, source: bytes) -> svg.Document:
    """Import *source*, failing on any warning (a missing font, an unread style)."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        doc = read(source)  # type: ignore[operator]
        _ink(doc)
    return doc


@pytest.mark.tool("dot")
def test_graphviz_lays_out_top_to_bottom() -> None:
    doc = _quiet(read_dot, b'digraph G { Start [shape=box]; Start -> Finish [label="go"]; }')
    assert {"Start", "Finish", "go"} <= set(_words(doc))
    assert _center(doc, "Start").y < _center(doc, "Finish").y
    assert _shapes(doc) >= 3 and _ink(doc) > MIN_NODE_INK


@pytest.mark.tool("dot")
def test_graphviz_other_engine() -> None:
    doc = _quiet(lambda data: read_dot(data, engine="neato"), b"graph { a -- b -- c -- a }")
    assert sorted(_words(doc)) == ["a", "b", "c"]


@pytest.mark.tool("d2")
def test_d2_draws_with_its_embedded_fonts() -> None:
    doc = _quiet(read_d2, b"Start -> Finish: go\n")
    assert {"Start", "Finish", "go"} <= set(_words(doc))
    assert _center(doc, "Start").y < _center(doc, "Finish").y
    assert _shapes(doc) >= 3 and _ink(doc) > MIN_NODE_INK


@pytest.mark.tool("mmdc")
def test_mermaid_flowchart_has_svg_labels_and_visible_boxes() -> None:
    doc = _quiet(read_mermaid, b"flowchart LR\n  Start[Start] -->|go| Finish(Finish)\n")
    assert not any(element.tag == "foreignObject" for element in doc.root.iter())
    assert {"Start", "Finish", "go"} <= set(_words(doc))
    assert _center(doc, "Start").x < _center(doc, "Finish").x
    assert _ink(doc) > MIN_NODE_INK


@pytest.mark.tool("mmdc")
def test_mermaid_sequence_diagram() -> None:
    doc = _quiet(read_mermaid, b"sequenceDiagram\n  Alice->>Bob: Hello\n  Bob-->>Alice: Hi\n")
    words = _words(doc)
    assert words.count("Alice") >= 1 and words.count("Bob") >= 1 and {"Hello", "Hi"} <= set(words)
    assert _center(doc, "Alice").x < _center(doc, "Bob").x
    assert _center(doc, "Hello").y < _center(doc, "Hi").y
    assert _ink(doc) > MIN_NODE_INK


@pytest.mark.tool("plantuml")
def test_plantuml_sequence_diagram() -> None:
    doc = _quiet(read_plantuml, b"@startuml\nAlice -> Bob: Hello\nBob --> Alice: Hi\n@enduml\n")
    words = _words(doc)
    assert {"Alice", "Bob", "Hello", "Hi"} <= set(words)
    assert _center(doc, "Alice").x < _center(doc, "Bob").x
    assert _center(doc, "Hello").y < _center(doc, "Hi").y
    assert _shapes(doc) >= 4 and _ink(doc) > MIN_NODE_INK


@pytest.mark.tool("dot")
def test_open_routes_a_dot_file(tmp_path) -> None:
    path = tmp_path / "graph.gv"
    path.write_text("digraph { Here -> There }", encoding="utf-8")
    assert {"Here", "There"} <= set(_words(svg.Document.open(path)))


@pytest.mark.tool("dot")
def test_graphviz_syntax_error_is_reported() -> None:
    with pytest.raises(svg.errors.DiagramToolError, match="dot"):
        read_dot(b"digraph { a -> }")


@pytest.mark.tool("latex", "dvisvgm")
def test_latex_formula_becomes_outlines() -> None:
    formula = svg.latex(r"\frac{a}{b}", display=True, engine="tex")
    box = formula.bbox
    assert formula.tag == "g" and box is not None and box.height > box.width * 0.5
    assert not any(element.tag == "text" for element in formula.iter())
