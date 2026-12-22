from __future__ import annotations

import io
import struct
from collections.abc import Iterator
from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._backend import active
from svgwriter._internal._backend._canvaskit._tables import read_tables, tag_number
from svgwriter._internal._backend._canvaskit._text import NO_FONTS
from svgwriter._internal._presets import FONTS
from svgwriter._internal._typography._bundled import BUNDLED_FAMILY
from tests.conftest import box_font
from tests.library.fonts.test_variable_axes import _flex

FAMILY = "SvgwCanvasKitBox"


@pytest.fixture
def clean_fonts() -> Iterator[None]:
    """No registered fonts, and the ones before restored afterward (which also clears the font caches)."""
    state = FONTS.state()
    FONTS.restore({})
    yield
    FONTS.restore(state)


@pytest.fixture
def no_fonts(clean_fonts: None) -> Iterator[None]:
    """Not even the bundled family registered."""
    builtins = FONTS.builtins
    FONTS.builtins = {}
    FONTS.restore({})
    yield
    FONTS.builtins = builtins
    FONTS.restore({})


@pytest.fixture
def text_backend(backend: str, clean_fonts: None) -> str:
    """Each backend in turn with the box font registered."""
    svg.registry.font(box_font(FAMILY))
    return backend


def _rgba(png: bytes) -> np.ndarray:
    import skia

    image = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(png))
    return image.toarray(colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType) / 255


def _text(text: str = "AAA", **style: Any) -> svg.Text:
    return svg.Text(text, x=3, y=40, font_family=FAMILY, font_size=50, **style)


def _measured(backend: str) -> tuple[object, ...]:
    font = active("measuring").Font(svg.registry.font.get(FAMILY).faces[0].typeface, 50)
    glyphs = font.textToGlyphs("AB")
    metrics = font.getMetrics()
    box = _text().bbox
    assert box is not None
    return (*box, *glyphs, *font.getWidths(glyphs), *(edge for rect in font.getBounds(glyphs) for edge in rect),
            metrics.fAscent, metrics.fDescent)


def test_text_measures_the_same_through_canvaskit(canvaskit, clean_fonts) -> None:
    from svgwriter._internal._backend import select

    select("skia")
    svg.registry.font(box_font(FAMILY))
    expected = _measured("skia")
    FONTS.restore({})
    select("canvaskit")
    svg.registry.font(box_font(FAMILY))
    assert _measured("canvaskit") == pytest.approx(expected, abs=1e-2)


def test_glyphs_cross_to_canvaskit_once(canvaskit, clean_fonts) -> None:
    svg.registry.font(box_font(FAMILY))
    _text().bbox  # noqa: B018
    before = list(canvaskit.calls)
    _text("AAAA").bbox  # noqa: B018
    assert [call for call in canvaskit.calls[len(before):] if call.startswith("glyph")] == []


def test_text_draws_the_same_through_canvaskit(text_backend: str) -> None:
    doc = svg.Document(220, 60)
    doc.add(_text(fill="#2563eb", stroke="black", stroke_width=1))
    pixels = _rgba(doc.export("png"))
    assert pixels[..., 3].max() > 0.9
    assert pixels[30, 20, 2] > 0.5


def test_png_of_text_matches_skia(canvaskit, clean_fonts) -> None:
    from svgwriter._internal._backend import select

    def drawn() -> np.ndarray:
        svg.registry.font(box_font(FAMILY), replace=True)
        doc = svg.Document(220, 60)
        doc.add(_text(transform="rotate(5 50 30)", fill="#16a34a"))
        return _rgba(doc.export("png"))

    ours = drawn()
    FONTS.restore({})
    select("skia")
    assert abs(ours - drawn()).mean() < 1 / 255


def test_canvas_draws_strings_and_blobs(text_backend: str) -> None:
    sk = active("drawing")
    font = sk.Font(svg.registry.font.get(FAMILY).faces[0].typeface, 20)
    surface = sk.Surface(60, 30)
    canvas = surface.getCanvas()
    paint = sk.Paint(AntiAlias=False)
    canvas.drawString("A", 2, 20, font, paint)
    blob = sk.TextBlob.MakeFromRSXform("AA", [sk.RSXform(1, 0, 30, 20), sk.RSXform(0, 1, 50, 5)], font)
    canvas.drawTextBlob(blob, 0, 0, paint)
    builder = sk.TextBlobBuilder()
    builder.allocRunPos(font, font.textToGlyphs("A"), [sk.Point(16, 28)])
    canvas.drawTextBlob(builder.make(), 0, 0, paint)
    alpha = surface.makeImageSnapshot().toarray()[..., 3]
    assert alpha[15, 5] == alpha[15, 33] == 255
    assert sk.TextBlob.MakeFromRSXform("", [], font) is None
    assert builder.make() is None


