"""Typefaces from font files inside layouts: measuring with the face's metrics, embedding and outlining."""

import base64
import re

import pytest
import skia

import svgwriter as svg

from .conftest import BOLD_GLYPH, GLYPH

EM = 1000
SIZE = 10
ASCENT, DESCENT = 0.8, 0.2
GAP = 2


FONT_ENGINE_SLACK = 0.01
"""Font engines round advances and metrics slightly differently per platform (CoreText, FreeType)."""


def advance(glyph: int) -> float:
    return (glyph + 100) * SIZE / EM


def test_vstack_measures_with_the_face_metrics(typeface):
    regular = svg.text("AA", font_family=typeface, font_size=SIZE)
    bold = svg.text("AA", font=typeface, font_size=SIZE, font_weight="bold")
    stack = svg.VStack(regular, bold, gap=GAP)
    line = (ASCENT + DESCENT) * SIZE
    stack_box, bold_box, regular_box = stack.bbox, bold.bbox, regular.bbox
    assert stack_box is not None and bold_box is not None and regular_box is not None
    assert stack_box.height == pytest.approx(2 * line + GAP, abs=FONT_ENGINE_SLACK)
    assert stack_box.width == pytest.approx(2 * advance(BOLD_GLYPH), abs=FONT_ENGINE_SLACK)
    assert bold_box.width == pytest.approx(advance(BOLD_GLYPH) + BOLD_GLYPH * SIZE / EM, abs=FONT_ENGINE_SLACK)
    assert regular_box.width == pytest.approx(advance(GLYPH) + GLYPH * SIZE / EM, abs=FONT_ENGINE_SLACK)


def test_embed_fonts_after_layout_writes_each_used_face_once(typeface, font_files):
    doc = svg.Document(100, 60)
    doc += svg.VStack(svg.text("AA", font_family=typeface, font_size=SIZE),
                      svg.text("A", font_family=typeface, font_size=SIZE, font_weight=700),
                      svg.text("A", font_family=typeface, font_size=SIZE), gap=GAP)
    sheet = doc.embed_fonts(typeface)
    assert sheet is not None
    text = doc.to_string()
    sources = re.findall(r"base64,([A-Za-z0-9+/=]+)", sheet.css)
    assert text.count("@font-face") == 2 and len(sources) == 2
    for source in sources:
        font = skia.Font(skia.Typeface.MakeFromData(skia.Data.MakeWithCopy(base64.b64decode(source))), SIZE)
        assert font.textToGlyphs("A")[0] != 0
    whole_sheet = doc.embed_fonts(typeface, subset=False)
    assert whole_sheet is not None
    whole = re.findall(r"base64,([A-Za-z0-9+/=]+)", whole_sheet.css)
    assert {base64.b64decode(s) for s in whole} == {path.read_bytes() for path in font_files}


def test_theme_font_family_picks_the_face_for_the_role_weight(typeface):
    theme = svg.themes.get("default").replace(fonts={"family": typeface.name})
    doc = svg.Document(100, 60, theme=theme)
    doc += svg.VStack(svg.text("AA").as_role("title"), svg.text("AA").as_role("text"))
    assert [face.weight for face in doc.used_faces(typeface)] == [(700, 700), (400, 400)]


def test_to_path_of_laid_out_text_keeps_the_placed_outline(typeface):
    text = svg.text("AA", font_family=typeface, font_size=SIZE)
    stack = svg.VStack(svg.rect(0, 0, 30, 12), text, gap=GAP).translate(5, 5)
    outline = text.to_path()
    assert outline.bbox == text.bbox
    assert outline.bbox is not None
    assert outline.bbox.y == pytest.approx(12 + GAP + (ASCENT - 0.7) * SIZE, abs=FONT_ENGINE_SLACK)
    assert stack.bbox.y == 5
