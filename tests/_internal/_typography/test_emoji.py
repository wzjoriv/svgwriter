"""Emoji: one glyph per cluster, in color where the format allows, never blank without saying so."""

from __future__ import annotations

import io
import re
import zipfile
from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._constants import EMOJI_PROBE
from svgwriter._internal._render._rendering import renderable_copy
from svgwriter._internal._typography import _color_tables, _emoji
from svgwriter._internal._typography._fonts import color_font, font_for
from svgwriter.formats.export._exchange import export

ZWJ, VS16 = chr(0x200D), chr(0xFE0F)
SKIN = "\U0001f44d\U0001f3fd"
FAMILY = ZWJ.join([chr(0x1F468), chr(0x1F469), chr(0x1F467)])
KEYCAP = "1" + VS16 + chr(0x20E3)
HEART = chr(0x2764) + VS16
SMILE = "\U0001f600"
EMOJI = [SMILE, SKIN, FAMILY, KEYCAP, HEART]
LINE = "hi " + " ".join(EMOJI)
PLAIN = "Hello, wörld ✓"

_PROBE = font_for(EMOJI_PROBE, "sans-serif", 16)

pytestmark = pytest.mark.skipif(
    not color_font(_PROBE.getTypeface()),
    reason="no color emoji font installed (Segoe UI Emoji, Apple Color Emoji or fonts-noto-color-emoji)")

vector_emoji = pytest.mark.skipif(
    not color_font(_PROBE.getTypeface())
    or not _color_tables.drawn_as_shapes(_PROBE.getTypeface(), _PROBE.textToGlyphs(EMOJI_PROBE)),
    reason="the installed emoji font has no vector layers (Apple Color Emoji on macOS is an sbix bitmap font) "
           "or fontTools is missing; the tests that force bitmap glyphs check that path on every platform")


def _bytes(data: bytes | str) -> bytes:
    assert isinstance(data, bytes)
    return data


def _text(data: bytes | str) -> str:
    assert isinstance(data, str)
    return data


def _doc(text: str = LINE, **attributes: Any) -> svg.Document:
    doc = svg.Document(400, 60)
    doc.text(text, x=10, y=40, font_size=28, **attributes)
    return doc


def _chroma(pixels: np.ndarray) -> float:
    """Largest spread between color channels over the pixels that are drawn."""
    drawn = pixels[pixels[..., 3] > 0.5]
    return float((drawn[:, :3].max(axis=1) - drawn[:, :3].min(axis=1)).max()) if len(drawn) else 0.0


def _color_boxes(text: str) -> list[object]:
    return [box for box in svg.Text(text, x=0, y=20, font_size=20).glyph_boxes() if box.color is not None]


def test_each_emoji_is_one_cluster() -> None:
    boxes = _color_boxes(LINE)
    assert [box.color.text for box in boxes] == EMOJI
    assert len(boxes[EMOJI.index(SKIN)].color.glyphs) == 1
    assert len(boxes[EMOJI.index(KEYCAP)].color.glyphs) == 1


def test_emoji_have_no_outline_and_plain_text_no_color() -> None:
    assert not any(len(box.outline) for box in svg.Text(SKIN, x=0, y=20).glyph_boxes())
    assert _color_boxes(PLAIN) == []


def test_png_draws_emoji_in_color() -> None:
    pixels = _doc(SMILE).rasterize()
    assert _chroma(pixels) > 0.5


def test_png_keeps_transform_opacity_and_clip() -> None:
    doc = svg.Document(200, 100)
    text = doc.text(SMILE, x=100, y=60, font_size=40, opacity=0.5)
    text.matrix = svg.Matrix.translate(-80, 0)
    alpha = doc.rasterize()[..., 3]
    assert alpha[:, :60].max() == pytest.approx(0.5, abs=0.02)
    assert alpha[:, 80:].max() == 0
    doc.add(svg.Defs(svg.ClipPath(svg.Rect(150, 0, 50, 100), id="right")))
    text.attributes["clip-path"] = "url(#right)"
    assert doc.rasterize()[..., 3].max() == 0


def test_plain_text_pixels_unchanged_by_emoji_beside_it() -> None:
    both = svg.Document(400, 100)
    both.text(PLAIN, x=10, y=30, font_size=20)
    both.text(SMILE, x=10, y=80, font_size=20)
    alone = svg.Document(400, 100)
    alone.text(PLAIN, x=10, y=30, font_size=20)
    assert np.array_equal(both.rasterize()[:50], alone.rasterize()[:50])


def test_plain_text_render_tree_has_no_color_layer() -> None:
    doc = _doc(PLAIN)
    copy = renderable_copy(doc.root, color_glyphs=True)
    assert not any(element.tag == "text" for element in copy.iter())