def test_with_nothing_registered_the_bundled_family_draws_text(canvaskit, clean_fonts) -> None:
    from svgwriter._internal._platform import font_summary
    from svgwriter.model.theme._font_check import family_problem

    box = svg.Text("Hi", x=0, y=10).bbox
    assert box is not None and box.width > 0
    assert box == svg.Text("Hi", x=0, y=10, font_family=BUNDLED_FAMILY).bbox
    summary = font_summary()
    assert summary.families == 1
    assert {name: summary.resolved[name] for name in ("sans-serif", "serif", "monospace")} == dict.fromkeys(
        ("sans-serif", "serif", "monospace"), BUNDLED_FAMILY)
    assert family_problem("sans-serif") is None


def test_without_any_family_text_says_how_to_add_one(canvaskit, no_fonts) -> None:
    from svgwriter._internal._platform import font_summary

    with pytest.raises(LookupError, match="svg.fonts.fetch"):
        svg.Text("Hi", x=0, y=10).bbox  # noqa: B018
    summary = font_summary()
    assert summary.families == 0 and set(summary.resolved.values()) == {""}
    assert "registry.font" in NO_FONTS


def test_font_manager_holds_the_registered_families(canvaskit, clean_fonts) -> None:
    sk = active("font discovery")
    svg.registry.font(box_font(FAMILY))
    svg.registry.font(box_font("SvgwCanvasKitOther"))
    manager = sk.FontMgr.RefDefault()
    assert [manager.getFamilyName(index) for index in range(manager.countFamilies())] == [
        BUNDLED_FAMILY, FAMILY, "SvgwCanvasKitOther"]
    styles = manager.matchFamily(FAMILY)
    assert styles.count() == 1 and styles.getStyle(0)[1] == "Regular"
    assert manager.matchFamilyStyle("missing", sk.FontStyle()) is None
    assert manager.legacyMakeTypeface("missing", sk.FontStyle()).getFamilyName() == BUNDLED_FAMILY
    assert sk.Typeface("serif").getFamilyName() == BUNDLED_FAMILY
    bold = manager.legacyMakeTypeface("serif", sk.FontStyle.Bold())
    assert bold.getFamilyName() == BUNDLED_FAMILY and bold.fontStyle().weight() == 700
    assert manager.matchFamilyStyleCharacter(FAMILY, sk.FontStyle(), [], ord("A")).getFamilyName() == FAMILY
    found = manager.matchFamilyStyleCharacter(FAMILY, sk.FontStyle(), [], ord("Z"))
    assert found is not None and found.getFamilyName() == BUNDLED_FAMILY
    assert manager.matchFamilyStyleCharacter(FAMILY, sk.FontStyle(), [], ord("\u4e00")) is None


def test_typefaces_answer_from_their_tables(canvaskit) -> None:
    sk = active("measuring text")
    typeface = sk.Typeface.MakeFromData(sk.Data.MakeWithCopy(box_font(FAMILY)))
    style = typeface.fontStyle()
    assert (style.weight(), style.width(), style.slant()) == (400, 5, sk.FontStyle.kUpright_Slant)
    assert typeface.getFamilyName() == FAMILY and typeface.getUnitsPerEm() == 1000
    assert tag_number("head") in typeface.getTableTags() and typeface.copyTableData(tag_number("COLR")) is None
    assert typeface.getTableData(tag_number("COLR")) == b"" and typeface.countGlyphs() == 2
    assert typeface.getVariationDesignParameters() == [] and list(typeface.getVariationDesignPosition()) == []
    assert sk.Typeface.MakeFromData(b"not a font") is None
    assert sk.Font(typeface, 10).getPath(99) is None and sk.Font(typeface, 10).getPath(0) is not None


def test_variable_fonts_are_instanced_at_their_position(backend: str, clean_fonts) -> None:
    pytest.importorskip("fontTools")
    svg.registry.font(_flex())
    widths = [svg.ops.text_width("A", font_family="SvgwAxes", font_size=100, font_weight=weight)
              for weight in (400, 900)]
    assert widths[1] > widths[0]


