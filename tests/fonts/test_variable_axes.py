"""Variable fonts: instance caches, text measurement caches and ``font-variation-settings``."""

from __future__ import annotations

import io

import pytest
import skia

import svgwriter as svg
from svgwriter._internal._typography import _font_match, _fonts
from svgwriter._internal._typography._settled import settled_text
from svgwriter._internal._typography._variations import font_axes, variation_css, variation_settings
from svgwriter.ops.text import glyph_shape

EM = 1000
BAR = 400
"""Width of the test glyph's box at the default position; ``wght`` and ``GRAD`` widen it."""
ROUNDING = 0.05
"""Absolute tolerance in user units: skia on Linux and macOS quantizes advances to 1/1024 of a unit.

Every axis effect tested moves widths by 15 units or more, so it stays far above this."""


def _near(expected: object) -> object:
    return pytest.approx(expected, abs=ROUNDING)


def _flex(family: str = "SvgwAxes", grow: int = 300) -> bytes:
    """A variable font whose 'A' is a box that widens (advance included) with ``wght`` and a custom ``GRAD``."""
    builder = pytest.importorskip("fontTools.fontBuilder")
    pens = pytest.importorskip("fontTools.pens.ttGlyphPen")
    variations = pytest.importorskip("fontTools.ttLib.tables.TupleVariation")
    fb = builder.FontBuilder(EM, isTTF=True)
    fb.setupGlyphOrder([".notdef", "A"])
    fb.setupCharacterMap({ord("A"): "A"})
    pen = pens.TTGlyphPen(None)
    for point in ((0, 0), (0, 700), (BAR, 700), (BAR, 0)):
        (pen.lineTo if point != (0, 0) else pen.moveTo)(point)
    pen.closePath()
    fb.setupGlyf({".notdef": pens.TTGlyphPen(None).glyph(), "A": pen.glyph()})
    fb.setupHorizontalMetrics({".notdef": (500, 0), "A": (BAR + 100, 0)})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": family, "styleName": "Regular"})
    fb.setupOS2(usWeightClass=400, sxHeight=500, sCapHeight=700)
    fb.setupPost()
    fb.setupFvar([("wght", 100, 400, 900, "Weight"), ("GRAD", 0, 0, 100, "Grade"), ("opsz", 8, 14, 72, "Optical")],
                 [])
    # points: 4 outline points then the 4 phantom points (left, right = advance, top, bottom)
    widen = [(0, 0), (0, 0), (grow, 0), (grow, 0), (0, 0), (grow, 0), (0, 0), (0, 0)]
    fb.setupGvar({"A": [variations.TupleVariation({"wght": (0, 1.0, 1.0)}, widen),
                        variations.TupleVariation({"GRAD": (0, 1.0, 1.0)}, widen)]})
    buffer = io.BytesIO()
    fb.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def flex():
    """The family name of the registered test font."""
    svg.registry.font(_flex(), replace=True)
    return "SvgwAxes"


@pytest.fixture
def instance_cache(tmp_path, monkeypatch):
    """An empty on-disk instance cache in a temporary folder, with the in-memory cache cleared."""
    monkeypatch.setattr(_font_match, "instance_folder", lambda: tmp_path / "instances")
    monkeypatch.setattr(_font_match, "_STATIC", {})
    yield tmp_path / "instances"
    _forget_fonts()


def _forget_fonts() -> None:
    """Drop cached fonts, which may hold instances from a replaced instance cache."""
    _fonts.resolve_font.cache_clear()
    _fonts.font_for.cache_clear()
    glyph_shape.cache_clear()


def _width(family: str, **style: object) -> float:
    return svg.Text("A", x=0, y=50, font_family=family, font_size=100, **style).local_bbox().width


# --- font-variation-settings values ----------------------------------------------------------------------


def test_settings_parse_css_and_mappings_alike():
    assert variation_settings('"wght" 650, "GRAD" 50') == variation_settings({"GRAD": 50, "wght": 650})
    assert variation_settings('"wght" 300, "wght" 500') == (("wght", 500.0),)
    assert variation_settings("normal") == variation_settings("wght 300") == ()
    assert variation_css({"wght": 650, "GRAD": 50}) == '"GRAD" 50, "wght" 650'
    with pytest.raises(ValueError, match="four"):
        variation_settings({"weight": 1})


