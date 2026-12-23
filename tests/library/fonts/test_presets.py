import warnings

import pytest

import svgwriter as svg
from svgwriter._internal._presets import FONTS
from svgwriter._internal._presets._fonts import FontPresets
from svgwriter._internal._typography._bundled import BUNDLED_FAMILY, BUNDLED_FILES
from tests.conftest import box_font

PLUGIN = "from pathlib import Path\n\ndef pack():\n    return [Path(__file__).with_name('pack')]\n"


@pytest.fixture
def clean_fonts():
    state = FONTS.state()
    yield
    FONTS.restore(state)


def _width(family: str) -> float:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return svg.ops.text_width("AA", font_family=family, font_size=100)


def test_font_is_a_preset_kind():
    assert FONTS is svg.registry.font
    assert FONTS.group == "svgwriter.font"


def test_registered_font_is_measured_and_unregistering_restores(clean_fonts):
    before = _width("SvgwPresetBox")
    assert svg.registry.font(box_font("SvgwPresetBox")) == ["SvgwPresetBox"]
    assert _width("svgwpresetbox") == pytest.approx(140, abs=0.5)
    svg.registry.font.unregister("SvgwPresetBox")
    assert _width("SvgwPresetBox") == pytest.approx(before)


def test_registered_font_wins_over_installed_and_generic_names(clean_fonts):
    svg.registry.font(box_font("Whatever"), name="serif")
    assert _width("serif") == pytest.approx(140, abs=0.5)


def test_taken_names_raise_unless_replaced(clean_fonts):
    svg.registry.font(box_font("SvgwTaken"))
    with pytest.raises(ValueError, match=r"already registered; register all of a family's files in one call.*replace=True"):
        svg.registry.font(box_font("SvgwTaken"))
    assert svg.registry.font(box_font("SvgwTaken"), replace=True) == ["SvgwTaken"]
    with pytest.raises(TypeError, match="call"):
        svg.registry.font.register()


def test_folders_group_files_by_family(clean_fonts, tmp_path):
    (tmp_path / "a.ttf").write_bytes(box_font("SvgwFolderA"))
    (tmp_path / "b.ttf").write_bytes(box_font("SvgwFolderB"))
    (tmp_path / "notes.txt").write_text("not a font", encoding="utf-8")
    assert svg.registry.font(tmp_path) == ["SvgwFolderA", "SvgwFolderB"]
    (tmp_path / "empty").mkdir()
    with pytest.raises(ValueError, match="no font files"):
        svg.registry.font(tmp_path / "empty")


def test_registered_font_renders_to_png_and_pdf(clean_fonts, tmp_path):
    def render(suffix: str) -> bytes:
        doc = svg.Document(120, 60)
        doc.text("AA", x=5, y=50, font_family="SvgwRenderBox", font_size=40)
        target = tmp_path / f"page{suffix}"
        doc.save(target)
        return target.read_bytes()

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fallback = render(".png"), render(".pdf")
    svg.registry.font(box_font("SvgwRenderBox"))
    assert render(".png") != fallback[0]
    assert render(".pdf") != fallback[1]


def test_plugins_load_from_entry_points(entry_point, tmp_path, clean_fonts):
    (tmp_path / "pack").mkdir()
    (tmp_path / "pack" / "box.ttf").write_bytes(box_font("SvgwPluginBox"))
    entry_point(FONTS, "Plugin Box", source=PLUGIN, attr="pack")
    FONTS._changed()
    assert _width("Plugin Box") == pytest.approx(140, abs=0.5)
    assert "Plugin Box" in FONTS.list()


def test_dejavu_sans_is_built_in_and_read_only_when_used():
    fonts = FontPresets("font")
    assert fonts.list() == [BUNDLED_FAMILY]
    bundled = fonts.get(BUNDLED_FAMILY)
    assert fonts.faces("sans-serif") == [] and bundled._pending is not None
    assert [style.weight for _, style in fonts.faces("dejavu sans")] == [(400, 400), (700, 700)]
    sources = [face.source for face in bundled.faces]
    assert bundled._pending is None and None not in sources
    assert [source.name for source in sources if source is not None] == list(BUNDLED_FILES)


def test_dejavu_sans_draws_text_and_keeps_the_default_font():
    assert _width(BUNDLED_FAMILY) == pytest.approx(139.5996, abs=1e-3)
    default = svg.ops.text_width("AA", font_size=100)
    assert default == svg.ops.text_width("AA", font_family="sans-serif", font_size=100)
    bold = svg.ops.text_width("AA", font_family=BUNDLED_FAMILY, font_size=100, font_weight="bold")
    assert bold > _width(BUNDLED_FAMILY)


def test_dejavu_sans_is_replaced_on_purpose_and_comes_back(clean_fonts):
    with pytest.raises(ValueError, match="built in.*replace=True"):
        svg.registry.font(box_font("SvgwBundledStandIn"), name=BUNDLED_FAMILY)
    svg.registry.font(box_font("SvgwBundledStandIn"), name=BUNDLED_FAMILY, replace=True)
    assert _width(BUNDLED_FAMILY) == pytest.approx(140, abs=0.5)
    svg.registry.font.unregister(BUNDLED_FAMILY)
    assert _width(BUNDLED_FAMILY) == pytest.approx(139.5996, abs=1e-3)
    with pytest.raises(LookupError, match="built in"):
        svg.registry.font.unregister(BUNDLED_FAMILY)


def test_an_installed_family_listed_first_draws_before_the_bundled_one() -> None:
    from svgwriter._internal._typography._fonts import resolve_font

    installed = resolve_font("serif", 10, 400, False).getTypeface().getFamilyName()
    picked = resolve_font(f"'{installed}', 'DejaVu Sans', sans-serif", 10, 400, False)
    assert picked.getTypeface().getFamilyName() == installed != "DejaVu Sans"
    assert resolve_font("'DejaVu Sans', serif", 10, 400, False).getTypeface().getFamilyName() == "DejaVu Sans"
