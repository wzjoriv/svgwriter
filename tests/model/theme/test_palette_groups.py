"""Palette groups: ``[palette.tiger]`` tables, dotted names, a group's ``base`` and variants that merge groups."""

from __future__ import annotations

from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError
from svgwriter.model.theme import Palette, PaletteGroup
from svgwriter.model.theme.sheet import themed_properties

FILE = """
[palette]
ink = "#222222"

[palette.tiger]
base = "#ff9a2e"
shade = "=darken({palette.tiger}, 0.1)"
light = "#ffd8a8"

[palette.tiger.eye]
base = "#000080"
shine = "{palette.tiger.light}"

[roles.stripe]
fill = "{palette.tiger.shade}"
stroke = "={palette.tiger.eye}"
"""


@pytest.fixture
def theme() -> svg.Theme:
    return svg.Theme.from_toml(FILE)


def test_groups_read_as_dotted_names(theme: svg.Theme) -> None:
    palette = theme.palette
    assert [name for name in palette if name.startswith("tiger")] == [
        "tiger.base", "tiger.shade", "tiger.light", "tiger.eye.base", "tiger.eye.shine"]
    assert palette["tiger.light"].hex == "#ffd8a8" and palette["tiger.eye.shine"].hex == "#ffd8a8"
    assert palette["tiger"] == palette["tiger.base"] and palette["tiger.eye"].hex == "#000080"
    assert "tiger" in palette and "tiger.eye" in palette and "tiger.nose" not in palette


def test_attributes_walk_groups(theme: svg.Theme) -> None:
    tiger = theme.palette.tiger
    assert isinstance(tiger, PaletteGroup) and isinstance(tiger.eye, PaletteGroup)
    assert tiger.light.hex == "#ffd8a8" and tiger.eye.shine == tiger.light and tiger["eye"] == tiger.eye.base
    assert list(tiger) == ["base", "shade", "light", "eye.base", "eye.shine"] and len(tiger) == 5
    assert "eye.shine" in tiger and "nose" not in tiger and dict(tiger)["shade"] == theme.palette["tiger.shade"]
    assert repr(tiger.eye) == "PaletteGroup('tiger.eye', {'base': '#000080', 'shine': '#ffd8a8'})"
    with pytest.raises(AttributeError, match="unknown palette role 'tiger.nose'"):
        _ = tiger.nose
    assert tiger.__svgwriter__().tag == "g"


def test_references_expressions_and_roles(theme: svg.Theme) -> None:
    assert theme.palette["tiger.shade"] == theme.palette["tiger"].darken(0.1)
    assert theme.style("stripe")["fill"] == theme.palette["tiger.shade"]
    assert theme.style("stripe")["stroke"] == svg.Color("#000080")
    assert themed_properties(theme, "hover", {"fill": "tiger.light", "stroke": "tiger.eye"}) == {
        "fill": "#ffd8a8", "stroke": "#000080"}


def test_role_paints_take_bare_palette_names(theme: svg.Theme) -> None:
    named = theme.replace(roles={"band": {"fill": "tiger.shade", "stroke": "tiger", "color": "ink"}})
    assert named.style("band")["fill"] == theme.palette["tiger.shade"]
    assert named.style("band")["stroke"] == theme.palette["tiger.base"] and named.style("band")["color"] == svg.Color("#222222")
    darker = named.replace(palette={"tiger": {"shade": "black"}})
    assert darker.style("band")["fill"] == svg.Color("black")
    assert svg.Theme.from_toml(named.to_toml()).style("band") == named.style("band")


def test_a_css_color_name_wins_over_a_palette_name() -> None:
    theme = svg.Theme("marks", palette={"red": "#123456", "accent": "teal"}, roles={"mark": {"fill": "red", "stroke": "accent"}})
    assert str(theme.style("mark")["fill"]) == "red" and theme.style("mark")["stroke"] == svg.Color("teal")


def test_a_misspelled_palette_name_suggests_the_palette(theme: svg.Theme) -> None:
    with pytest.raises(ThemeError, match=r"'tigr\.shade' is not a color; did you mean 'tiger\.shade'"):
        theme.replace(roles={"band": {"fill": "tigr.shade"}})


def test_layout_strokes_take_dotted_names(theme: svg.Theme) -> None:
    with theme:
        strokes = [str(next(node for node in svg.VStack(svg.rect(0, 0, 5, 5), stroke=name, padding=4).iter()
                            if node.get("stroke") is not None).get("stroke")) for name in ("tiger.shade", "tiger")]
    assert strokes == [theme.palette["tiger.shade"].hex, "#ff9a2e"]


def test_get_gives_a_default(theme: svg.Theme) -> None:
    assert theme.palette.get("tiger.nose") is None and theme.palette.get("tiger") == theme.palette["tiger.base"]
    assert theme.palette.tiger.get("nose", "red") == "red" and theme.palette.tiger.get("eye").hex == "#000080"


