from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter._internal._typography._bidi import visual_runs

HEBREW, ARABIC = "\u05e9\u05dc\u05d5\u05dd", "\u0645\u0631\u062d\u0628\u0627"


@pytest.mark.parametrize("text, rtl, expected", [
    ("abc", False, [(0, 3, False)]),
    (HEBREW, False, [(0, 4, True)]),
    (f"{HEBREW} abc", True, [(5, 8, False), (0, 5, True)]),
    (f"{HEBREW} abc", False, [(0, 4, True), (4, 8, False)]),
    (f"{ARABIC} 123", False, [(6, 9, False), (0, 6, True)]),
    (f"abc {HEBREW} 12 def", False, [(0, 4, False), (9, 11, False), (4, 9, True), (11, 15, False)]),
])
def test_visual_runs(text: str, rtl: bool, expected: list[tuple[int, int, bool]]) -> None:
    assert visual_runs(text, rtl) == expected


@pytest.mark.parametrize("direction", ["ltr", "rtl"])
@pytest.mark.parametrize("script", [HEBREW, ARABIC])
def test_numbers_and_latin_inside_right_to_left_text_read_left_to_right(script: str, direction: str) -> None:
    pytest.importorskip("uharfbuzz")
    boxes = svg.Text(f"{script} 12 ab", x=0, y=20, font_size=20, direction=direction).glyph_boxes()
    left: dict[str, float] = {}
    for box in boxes:
        bbox = box.placed().bbox
        if box.char in "12ab" and bbox is not None:
            left[box.char] = bbox.x
    assert left["1"] < left["2"] and left["a"] < left["b"]
