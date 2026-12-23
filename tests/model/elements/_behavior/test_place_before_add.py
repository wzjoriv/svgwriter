"""Placing text before it joins a document measures with the theme then in effect; ``keep=True`` fixes it later."""

import svgwriter as svg


def _gap(keep: bool) -> float:
    big = svg.themes.get("default").replace(roles={"text": {"font-size": "40px"}})
    doc = svg.Document(width=300, height=200, theme=big)
    anchor = svg.rect(100, 0, 10, 10)
    label = svg.text("Hello").as_role("text")
    label.left_of(anchor, gap=5, keep=keep)
    doc.add(anchor)
    doc.add(label)
    left, right = label.bbox, anchor.bbox
    assert left is not None and right is not None
    return right.x - (left.x + left.width)


def test_keep_places_again_with_the_document_theme() -> None:
    assert _gap(keep=True) == 5


def test_placing_before_adding_is_measured_early() -> None:
    assert _gap(keep=False) != 5
