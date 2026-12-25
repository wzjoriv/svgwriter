from __future__ import annotations

import io
from pathlib import Path

import pytest

import vecscript as vs

ttLib = pytest.importorskip("fontTools.ttLib")


def _letters() -> vs.FontBuilder:
    fb = vs.FontBuilder(family="Test Hand", scale=10, cap_height=720, x_height=480)
    fb.glyph("A", vs.path("M0 0 L30 -72 L60 0 M12 -28 H48", fill="none", stroke="black", stroke_width=8,
                           stroke_linecap="round"), left=40, right=40)
    fb.glyph("V", vs.path("M0 -72 L30 0 L60 -72", fill="none", stroke="black", stroke_width=8), left=40, right=40)
    fb.glyph("o", vs.circle(25, -25, 25) - vs.circle(25, -25, 15), left=50, right=50)
    fb.kern("A", "V", -80)
    return fb


def _font(fb: vs.FontBuilder, file_format: str = "otf") -> ttLib.TTFont:
    return ttLib.TTFont(io.BytesIO(fb.to_bytes(file_format)))


def test_metrics_names_and_cmap() -> None:
    font = _font(_letters())
    assert font["head"].unitsPerEm == 1000
    assert (font["hhea"].ascent, font["hhea"].descent) == (800, -200)
    assert (font["OS/2"].sCapHeight, font["OS/2"].sxHeight, font["OS/2"].usWeightClass) == (720, 480, 400)
    assert font["name"].getDebugName(1) == "Test Hand"
    cmap = font.getBestCmap()
    assert (cmap[ord("A")], cmap[ord(" ")]) == ("A", "uni0020")
    assert font.getGlyphOrder()[0] == ".notdef"


def test_advance_is_outline_width_plus_bearings() -> None:
    fb = _letters()
    assert fb.advance("o") == 600
    assert _font(fb)["hmtx"]["o"] == (600, 50)


def test_explicit_advance_and_empty_glyph_need_advance() -> None:
    fb = vs.FontBuilder()
    fb.glyph("I", vs.rect(0, -700, 100, 700), advance=300)
    assert fb.advance("I") == 300
    with pytest.raises(ValueError, match="advance"):
        fb.glyph("-")
    with pytest.raises(ValueError, match="one character"):
        fb.glyph("ab", vs.rect(0, 0, 1, 1))


@pytest.mark.parametrize("file_format", ["otf", "ttf"])
def test_rendered_outline_matches_source_bounds(file_format: str) -> None:
    fb = vs.FontBuilder(family=f"Bounds {file_format}")
    source = vs.group(vs.rect(0, -600, 200, 600), vs.circle(300, -100, 100))
    fb.glyph("B", source, left=50)
    typeface = vs.Typeface.from_files(fb.to_bytes(file_format))
    box = vs.text("B", x=0, y=0, font=typeface, font_size=1000).to_path().bbox
    assert not box.empty
    expected = vs.ops.exact_bbox(source)
    assert box.width == pytest.approx(expected.width, abs=2)
    assert box.height == pytest.approx(expected.height, abs=2)
    assert box.x == pytest.approx(50, abs=2)
    assert box.y + box.height == pytest.approx(0, abs=2)


def test_baseline_and_scale_options() -> None:
    fb = vs.FontBuilder(family="Offset")
    fb.glyph("x", vs.rect(0, 0, 50, 50), baseline=50, scale=10)
    box = vs.text("x", font=fb.typeface(), font_size=1000).to_path().bbox
    assert not box.empty
    assert (round(box.y), round(box.height)) == (-500, 500)


def test_strokes_become_outline() -> None:
    fb = vs.FontBuilder(family="Stroke")
    fb.glyph("l", vs.path("M0 -700 V0", fill="none", stroke="black", stroke_width=100))
    assert fb.advance("l") == 100


def test_kerning_lands_in_gpos() -> None:
    font = _font(_letters())
    lookup = font["GPOS"].table.LookupList.Lookup[0].SubTable[0]
    assert lookup.Coverage.glyphs == ["A"]
    assert lookup.PairSet[0].PairValueRecord[0].Value1.XAdvance == -80
    with pytest.raises(KeyError):
        _letters().kern("A", "Z", -10)


def test_truetype_is_quadratic() -> None:
    font = _font(_letters(), ".ttf")
    assert "glyf" in font and "CFF " not in font
    assert font["glyf"]["o"].numberOfContours == 2