def test_pdf_draws_one_glyph_run_per_emoji(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[int]] = []
    original = _emoji.draw_glyphs

    def spy(canvas, font, glyphs, offsets, place, paint):  # type: ignore[no-untyped-def]
        calls.append(list(glyphs))
        original(canvas, font, glyphs, offsets, place, paint)

    monkeypatch.setattr(_emoji, "draw_glyphs", spy)
    assert _bytes(export(_doc(SKIN), "pdf")).startswith(b"%PDF")
    assert sorted(len(call) for call in calls) == [1, 2]


def test_eps_places_masked_images() -> None:
    eps = export(_doc(), "eps").decode("ascii")
    assert eps.count("/ImageType 3") == len(EMOJI)
    assert "%%LanguageLevel: 3" in eps


def _no_fonttools(**_: object) -> bool:
    return False


def _bitmap_kind(typeface: object, glyph: int) -> str:
    return "bitmap"


@pytest.mark.filterwarnings("ignore::svgwriter.errors.ExportLossWarning")
def test_tikz_draws_every_emoji_and_keeps_text() -> None:
    tikz = _text(export(_doc(), "tikz"))
    plain = _text(export(_doc("hi"), "tikz"))
    assert tikz.count("\\path[") > plain.count("\\path[") + len(EMOJI)
    assert "{hi}" in tikz and SMILE not in tikz


@pytest.mark.filterwarnings("ignore::svgwriter.errors.ExportLossWarning")
def test_tikz_outlines_text_beside_emoji_that_latex_cannot_set() -> None:
    tikz = _text(export(_doc("日本 " + SMILE), "tikz"))
    assert "\\node" not in tikz and tikz.count("\\path[") > len(EMOJI)


@vector_emoji
@pytest.mark.filterwarnings("ignore::svgwriter.errors.ExportLossWarning")
def test_tikz_shades_the_gradient_layers_of_vector_emoji() -> None:
    assert "shading" in _text(export(_doc(), "tikz"))


def test_tikz_draws_cells_without_fonttools(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_color_tables, "has_layers", _no_fonttools)
    tikz = _text(export(_doc(SMILE), "tikz"))
    assert tikz.count("\\path[") > 20 and "shading" not in tikz


def test_tikz_draws_cells_for_bitmap_emoji(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_color_tables, "glyph_kind", _bitmap_kind)
    tikz = _text(export(_doc(SMILE), "tikz"))
    assert tikz.count("\\path[") > 20 and "shading" not in tikz


@vector_emoji
@pytest.mark.parametrize("name", ["dxf", "hpgl"])
def test_outline_formats_draw_emoji_layers(name: str, recwarn: pytest.WarningsRecorder) -> None:
    drawn, plain = export(_doc(SMILE), name), export(_doc("hi"), name)
    assert len(drawn) > 3 * len(plain)
    assert not [w for w in recwarn if "emoji" in str(w.message)]


@pytest.mark.parametrize("name", ["dxf", "hpgl"])
def test_outline_formats_warn_without_fonttools(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_color_tables, "has_layers", _no_fonttools)
    with pytest.warns(UserWarning, match="color emoji dropped .*needs fontTools"):
        export(_doc(), name)


@pytest.mark.parametrize("name", ["dxf", "hpgl"])
def test_outline_formats_drop_bitmap_emoji_saying_why(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    family = re.escape(str(_PROBE.getTypeface().getFamilyName()))
    plain = export(_doc(" "), name)
    monkeypatch.setattr(_color_tables, "glyph_kind", _bitmap_kind)
    with pytest.warns(UserWarning, match=f"color emoji dropped .*bitmaps.*emoji_font.*: {family}") as caught:
        drawn = export(_doc(SMILE), name)
    assert drawn == plain
    assert not [w for w in caught if "element skipped" in str(w.message)]


def test_outline_formats_silent_without_emoji(recwarn: pytest.WarningsRecorder) -> None:
    export(_doc(PLAIN), "dxf")
    assert not [w for w in recwarn if "emoji" in str(w.message)]


def test_pptx_and_svg_keep_emoji_as_text() -> None:
    pptx = zipfile.ZipFile(io.BytesIO(_bytes(export(_doc(), "pptx"))))
    slides = "".join(pptx.read(name).decode("utf-8") for name in pptx.namelist() if name.startswith("ppt/slides/"))
    assert SKIN in slides and FAMILY in slides
    assert SKIN in _text(export(_doc(), "svg"))


def test_emoji_images_sit_on_the_baseline() -> None:
    images = _emoji.color_glyph_images(_doc(SMILE))
    assert len(images) == 1
    pixels, matrix = images[0]
    rows, columns = pixels.rgba().shape[:2]
    top, bottom = matrix.map(0, 0).y, matrix.map(columns, rows).y
    assert top < 40 < bottom + 10
