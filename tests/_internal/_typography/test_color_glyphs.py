"""Color glyphs as shapes: COLRv0 and COLRv1 layers, OpenType SVG and bitmap glyphs, read from fonts built here."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._typography import _color_tables
from svgwriter.formats.export._exchange import export
from svgwriter.ops._text import _color_glyphs
from svgwriter.ops._text._colr import _focal_form, _linear_ends, _sampled

from . import _color_fonts as fonts

pytest.importorskip("fontTools")

SIZE = 100.0
SCALE = SIZE / fonts.UNITS


@pytest.fixture(scope="module")
def v1() -> svg.Typeface:
    return fonts.typeface(fonts.colrv1())


@pytest.fixture(scope="module")
def v0() -> svg.Typeface:
    return fonts.typeface(fonts.colrv0())


def _layers(char: str, font: svg.Typeface) -> svg.Group:
    return svg.fonts.emoji(char, size=SIZE, font=font)


def _fill(element: svg.Element) -> Any:
    paint = element.get("fill")
    assert paint is not None
    return paint


def _number(value: Any) -> float:
    assert value is not None
    return float(value)


def _box(element: svg.elements.Element) -> tuple[float, ...]:
    box = element.bbox
    assert box is not None
    return tuple(round(value, 3) for value in (box.x, box.y, box.width, box.height))


def test_colrv1_layers_are_paths_with_palette_colors_and_gradients(v1: svg.Typeface) -> None:
    square, inner = _layers("A", v1)
    assert square.get("fill") == "#ff0000"
    gradient = _fill(inner).element
    assert gradient.tag == "linearGradient"
    assert [str(stop.get("stop-color")) for stop in gradient] == ["#0000ff", "#008000"]
    assert _box(inner)[2:] == (40.0, 40.0)


def test_linear_gradient_maps_font_units_into_the_glyph_frame(v1: svg.Typeface) -> None:
    inner = _layers("A", v1)[1]
    gradient = _fill(inner).element
    start = gradient.matrix.map(_number(gradient.get("x1")), _number(gradient.get("y1")))
    end = gradient.matrix.map(_number(gradient.get("x2")), _number(gradient.get("y2")))
    assert (round(start.x, 6), round(start.y, 6)) == (20.0, 0.0)
    assert (round(end.x, 6), round(end.y, 6)) == (60.0, 0.0)
    assert gradient.get("gradientUnits") == "userSpaceOnUse"


def test_radial_gradient_keeps_its_circle(v1: svg.Typeface) -> None:
    gradient = _fill(_layers("B", v1)[0]).element
    assert gradient.tag == "radialGradient"
    assert [_number(gradient.get(name)) for name in ("cx", "cy", "r", "fx", "fy")] == [400, 400, 400, 400, 400]
    assert [str(stop.get("stop-color")) for stop in gradient] == ["#ffffff", "#ff0000"]


def test_sweep_gradient_becomes_wedges_inside_the_glyph(v1: svg.Typeface) -> None:
    wedges = _layers("C", v1)[0]
    assert isinstance(wedges, svg.Group) and len(wedges) == 90
    paths = [wedge for wedge in wedges if isinstance(wedge, svg.Path)]
    assert len(paths) == 90
    first, middle = (svg.Color.from_string(str(paths[index].get("fill"))) for index in (0, 45))
    assert first.r > 0.9 > first.b and middle.b > 0.9 > middle.r
    whole = svg.ops.union(*paths)
    assert _box(svg.Path(whole)) == (0.0, -80.0, 80.0, 80.0)


def test_composite_src_in_cuts_the_source_to_the_backdrop(v1: svg.Typeface) -> None:
    [blue] = _layers("D", v1)
    assert blue.get("fill") == "#0000ff"
    assert _box(blue) == (40.0, -40.0, 40.0, 40.0)


def test_colr_glyph_reuse_and_translate(v1: svg.Typeface) -> None:
    moved = _layers("E", v1)
    assert [_box(layer)[:2] for layer in moved] == [(10.0, -80.0), (30.0, -60.0)]


def test_scale_transform_applies_to_the_glyph(v1: svg.Typeface) -> None:
    [green] = _layers("G", v1)
    assert _box(green) == (0.0, -40.0, 40.0, 40.0)


def test_foreground_layers_follow_the_color(v1: svg.Typeface) -> None:
    plain = _layers("F", v1)
    assert plain[0].get("fill") == "currentColor"
    tinted = svg.fonts.emoji("F", size=SIZE, font=v1, color="teal")
    assert tinted.get("color") == "teal"
    assert tinted.rasterize()[20, 20, :3].tolist() == pytest.approx([0.0, 128 / 255, 128 / 255], abs=0.01)


def test_colrv0_layers(v0: svg.Typeface) -> None:
    square, inner = _layers("A", v0)
    assert (square.get("fill"), inner.get("fill")) == ("#ff0000", "#0000ff")
    assert _box(inner)[2:] == (40.0, 40.0)


def test_layers_draw_what_the_font_draws(v1: svg.Typeface) -> None:
    native = svg.Document(220, 100)
    native.text("AB", x=0, y=90, font_size=SIZE, font_family=v1)
    shapes = svg.Document(220, 100)
    shapes.add(svg.fonts.emoji("AB", size=SIZE, font=v1)).place(native.root[0].bbox.top_left, at="top_left")
    difference = np.abs(native.rasterize()[..., :3] - shapes.rasterize()[..., :3])
    assert difference.mean() < 0.01


def test_colr_faces_draw_through_one_font_manager_on_every_platform(v1: svg.Typeface, v0: svg.Typeface) -> None:
    from svgwriter._internal._typography._emoji import drawing_font
    from svgwriter._internal._typography._fonts import font_for

    plain = font_for("A", "DejaVu Sans", SIZE)
    assert drawing_font(plain) is plain
    for face in (v1, v0):
        font = font_for("A", face.name, SIZE)
        drawn = drawing_font(font)
        assert drawn is not font and drawn.getTypeface().uniqueID() != font.getTypeface().uniqueID()
        assert drawn.getTypeface().getFamilyName() == font.getTypeface().getFamilyName()
        assert drawn.getSize() == font.getSize()
        assert drawing_font(font).getTypeface().uniqueID() == drawn.getTypeface().uniqueID()


def test_ot_svg_glyph_keeps_its_document_but_not_other_glyphs() -> None:
    face = fonts.typeface(fonts.ot_svg())
    [drawing] = _layers("A", face)
    assert [child.tag for child in drawing] == ["defs", "rect"]
    assert drawing.matrix.a == pytest.approx(SCALE)
    pixels = svg.Document(100, 100)
    pixels.add(svg.fonts.emoji("A", size=SIZE, font=face))
    left, right = pixels.rasterize()[50, 5, :3], pixels.rasterize()[50, 75, :3]
    assert left[0] > 0.8 > left[2] and right[2] > 0.8 > right[0]


def test_sbix_glyph_is_an_image_on_the_baseline() -> None:
    face = fonts.typeface(fonts.sbix())
    group = svg.Text("A", x=0, y=0, font_size=SIZE, font_family=face).glyphs()
    [image] = group[0]
    assert image.tag == "image"
    assert (image.x, image.y, image.width, image.height) == pytest.approx((10.0, -64.0, 64.0, 64.0))


def test_text_conversions_keep_the_silhouette(v1: svg.Typeface) -> None:
    text = svg.Text("A", x=0, y=100, font_size=SIZE, font_family=v1)
    assert _box(text.to_path()) == (0.0, 20.0, 80.0, 80.0)
    assert _box(svg.Path(svg.ops.text_outline("A", font_family=v1.name, font_size=SIZE))) == (0.0, -80.0, 80.0, 80.0)
    assert _box(text) == (0.0, 20.0, 80.0, 80.0)
    assert _box(text[0].to_path()) == (0.0, 20.0, 80.0, 80.0)
    cut = svg.ops.difference(text, svg.rect(0, 0, 40, 200))
    assert _box(svg.Path(cut)) == (40.0, 20.0, 40.0, 80.0)


def test_bitmap_glyphs_have_no_silhouette_but_measure() -> None:
    face = fonts.typeface(fonts.sbix())
    text = svg.Text("A", x=0, y=100, font_size=SIZE, font_family=face)
    assert len(text.local_outline()) == 0
    assert text.bbox is not None


def test_glyphs_give_each_emoji_its_layers_in_the_run_style(v1: svg.Typeface) -> None:
    text = svg.Text("AA", x=0, y=100, font_size=SIZE, font_family=v1, fill="navy", fill_opacity=0.5)
    first, second = text.glyphs()
    assert (first.get("color"), _number(first.get("opacity"))) == ("navy", 0.5)
    assert len(first) == 2
    assert _box(second)[0] == pytest.approx(_box(first)[0] + 100)


def test_outline_formats_draw_layers(v1: svg.Typeface, recwarn: pytest.WarningsRecorder) -> None:
    doc = svg.Document(200, 120)
    doc.text("A", x=10, y=100, font_size=SIZE, font_family=v1, fill="teal")
    hpgl = export(doc, "hpgl")
    assert isinstance(hpgl, str)
    assert hpgl.count("PD") >= 2
    assert not [warning for warning in recwarn if "emoji" in str(warning.message)]


def test_without_fonttools_outlines_lose_emoji_with_a_warning(v1: svg.Typeface,
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_color_glyphs, "_OUTLINES", type(_color_glyphs._OUTLINES)())
    monkeypatch.setattr(_color_tables, "_WARNED", set())

    def missing(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "fontTools":
            raise ImportError(name)
        return original(name, *args, **kwargs)

    import builtins

    original = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", missing)
    with pytest.warns(UserWarning, match="needs fontTools"):
        data = svg.Text("A", x=0, y=100, font_size=SIZE, font_family=v1).local_outline()
    assert len(data) == 0


def test_linear_ends_project_onto_the_normal() -> None:
    class Paint:
        x0, y0, x1, y1, x2, y2 = 0, 0, 10, 10, 0, 10

    assert _linear_ends(Paint()) == ((0, 0), (10.0, 0.0))


def test_focal_form_meets_where_the_circles_shrink_to_a_point() -> None:
    focus, center, radius, offsets = _focal_form([((0.0, 0.0), 10.0), ((0.0, 0.0), 20.0)], [0.0, 1.0])
    assert (focus, center, radius) == ((0.0, 0.0), (0.0, 0.0), 20.0)
    assert offsets == [0.5, 1.0]


def test_sampled_color_line_interpolates() -> None:
    color, alpha = _sampled([(0.0, "#ff0000", 1.0), (1.0, "#0000ff", 0.0)], 0.5)
    assert (color, alpha) == ("#800080", 0.5)
