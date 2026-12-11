"""Tests for ``svg.Callout``: a bubble that fits its content, with a tail at a point of its box."""

from __future__ import annotations

import warnings

import pytest

import svgwriter as svg


def test_string_becomes_text_and_bubble_wraps_it() -> None:
    say = svg.Callout("Hello", padding=6)
    assert isinstance(say.parts.content, svg.TextBlock)
    bubble, text = say.parts.bubble.bbox, say.parts.content.bbox
    assert bubble.x <= text.x - 6 + 1e-6 and bubble.y <= text.y - 6 + 1e-6


def test_bubble_redraws_when_content_grows() -> None:
    say = svg.Callout("Hi")
    before = say.parts.bubble.bbox.width
    say.parts.content.text_content = "A much longer remark"
    assert say.parts.bubble.bbox.width > before


def test_width_wraps_text() -> None:
    assert len(svg.Callout("one two three four five six", width=80).parts.content.lines) > 1


@pytest.mark.parametrize(("tail", "offset", "side", "reach"), [
    ("bottom-left", (16, 14), "below", 14), ("top", (0, -20), "above", 20),
    ("right", (20, 0), "right", 20), ("left", (-20, 0), "left", 20)])
def test_tail_leaves_the_named_side(tail: str, offset: tuple[float, float], side: str, reach: float) -> None:
    say = svg.Callout("Hi", tail=tail, tail_offset=offset)
    box, bubble = say.bbox, say.parts.bubble.bbox
    found = {"below": bubble.y + bubble.height - (box.y + box.height), "above": box.y - bubble.y,
             "right": bubble.x + bubble.width - (box.x + box.width), "left": box.x - bubble.x}[side]
    assert found == pytest.approx(reach, abs=0.5)


def test_bad_tail_values_raise() -> None:
    with pytest.raises(ValueError):
        svg.Callout("Hi", tail_offset=(1, 2, 3))
    with pytest.raises((ValueError, KeyError)):
        svg.Callout("Hi", tail="nowhere")


def test_elements_as_content() -> None:
    say = svg.Callout(svg.circle(0, 0, 10, fill="gold"), padding=4)
    assert say.parts.content.tag == "circle"
    assert say.bbox.width == pytest.approx(28)


def test_saves_and_reopens_with_bubble_edits() -> None:
    say = svg.Callout("Saved", tail="right", tail_offset=(18, 0), stroke="#334155")
    say.parts.bubble.opacity = 0.8
    doc = svg.Document(200, 80)
    doc.add(say).translate(10, 10)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        opened = svg.Document.from_string(doc.to_string())[0]
    assert type(opened) is svg.Callout and opened.tail == "right"
    assert str(opened.parts.bubble.opacity) == "0.8"
    assert opened.parts.bubble.d == say.parts.bubble.d


def test_plain_is_one_path_and_text() -> None:
    flat = svg.Callout("Flat").plain()
    assert type(flat) is svg.Group and flat[0].tag == "path" and "Flat" in flat.to_string()