def test_variable_clones_report_their_position(canvaskit) -> None:
    pytest.importorskip("fontTools")
    sk = active("measuring text")
    typeface = sk.Typeface.MakeFromData(_flex())
    (axis, *_) = typeface.getVariationDesignParameters()
    assert (axis.min, getattr(axis, "def"), axis.max, axis.isHidden()) == (100, 400, 900, False)
    position = sk.FontArguments.VariationPosition(sk.FontArguments.VariationPosition.Coordinates(
        [sk.FontArguments.VariationPosition.Coordinate(tag_number("wght"), 700)]))
    arguments = sk.FontArguments()
    arguments.setVariationDesignPosition(position)
    clone = typeface.makeClone(arguments)
    assert clone is typeface.makeClone(arguments) and clone is not typeface
    assert [coordinate.value for coordinate in clone.getVariationDesignPosition()][0] == 700
    assert typeface.makeClone(sk.FontArguments()) is typeface


def test_variable_positions_without_fonttools_say_so(canvaskit, monkeypatch) -> None:
    pytest.importorskip("fontTools")
    sk = active("measuring text")
    typeface = sk.Typeface.MakeFromData(_flex())
    monkeypatch.setitem(__import__("sys").modules, "fontTools", None)
    arguments = sk.FontArguments()
    arguments.setVariationDesignPosition(sk.FontArguments.VariationPosition(
        [sk.FontArguments.VariationPosition.Coordinate(tag_number("wght"), 700)]))
    with pytest.raises(ImportError, match="fonttools"):
        typeface.makeClone(arguments)


@pytest.mark.parametrize("data", [b"", b"\x00\x01\x00\x00", b"\x00\x01\x00\x00\x00\x01" + bytes(6) + b"head"
                                  + struct.pack(">III", 0, 1000, 4), b"ttcf" + bytes(12)])
def test_table_reader_refuses_broken_fonts(data: bytes) -> None:
    assert read_tables(data) is None


def test_table_reader_reads_collections(tmp_path) -> None:
    ttlib = pytest.importorskip("fontTools.ttLib")
    collection = ttlib.TTCollection()
    collection.fonts = [ttlib.TTFont(io.BytesIO(box_font(name))) for name in ("SvgwFirst", "SvgwSecond")]
    collection.save(tmp_path / "pair.ttc")
    data = (tmp_path / "pair.ttc").read_bytes()
    assert [read_tables(data, index) is not None for index in (0, 1)] == [True, True]
    assert read_tables(box_font("SvgwFirst"), 1) is None


def test_collection_faces_open_through_canvaskit(canvaskit, tmp_path) -> None:
    ttlib = pytest.importorskip("fontTools.ttLib")
    collection = ttlib.TTCollection()
    collection.fonts = [ttlib.TTFont(io.BytesIO(box_font(name))) for name in ("SvgwFirst", "SvgwSecond")]
    collection.save(tmp_path / "pair.ttc")
    sk = active("measuring text")
    data = (tmp_path / "pair.ttc").read_bytes()
    assert [sk.Typeface.MakeFromData(data, index).getFamilyName() for index in (0, 1)] == ["SvgwFirst", "SvgwSecond"]


def test_heights_come_from_the_os2_table(backend: str) -> None:
    pytest.importorskip("fontTools")
    sk = active("measuring text")
    metrics = sk.Font(sk.Typeface.MakeFromData(sk.Data.MakeWithCopy(_flex())), 20).getMetrics()
    assert (metrics.fXHeight, metrics.fCapHeight) == pytest.approx((10, 14))


def _color_font() -> bytes:
    """The box font with 'A' also drawn in color from one red COLR layer."""
    ttlib = pytest.importorskip("fontTools.ttLib")
    colr = pytest.importorskip("fontTools.colorLib.builder")
    font = ttlib.TTFont(io.BytesIO(box_font("SvgwColorBox")))
    font["COLR"] = colr.buildCOLR({"A": [("A", 0)]})
    font["CPAL"] = colr.buildCPAL([[(1.0, 0.0, 0.0, 1.0)]])
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def test_color_glyphs_draw_in_color(backend: str, clean_fonts: None) -> None:
    svg.registry.font(_color_font())
    text = svg.Text("A", x=5, y=40, font_family="SvgwColorBox", font_size=40)
    assert [bool(box.color) for box in text.glyph_boxes()] == [True]
    doc = svg.Document(60, 50)
    doc.add(text)
    red, green = _rgba(doc.export("png"))[25, 15, :2]
    assert red > 0.9 > 0.1 > green