def test_optical_sizing_follows_the_size_unless_opsz_is_set():
    assert font_axes(None, "auto", 11) == (("opsz", 11.0),)
    assert font_axes({"opsz": 30}, "auto", 11) == (("opsz", 30.0),)
    assert font_axes(None, "none", 11) == ()


def test_attributes_live_in_the_inline_style_and_inherit():
    group = svg.Group(font_variation_settings={"wght": 700}, font_optical_sizing="none")
    text = group.append(svg.Text("A"))
    assert group.get("font_variation_settings") == '"wght" 700'
    assert "font-variation-settings:" in group.to_string() and "font-optical-sizing:none" in group.to_string()
    assert text.computed("font-variation-settings") == '"wght" 700'
    assert "font-variation-settings" not in group.attributes


# --- axis effects on layout, measurement and output ------------------------------------------------------


def test_axes_change_measured_width(flex):
    base = _width(flex)
    assert base == _near(BAR / 10)
    assert _width(flex, font_variation_settings={"wght": 900}) == _near((BAR + 300) / 10)
    assert _width(flex, font_variation_settings={"GRAD": 100}) == _near((BAR + 300) / 10)
    assert _width(flex, font_variation_settings={"GRAD": 50}) == _near((BAR + 150) / 10)
    assert _width(flex, font_weight=900) == _near((BAR + 300) / 10)
    assert _width(flex, font_weight=900, font_variation_settings={"wght": 400}) == _near(base)


def test_axes_reach_advances_tspans_and_text_width(flex):
    text = svg.Text("AA", x=0, y=50, font_family=flex, font_size=100)
    text[1:].wrap(font_variation_settings={"GRAD": 100})
    boxes = text.layout()
    assert boxes[1].x == _near((BAR + 100) / 10)
    assert text.local_bbox().width == _near((BAR + 100 + BAR + 300) / 10)
    wide = svg.ops.text_width("A", flex, 100, font_variation_settings={"GRAD": 100})
    assert wide == _near((BAR + 400) / 10)


def test_css_rules_set_axes(flex):
    doc = svg.Document(200, 100)
    doc.root.append(svg.StyleElement(".heavy { font-variation-settings: 'wght' 900 }"))
    text = doc.text("A", x=0, y=50, font_family=flex, font_size=100, class_="heavy")
    assert text.local_bbox().width == _near((BAR + 300) / 10)


def test_typeface_faces_take_axes(flex):
    typeface = svg.Typeface.from_files(_flex("SvgwFaceAxes"))
    face = typeface.face(axes={"GRAD": 100})
    assert face.variation == {"GRAD": 100.0}
    assert face.measure("A", 100) == _near((BAR + 400) / 10)
    assert typeface.measure("A", 100, axes={"GRAD": 100}) == _near(face.measure("A", 100))
    assert typeface.face(axes={"GRAD": 500}).variation == {"GRAD": 100.0}
    with pytest.raises(ValueError, match="CASL"):
        typeface.face(axes={"CASL": 1})


def test_png_and_pdf_draw_the_axes(flex, instance_cache):
    pytest.importorskip("fontTools.varLib.instancer")

    def ink(settings: object, fmt: str) -> bytes:
        doc = svg.Document(120, 100)
        doc.text("A", x=0, y=80, font_family=flex, font_size=100, font_variation_settings=settings)
        return svg.export.export(doc, fmt)

    assert ink(None, "png") != ink({"GRAD": 100}, "png")
    assert ink(None, "pdf") != ink({"GRAD": 100}, "pdf")
    assert list(instance_cache.glob("*.ttf"))


def test_svg_output_without_the_new_properties_is_unchanged(flex):
    doc = svg.Document(120, 100)
    doc.text("A", x=0, y=80, font_family=flex, font_size=100)
    assert "font-variation-settings" not in doc.to_string()
    assert "font-optical-sizing" not in doc.to_string()


# --- static instance caches ------------------------------------------------------------------------------


