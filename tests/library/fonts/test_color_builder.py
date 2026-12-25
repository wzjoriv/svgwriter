"""FontBuilder color glyphs: colored drawings become COLR layers that text draws and emoji() reads back."""

from __future__ import annotations

import io
from typing import TYPE_CHECKING, Any

import pytest

import vecscript as vs

ttLib = pytest.importorskip("fontTools.ttLib")

if TYPE_CHECKING:
    from fontTools.ttLib import TTFont

RED, BLUE = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)


def _flag() -> vs.Group:
    field = vs.rect(0, -700, 600, 700, fill="red")
    dot = vs.circle(0, 0, 200, fill="blue").place(field.center, at="center")
    return vs.group(field, dot)


def _gradient() -> vs.Group:
    sky = vs.LinearGradient(vs.Stop(0, "yellow"), vs.Stop(1, "green"))
    glow = vs.RadialGradient(vs.Stop(0, "white"), vs.Stop(1, "purple"))
    field = vs.rect(0, -700, 600, 700, fill=sky)
    return vs.group(field, vs.ellipse(0, 0, 250, 150, fill=glow).place(field.center, at="center"))


def _builder() -> vs.FontBuilder:
    fb = vs.FontBuilder(family="Test Colors")
    fb.glyph("a", _flag())
    fb.glyph("b", _gradient())
    fb.glyph("c", vs.rect(0, -700, 600, 700, fill="red"))
    return fb


def _font(fb: vs.FontBuilder, file_format: str = "otf") -> TTFont:
    return ttLib.TTFont(io.BytesIO(fb.to_bytes(file_format)))


def _fill(element: vs.Element) -> Any:
    paint = element.get("fill")
    assert paint is not None
    return paint


def _rgb(pixels: object, row: int, column: int) -> tuple[float, ...]:
    return tuple(round(float(value), 2) for value in pixels[row, column, :3])  # type: ignore[index]


@pytest.mark.parametrize("file_format", ["otf", "ttf"])
def test_colored_drawings_become_colr_glyphs(file_format: str) -> None:
    font = _font(_builder(), file_format)
    colr = font["COLR"]
    assert colr.version == 1
    records = {record.BaseGlyph for record in colr.table.BaseGlyphList.BaseGlyphPaintRecord}
    assert records == {"a", "b"}
    assert {"a.layer0", "a.layer1", "b.layer0", "b.layer1"} <= set(font.getGlyphOrder())
    palette = [(c.red, c.green, c.blue) for c in font["CPAL"].palettes[0]]
    assert (255, 0, 0) in palette and (0, 0, 255) in palette


def test_solid_colors_only_make_colr_version_0() -> None:
    fb = vs.FontBuilder(family="Test Solid")
    fb.glyph("a", _flag())
    font = _font(fb)
    assert font["COLR"].version == 0
    assert [(layer.name, layer.colorID) for layer in font["COLR"].ColorLayers["a"]] == [("a.layer0", 0),
                                                                                         ("a.layer1", 1)]


def test_color_keyword_decides() -> None:
    fb = vs.FontBuilder(family="Test Choice")
    fb.glyph("a", _flag(), color=False)
    fb.glyph("c", vs.rect(0, -700, 600, 700, fill="red"), color=True)
    font = _font(fb)
    assert font["COLR"].version == 0 and list(font["COLR"].ColorLayers) == ["c"]
    plain = vs.FontBuilder(family="Test Plain")
    plain.glyph("c", vs.rect(0, -700, 600, 700, fill="red"))
    assert "COLR" not in _font(plain)


def test_text_draws_the_colors() -> None:
    face = _builder().typeface()
    doc = vs.Document(200, 100)
    doc.text("ab", x=0, y=80, font_size=100, font_family=face)
    pixels = doc.rasterize()
    assert _rgb(pixels, 15, 5) == RED
    assert _rgb(pixels, 45, 30) == BLUE
    left, right = _rgb(pixels, 15, 62), _rgb(pixels, 15, 108)
    assert left[0] > 0.9 > left[2] and right[1] > 2 * right[0] and right[2] < 0.1


