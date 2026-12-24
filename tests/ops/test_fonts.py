
import warnings

import pytest
import skia

import svgwriter as svg
from svgwriter._internal._typography import _fonts, _shaping
from svgwriter.model.theme.plain import theme_family
from tests.conftest import box_font


def test_registered_font_drives_layout_and_outlines():
    [name] = svg.registry.font(box_font("SvgwBoxTest"), replace=True)
    assert name == "SvgwBoxTest"
    text = svg.text("A", x=0, y=100, font_family=name, font_size=100)
    box = text.to_path().exact_bbox
    assert (box.width, box.height) == pytest.approx((60, 70), abs=0.5)
    assert svg.ops.text_width("AA", font_family=name, font_size=100) == pytest.approx(140, abs=0.5)


def test_family_override_and_bad_data():
    assert svg.registry.font(box_font("Ignored"), name="My Boxes", replace=True) == ["My Boxes"]
    with pytest.raises(ValueError, match="font"):
        svg.registry.font(b"not a font")


def _covered(char):
    font = _fonts.font_for(char, "sans-serif", 20)
    return font.unicharToGlyph(ord(char)) != 0


def test_complex_scripts_are_shaped_when_harfbuzz_is_installed():
    pytest.importorskip("uharfbuzz")
    conjunct = "क्ष"
    if not _covered(conjunct[0]):
        pytest.skip("no Devanagari font installed")
    boxes = svg.text(conjunct, x=0, y=40, font_size=32).glyph_boxes()
    assert len(boxes) == 3
    assert sum(1 for box in boxes if len(box.outline)) < 3
    assert boxes[-1].advance > 0 and not _shaping.needs_shaping("plain latin")


@pytest.mark.parametrize("char", ["你", "こ", "আ", "न"])
def test_missing_glyphs_fall_back_to_a_system_font(char):
    if not _covered(char):
        pytest.skip("no font for this script installed")
    outline, advance = svg.ops._text_ops.glyph_shape(char, "serif", 20)
    assert len(outline) and advance > 0


def test_language_hint_is_used_for_fallback():
    text = svg.text("你", x=0, y=20, xml_lang="zh")
    assert text.glyph_boxes()[0].advance > 0


def test_sans_serif_resolves_to_an_installed_candidate():
    from svgwriter._internal._platform import generic_candidates

    candidates = generic_candidates("sans-serif")
    installed = [name for name in candidates if skia.Typeface(name).getFamilyName() == name]
    if not installed:
        pytest.skip("no sans-serif candidate installed")
    assert _fonts.resolve_font("sans-serif", 16, "normal", False).getTypeface().getFamilyName() == installed[0]


@pytest.mark.parametrize(("adjust", "second_x", "scale"), [("spacing", 130.0, 1.0), ("spacingAndGlyphs", 100.0, 200 / 140)])
def test_text_length_stretches_to_the_given_advance(adjust, second_x, scale):
    [name] = svg.registry.font(box_font("SvgwFitTest"), replace=True)
    text = svg.text(svg.tspan("AA", text_length=200, length_adjust=adjust), "A", x=0, y=100, font_family=name,
                    font_size=100)
    first, second, third = text.glyph_boxes()
    assert second.x == pytest.approx(second_x, abs=0.05)
    assert first.outline.bbox is not None and first.outline.bbox.width == pytest.approx(60 * scale, rel=1e-3)
    assert third.x == pytest.approx(200, abs=0.05)


def test_text_width_reads_a_role_font_and_given_arguments_win():
    [name] = svg.registry.font(box_font("SvgwRoleBoxes"), replace=True)
    theme = svg.themes.get("default").replace(name="role-fonts", roles={"label": {"font-family": name, "font-size": 50}})
    assert svg.ops.text_width("AA", role="label", theme=theme) == pytest.approx(70, abs=0.5)
    assert svg.ops.text_width("AA", role="label", theme=theme, font_size=100) == pytest.approx(140, abs=0.5)
    with theme:
        assert svg.ops.text_width("AA", role="label") == pytest.approx(70, abs=0.5)
        box = svg.ops.text_outline("AA", role="label").bbox
        assert box is not None and box.height == pytest.approx(35, abs=0.5)
    paper = svg.themes.get("paper")
    serif = svg.ops.text_width("AA", font_family=theme_family(paper))
    assert svg.ops.text_width("AA", theme=paper) == serif != svg.ops.text_width("AA")
    with paper:
        assert svg.ops.text_width("AA") == serif
    with pytest.raises(svg.errors.ThemeError, match="no role"):
        svg.ops.text_width("AA", role="no.such.role")


def test_text_width_of_a_role_without_font_size_takes_the_theme_text_size():
    theme = svg.themes.get("default")
    plain = svg.ops.text_width("Hello", font_family=str(theme.fonts.family), font_size=theme.fonts.sizes["text"])
    assert svg.ops.text_width("Hello", role="ui.text", theme=theme) == plain


@pytest.mark.parametrize(("named", "generic"), [("Arial", "sans-serif"), ("Times New Roman", "serif")])
def test_a_missing_named_family_takes_a_stand_in_of_the_same_widths(named, generic):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        width = svg.ops.text_width("Hamburgefonts", font_family=named, font_size=50)
    assert width == svg.ops.text_width("Hamburgefonts", font_family=generic, font_size=50)
