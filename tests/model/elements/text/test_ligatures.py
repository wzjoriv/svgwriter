"""Ligatures: drawn when ``font-variant-ligatures`` asks for them, in layout and every export."""

import io
import zipfile
from xml.etree import ElementTree

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._flat._text_runs import text_runs
from svgwriter._internal._typography._font_constants import LIGATURE_FEATURES
from svgwriter._internal._typography._fonts import font_for
from svgwriter._internal._typography._shaping import harfbuzz, ligature_features, shape_ligatures
from svgwriter.formats.export._office._docx import word_ligatures
from svgwriter.formats.export._vector._eps import to_eps
from svgwriter.ops import text_outline, text_width

SAMPLE = "office affine fluffy"
CANDIDATES = ("Calibri", "DejaVu Sans", "Noto Sans", "Constantia")


def _family():
    if harfbuzz() is None:
        pytest.skip("needs uharfbuzz")
    for family in CANDIDATES:
        font = font_for("f", family, 40)
        if font.getTypeface().getFamilyName() == family and shape_ligatures(
                "ffi", font, dict(LIGATURE_FEATURES)) is not None:
            return family
    pytest.skip("no installed font with ligatures")


@pytest.fixture
def family():
    return _family()


def _text(family, **kwargs):
    return svg.Text(SAMPLE, x=10, y=50, font_family=family, font_size=40, xml_space="preserve", **kwargs)


def _end(text):
    boxes = text.glyph_boxes()
    return boxes[-1].x + boxes[-1].advance


def test_the_keyword_writes_the_css_property():
    text = svg.Text("fi", font_variant_ligatures=["common-ligatures", "discretionary-ligatures"])
    assert str(text) == '<text style="font-variant-ligatures:common-ligatures discretionary-ligatures">fi</text>'
    assert str(svg.TSpan("fi", font_variant_ligatures="none")) == '<tspan style="font-variant-ligatures:none">fi</tspan>'


@pytest.mark.parametrize(("value", "expected"), [
    (None, None), ("none", None), ("no-common-ligatures no-contextual", None),
    ("normal", {"liga": True, "clig": True, "calt": True, "dlig": False, "hlig": False}),
    (["no-common-ligatures", "discretionary-ligatures"],
     {"liga": False, "clig": False, "calt": True, "dlig": True, "hlig": False}),
])
def test_keywords_become_harfbuzz_features(value, expected):
    assert ligature_features(value) == expected


def test_an_unknown_keyword_is_refused():
    with pytest.raises(ValueError, match="font-variant-ligatures"):
        ligature_features("common")


def test_ligatures_join_letters_into_one_glyph(family):
    joined = _text(family, font_variant_ligatures="normal").glyph_boxes()
    starts = [index for index, box in enumerate(joined) if box.ligature is not None]
    assert starts and {joined[index].char for index in starts} == {"f"}
    assert all(len(box.ligature.text) > 1 for box in joined if box.ligature is not None)
    first = starts[0]
    follower = joined[first + 1]
    assert follower.advance == 0 and not len(follower.outline)
    assert _end(_text(family, font_variant_ligatures="normal")) < _end(_text(family))


@pytest.mark.parametrize("style", [{}, {"font_variant_ligatures": "none"},
                                   {"font_variant_ligatures": "normal", "letter_spacing": 2}])
def test_without_ligatures_the_layout_is_letter_by_letter(family, style):
    boxes = _text(family, **style).glyph_boxes()
    assert all(box.ligature is None for box in boxes) and all(box.advance > 0 for box in boxes)


def test_ligatures_inherit_and_keep_kerning_switch(family):
    text = _text(family)
    svg.Group(text, style="font-variant-ligatures: normal")
    assert any(box.ligature is not None for box in text.glyph_boxes())
    assert any(box.ligature is not None for box in _text(family, font_variant_ligatures="normal",
                                                          font_kerning="none").glyph_boxes())


def test_measuring_and_outlines_follow_the_keyword(family):
    width = text_width(SAMPLE, font_family=family, font_size=40, font_variant_ligatures="normal")
    assert width == pytest.approx(_end(_text(family, font_variant_ligatures="normal")) - 10)
    assert width < text_width(SAMPLE, font_family=family, font_size=40)
    joined = text_outline(SAMPLE, font_family=family, font_size=40, font_variant_ligatures="normal").bbox
    plain = text_outline(SAMPLE, font_family=family, font_size=40).bbox
    assert joined is not None and plain is not None and joined.width < plain.width


def _document(family, **style):
    doc = svg.Document(420, 70)
    doc.rect(0, 0, 420, 70, fill="white")
    doc.add(_text(family, **style))
    return doc


def test_png_draws_the_ligature_glyphs(family):
    plain = _document(family).rasterize()
    joined = _document(family, font_variant_ligatures="normal").rasterize()
    assert plain.shape == joined.shape and not np.array_equal(plain, joined)


def test_pdf_draws_the_ligature_glyphs_as_text(family):
    plain = _document(family).export("pdf")
    joined = _document(family, font_variant_ligatures="normal").export("pdf")
    assert isinstance(joined, bytes) and joined != plain and joined.startswith(b"%PDF")


def test_eps_shares_a_ligature_width_among_its_letters(family):
    runs = text_runs(_document(family, font_variant_ligatures="normal"))
    assert runs[0].ligatures == {"liga", "clig", "calt"}
    advances = runs[0].advances
    assert advances[1] == advances[2] == advances[3] and len(advances) == len(SAMPLE)
    assert "xshow" in to_eps(_document(family, font_variant_ligatures="normal"))
    assert text_runs(_document(family))[0].ligatures == frozenset()


@pytest.mark.parametrize(("features", "expected"), [
    (frozenset(), None), (frozenset({"liga", "clig", "calt"}), "standardContextual"),
    (frozenset({"dlig"}), "discretional"), (frozenset({"liga", "calt", "hlig", "dlig"}), "all"),
])
def test_word_names_the_ligature_kinds(features, expected):
    assert word_ligatures(features) == expected


@pytest.mark.parametrize(("value", "written", "read"), [
    ("normal", "standardContextual", "normal"),
    (["common-ligatures", "no-contextual", "discretionary-ligatures"], "standardDiscretional",
     "common-ligatures no-contextual no-historical-ligatures discretionary-ligatures"),
    (None, None, None),
])
def test_word_writes_and_reads_ligatures(value, written, read):
    pytest.importorskip("docx")
    doc = svg.Document(300, 60)
    doc.add(svg.Text("office", x=10, y=40, font_size=30, font_variant_ligatures=value))
    data = doc.export("docx")
    assert isinstance(data, bytes)
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        body = ElementTree.fromstring(package.read("word/document.xml"))
    w14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"
    assert [node.get(f"{w14}val") for node in body.iter(f"{w14}ligatures")] == ([written] if written else [])
    back = svg.formats.reader("docx").read(data)
    assert isinstance(back, svg.Document)
    spans = [node for node in back.root.iter() if node.tag == "tspan"]
    found = {str(span.computed("font-variant-ligatures", "")) for span in spans}
    assert found == {read or ""}


def test_unknown_keywords_are_refused_when_set():
    with pytest.raises(ValueError, match="font-variant-ligatures"):
        svg.Text("fi", font_variant_ligatures="ligatures")  # type: ignore[arg-type]