def test_emoji_reads_the_layers_back() -> None:
    face = _builder().typeface()
    flag = vs.fonts.emoji("a", size=100, font=face)
    assert [layer.get("fill") for layer in flag] == ["#ff0000", "#0000ff"]
    field, dot = (layer.bbox for layer in flag)
    assert (round(field.width), round(field.height)) == (60, 70)
    assert dot.center.x == pytest.approx(field.center.x, abs=0.5)
    shaded = vs.fonts.emoji("b", size=100, font=face)
    assert [str(_fill(layer).element.tag) for layer in shaded] == ["linearGradient", "radialGradient"]
    plain = vs.fonts.emoji("c", size=100, font=face)
    assert plain[0].get("fill") == "currentColor"


def test_layers_look_like_the_font() -> None:
    import numpy as np

    face = _builder().typeface()
    native = vs.Document(200, 100)
    text = native.text("ab", x=0, y=80, font_size=100, font_family=face)
    shapes = vs.Document(200, 100)
    assert not text.bbox.empty
    shapes.add(vs.fonts.emoji("ab", size=100, font=face)).place(text.bbox.top_left, at="top_left")
    assert np.abs(native.rasterize()[..., :3] - shapes.rasterize()[..., :3]).mean() < 0.01


def test_strokes_and_opacity_become_layers() -> None:
    fb = vs.FontBuilder(family="Test Strokes")
    ring = vs.circle(300, -300, 250, fill="yellow", stroke="black", stroke_width=40, fill_opacity=0.5)
    fb.glyph("o", ring)
    layers = vs.fonts.emoji("o", size=100, font=fb.typeface())
    assert [layer.get("fill") for layer in layers] == ["#ffff00", "#000000"]
    assert float(str(layers[0].get("fill-opacity"))) == pytest.approx(0.5, abs=0.01)


TIGER = "\U0001f42f"


@pytest.mark.parametrize("families", [["sans-serif", "Test Colors"], "sans-serif, 'Test Colors'",
                                      "Arial, 'Test Colors', serif"])
def test_a_later_family_of_the_list_draws_the_characters_the_first_lacks(families: str | list[str]) -> None:
    fb = _builder()
    fb.glyph(TIGER, _flag())
    face = fb.typeface()
    doc = vs.Document(220, 100)
    text = doc.text(f"x{TIGER}", x=0, y=80, font_size=100, font_family=families)
    assert "Test Colors" in str(text.get("font-family"))
    text_box, x_box = text.bbox, vs.text("x", font_size=100, font_family="sans-serif").bbox
    assert not text_box.empty and not x_box.empty
    left = text_box.x + 0.5 * x_box.width
    reds = (doc.rasterize()[..., :3] == RED).all(axis=-1)
    assert reds[:, int(left) + 5:].any(), face.name


def test_a_list_of_families_and_typefaces_is_one_css_value() -> None:
    face = _builder().typeface()
    text = vs.text("a", font_family=["Segoe UI", face, "Noto Sans 3", "sans-serif"])
    assert text.get("font-family") == "Segoe UI, Test Colors, 'Noto Sans 3', sans-serif"
    assert not text.bbox.empty


def test_the_cheatsheet_shows_color_glyphs_in_their_colors() -> None:
    sheet = _builder().cheatsheet(columns=3)
    pixels = sheet.rasterize()[..., :3]
    width = pixels.shape[1] // 3
    flag, gradient, plain = (pixels[:, index * width:(index + 1) * width] for index in range(3))
    assert (flag == RED).all(axis=-1).any() and (flag == BLUE).all(axis=-1).any()
    greenish = (gradient[..., 1] > 0.4) & (gradient[..., 0] < 0.3) & (gradient[..., 2] < 0.3)
    assert greenish.any()
    assert not (plain == RED).all(axis=-1).any() and (plain == (0.0, 0.0, 0.0)).all(axis=-1).any()