def test_instances_are_cached_by_content_and_position(flex, instance_cache, monkeypatch):
    pytest.importorskip("fontTools.varLib.instancer")
    calls = []
    made = _font_match._instanced
    monkeypatch.setattr(_font_match, "_instanced", lambda *args: calls.append(args[1]) or made(*args))
    typeface = svg.ops.text.font_for("A", flex, 20).getTypeface()
    clone = svg.ops.text.font_for("A", flex, 30, 700).getTypeface()
    first = _font_match.static_instance(typeface, {"wght": 700.0})
    assert _font_match.static_instance(clone, {"wght": 700.0}) is first  # clones share the font's digest
    assert len(calls) == 1
    _font_match.static_instance(typeface, {"wght": 600.0})
    assert len(calls) == 2 and len(list(instance_cache.glob("*.ttf"))) == 2
    monkeypatch.setattr(_font_match, "_STATIC", {})
    again = _font_match.static_instance(typeface, {"wght": 700.0})  # a new process: read from disk
    assert len(calls) == 2 and again is not None and not _font_match.variation_axes(again)
    assert again is not first and skia.Font(again, 100).measureText("A") == _near((BAR + 100 + 180) / 10)  # 3/5 of the way to 900


def test_a_changed_font_file_gets_new_instances(instance_cache):
    pytest.importorskip("fontTools.varLib.instancer")
    first = skia.Typeface.MakeFromData(skia.Data.MakeWithCopy(_flex("SvgwChanged", grow=300)))
    second = skia.Typeface.MakeFromData(skia.Data.MakeWithCopy(_flex("SvgwChanged", grow=500)))
    assert _font_match.font_digest(first) != _font_match.font_digest(second)
    wide = _font_match.static_instance(second, {"wght": 900.0})
    narrow = _font_match.static_instance(first, {"wght": 900.0})
    advance = [skia.Font(face, 100).measureText("A") for face in (narrow, wide)]
    assert advance == _near([(BAR + 400) / 10, (BAR + 600) / 10])
    assert len(list(instance_cache.glob("*.ttf"))) == 2


def test_corrupt_or_failed_cache_entries_are_safe(instance_cache, monkeypatch):
    pytest.importorskip("fontTools.varLib.instancer")
    typeface = skia.Typeface.MakeFromData(skia.Data.MakeWithCopy(_flex("SvgwCorrupt")))
    _font_match.static_instance(typeface, {"wght": 500.0})
    (entry,) = instance_cache.glob("*.ttf")
    entry.write_bytes(b"not a font")
    monkeypatch.setattr(_font_match, "_STATIC", {})
    remade = _font_match.static_instance(typeface, {"wght": 500.0})
    assert remade is not None and entry.read_bytes()[:4] != b"not "
    monkeypatch.setattr(_font_match, "_STATIC", {})
    monkeypatch.setattr(_font_match, "_instanced", lambda *args: None)
    assert _font_match.static_instance(typeface, {"wght": 300.0}) is None
    assert any(path.stat().st_size == 0 for path in instance_cache.glob("*.ttf"))  # the failure is remembered


# --- text measurement caches -----------------------------------------------------------------------------


def test_glyph_cache_keys_hold_everything_that_changes_geometry(flex):
    plain = glyph_shape("A", flex, 100)
    assert glyph_shape("A", flex, 100) is plain
    for other in (glyph_shape("A", flex, 100, axes=(("GRAD", 100.0),)), glyph_shape("A", flex, 50),
                  glyph_shape("A", flex, 100, 700)):
        assert other is not plain and other[1] != plain[1]


def test_spacing_and_axes_do_not_share_measurements(flex):
    def measured(**style: object) -> float:
        return svg.Text("AA", x=0, y=50, font_family=flex, font_size=100, **style).local_bbox().width

    base = measured()
    assert measured(letter_spacing=10) == _near(base + 10)
    assert measured(word_spacing=10) == _near(base)
    assert measured(font_variation_settings={"GRAD": 100}) == _near(base + 60)
    assert measured() == _near(base)


def test_settled_text_measures_once_and_forgets_after(flex):
    text = svg.Text("A", x=0, y=50, font_family=flex, font_size=100)
    with settled_text():
        first = text.local_bbox()
        assert text.local_bbox() is first
    text.set("font_variation_settings", {"GRAD": 100})
    assert text.local_bbox().width == _near((BAR + 300) / 10)


def test_glyph_boxes_match_the_placed_outlines(flex):
    text = svg.Text("AA", x=3, y=50, font_family=flex, font_size=100, rotate=[0, 30])
    assert text.local_bbox() == _near(sum((box.placed() for box in text.layout()), svg.PathData()).bbox)