def test_python_groups_nest_like_files() -> None:
    nested = Palette({"tiger": {"base": "orange", "shade": "chocolate"}})
    assert nested == Palette({"tiger.base": "orange", "tiger.shade": "chocolate"})
    assert Palette({"tiger": "orange", "tiger.shade": "chocolate"}).sources == {
        "tiger.base": "orange", "tiger.shade": "chocolate"}
    assert Palette({"cat": {"base": "red", "fur": lambda p: p.cat.base.mix(p.ink, 0.5)}, "ink": "blue"}).cat.fur.hex \
        == "#800080"


def test_a_color_and_its_base_twice_is_an_error() -> None:
    with pytest.raises(ThemeError, match="'tiger' is both a color and a group whose own color is tiger.base"):
        Palette({"tiger": "orange", "tiger.base": "red", "tiger.shade": "brown"})


def test_a_group_without_base_names_its_colors() -> None:
    palette = Palette({"tiger": {"shade": "brown", "light": "wheat"}})
    assert "tiger" not in palette
    with pytest.raises(ThemeError, match="palette group 'tiger' has no base color; name one of tiger.shade, "
                                         "tiger.light"):
        palette["tiger"]
    with pytest.raises(ThemeError, match=r"unknown palette role 'tigr'; did you mean 'tiger'"):
        Palette({"tiger.shade": "brown"})["tigr"]


def test_variants_merge_groups_key_by_key(theme: svg.Theme) -> None:
    variant = theme.replace(palette={"tiger": {"light": "#ffffff", "eye": {"shine": "red"}}})
    assert variant.palette["tiger.light"].hex == "#ffffff" and variant.palette["tiger.eye.shine"].hex == "#ff0000"
    assert variant.palette["tiger.shade"] == theme.palette["tiger.shade"]
    assert theme.replace(palette={"tiger": "#ff0000"}).palette["tiger.base"].hex == "#ff0000"
    assert theme.replace(palette={"tiger.base": "#ff0000"}).palette["tiger.shade"].hex == "#cc0000"
    assert theme.replace(palette={"ink": {"soft": "gray"}}).palette.sources["ink.base"] == "#222222"
    assert not any(name.startswith("tiger") for name in theme.palette.replace(tiger=None))
    assert theme.palette.replace(tiger={"light": "white"}).tiger.light.hex == "#ffffff"
    with pytest.raises(ThemeError, match=r"roles.stripe.fill: unknown reference \{palette.tiger.shade\}"):
        theme.replace(palette={"tiger": None})


def test_unset_takes_the_extended_group_back(tmp_path: Path) -> None:
    (tmp_path / "base.toml").write_text(FILE, encoding="utf-8")
    (tmp_path / "child.toml").write_text('extends = "base.toml"\n[palette.tiger]\nlight = "white"\nnew = "red"\n',
                                         encoding="utf-8")
    child = svg.Theme.open(tmp_path / "child.toml")
    back = child.replace(palette={"tiger": None})
    assert back.palette["tiger.light"].hex == "#ffd8a8" and "tiger.new" not in back.palette
    assert back.palette["tiger.eye.shine"].hex == "#ffd8a8"


def test_extends_and_sides_merge_groups(tmp_path: Path) -> None:
    (tmp_path / "base.toml").write_text(FILE, encoding="utf-8")
    (tmp_path / "child.toml").write_text('extends = "base.toml"\n[palette.tiger]\nlight = "#ffffff"\n'
                                         '[dark.palette.tiger]\nbase = "#663300"\n', encoding="utf-8")
    child = svg.Theme.open(tmp_path / "child.toml")
    assert child.palette["tiger.light"].hex == "#ffffff" and child.palette["tiger.eye"].hex == "#000080"
    dark = child.dark
    assert dark.palette["tiger"].hex == "#663300" and dark.palette["tiger.light"].hex == "#ffffff"
    assert dark.palette["tiger.shade"] == dark.palette["tiger"].darken(0.1)
    merged = child.replace(dark={"palette": {"tiger": {"light": "#eeeeee"}}}).dark
    assert merged.palette["tiger"].hex == "#663300" and merged.palette["tiger.light"].hex == "#eeeeee"


def test_groups_write_back_as_tables(theme: svg.Theme) -> None:
    variant = theme.replace(palette={"tiger": {"light": "#ffffff"}, "cloud": {"base": "#f4f8ff", "line": "#c9dcf5"}})
    text = variant.to_toml()
    assert 'light = "#ffffff"' in text and '[palette.cloud]\nbase = "#f4f8ff"\nline = "#c9dcf5"' in text
    assert "[palette.tiger.eye]" in text and svg.Theme.from_toml(text) == variant
    fresh = svg.themes.default.replace(palette={"cloud": {"base": "red", "eye": {"base": "blue"}}}).to_toml()
    assert fresh == ('name = "default"\nextends = "default"\n\n[palette.cloud]\nbase = "red"\n\n'
                     '[palette.cloud.eye]\nbase = "blue"\n')


def test_file_check_reads_groups(tmp_path: Path) -> None:
    path = tmp_path / "theme.toml"
    path.write_text(FILE.replace('light = "#ffd8a8"', 'light = "#ffd8a"'), encoding="utf-8")
    problems = [str(problem) for problem in svg.Theme.check(path)]
    assert problems[0].startswith("palette.tiger.light: invalid hex color")
    assert "palette.tiger.eye.shine: uses palette.tiger.light, which has an error" in problems