def test_icons_get_stable_private_use_points() -> None:
    fb = vs.FontBuilder(family="Icons")
    names = ["rocket", "star", "home", "bell"]
    chars = [fb.icon(name, vs.rect(0, 0, 24, 24 + index)) for index, name in enumerate(names)]
    assert [ord(c) for c in chars] == [0xE000, 0xE001, 0xE002, 0xE003]
    assert fb.icon("star", vs.circle(0, 0, 5)) == chars[1]
    assert list(fb.icons) == names
    cmap = _font(fb).getBestCmap()
    assert cmap[0xE000] == "rocket"


TIGER, CAT = "\U0001f42f", "\U0001f431"


def test_icon_on_a_character_of_its_own() -> None:
    fb = vs.FontBuilder(family="Faces")
    assert fb.icon("tiger", vs.circle(0, 0, 12), char=TIGER) == TIGER
    assert fb.icon("dot", vs.circle(0, 0, 3)) == "\ue000"
    assert fb.icons == {"tiger": TIGER, "dot": "\ue000"}
    assert fb.advance(TIGER) == fb.advance("tiger") == 1000
    assert _font(fb).getBestCmap()[ord(TIGER)] == "tiger"
    assert fb.icon("tiger", vs.circle(0, 0, 12), char=CAT) == CAT
    assert ord(TIGER) not in _font(fb).getBestCmap()


def test_a_character_is_drawn_by_one_glyph() -> None:
    fb = vs.FontBuilder(family="Faces")
    fb.icon("tiger", vs.circle(0, 0, 12), char=TIGER)
    with pytest.raises(ValueError, match="already drawn by the icon 'tiger'"):
        fb.icon("cat", vs.circle(0, 0, 12), char=TIGER)
    with pytest.raises(ValueError, match="already drawn by the icon 'tiger'"):
        fb.glyph(TIGER, vs.circle(0, 0, 12))
    fb.glyph("a", vs.rect(0, -500, 400, 500))
    with pytest.raises(ValueError, match="already drawn by another glyph"):
        fb.icon("letter", vs.circle(0, 0, 12), char="a")
    with pytest.raises(ValueError, match="one character"):
        fb.icon("pair", vs.circle(0, 0, 12), char="ab")


def test_icon_fills_the_em() -> None:
    fb = vs.FontBuilder(family="Fit")
    fb.icon("wide", vs.rect(10, 10, 40, 20))
    assert fb.advance("wide") == 1000
    box = vs.text(fb.icons["wide"], font=fb.typeface(), font_size=1000).to_path().bbox
    assert not box.empty
    assert (round(box.x), round(box.width), round(box.height)) == (0, 1000, 500)
    assert round(box.y + box.height / 2) == -300


def test_css_and_cheatsheet(tmp_path: Path) -> None:
    fb = _letters()
    fb.icon("rocket", vs.paths.star(0, 0, 10))
    css = fb.save_css(tmp_path / "icons.css", font="Icons.woff2").read_text(encoding="utf-8")
    assert 'src: url("Icons.woff2") format("woff2")' in css
    assert r'.icon-rocket::before { content: "\e000"; }' in css
    assert "ic-rocket" in fb.to_css("Icons.ttf", prefix="ic")
    sheet = fb.cheatsheet(columns=2).to_string()
    for label in ("rocket", "U+E000", "U+0041", ">o<"):
        assert label in sheet


def test_save_picks_format_from_suffix(tmp_path: Path) -> None:
    fb = _letters()
    assert fb.save(tmp_path / "Hand.otf").read_bytes()[:4] == b"OTTO"
    assert fb.save(tmp_path / "Hand.woff").read_bytes()[:4] == b"wOFF"
    with pytest.raises(ValueError, match="unknown font format"):
        fb.save(tmp_path / "Hand.png")


def test_woff2_needs_brotli() -> None:
    try:
        import brotli  # noqa: F401
    except ImportError:
        with pytest.raises(ImportError, match=r"vecscript\[fonts\]"):
            _letters().to_bytes("woff2")
    else:
        assert _letters().to_bytes("woff2")[:4] == b"wOF2"


@pytest.mark.parametrize("file_format", ["otf", "ttf", "woff2"])
def test_the_same_glyphs_compile_to_the_same_bytes(file_format: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from fontTools.misc.timeTools import epoch_diff

    if file_format == "woff2":
        pytest.importorskip("brotli")
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    first = _letters().to_bytes(file_format)
    assert _letters().to_bytes(file_format) == first
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    head = _font(_letters(), file_format)["head"]
    assert head.created == head.modified == 1700000000 - epoch_diff
