from __future__ import annotations

from pathlib import Path

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError

pytestmark = pytest.mark.pure


@pytest.mark.parametrize(("name", "scheme"), [("default", None), ("default", "dark"), ("paper", None), ("paper", "dark"),
                                              ("print", None), ("mono", None), ("dracula", "light"), ("one", "dark")])
def test_round_trip(name: str, scheme: str | None, tmp_path: Path) -> None:
    family = svg.themes.get(name)
    theme = (family if scheme is None else family.side(scheme)).replace(roles={"badge": {"fill": "{palette.accent}"}})
    path = tmp_path / "theme.toml"
    theme.save(path)
    assert svg.Theme.open(path) == theme


def test_extends_references_and_nested_roles() -> None:
    theme = svg.Theme.from_toml("""
name = "brand"
extends = "paper"

[palette]
primary = "#123456"
accent = "{palette.primary}"

[fonts]
family = "Georgia, serif"

[fonts.sizes]
title = 30

[roles.arrow.head]
fill = "{palette.accent}"

[roles."arrow.line"]
stroke-width = 3

[roles.label]
font-size = "{fonts.sizes.title}"
""")
    assert theme.name == "brand" and theme.palette.background == svg.themes.get("paper").palette.background
    assert theme.style("arrow.head")["fill"].hex == "#123456"
    assert theme.style("arrow.line")["stroke-width"] == "3px"
    assert theme.style("label")["font-size"] == "30px" and theme.fonts.family == "Georgia, serif"


def test_quoted_keys_written() -> None:
    text = svg.themes.get("default").replace(roles={"arrow.tip": {"fill": "red"}}).to_toml()
    assert text == 'name = "default"\nextends = "default"\n\n[roles."arrow.tip"]\nfill = "red"\n'


@pytest.mark.parametrize(("text", "message"), [
    ("[[colour]]\nx = 1", "colour.1: a list of tables is not supported"),
    ('extends = "nope"', "unknown theme 'nope'"),
    ("[palette]\nprimary = true", "palette.primary: unsupported value"),
    ('[palette]\na = "{palette.b}"\nb = "{palette.a}"', "cycle"),
    ('[palette]\nprimary = "{palette.nothing}"', "unknown reference"),
    ("[fonts]\nstyle = 1", "unknown font keys"),
    ("[fonts]\nsizes = 3", "fonts.sizes: expected a table"),
    ("palette = 3", "palette: expected a table"),
    ("[roles]\nfill = \"red\"", "need a role table"),
    ("[roles.box]\nfill = [1]", "roles.box.fill: a color array holds 3 or 4 numbers"),
    ("[roles.box]\nfill = true", "roles.box.fill: unsupported value"),
    ("[palette]\nprimary = [1, 0.5, 0]", "not a mix"),
    ("[palette]\nprimary = [256, 0, 0]", "0 to 255"),
    ("[palette]\nprimary = [1.5, 0.0, 0.0]", "0 to 1"),
    ("[roles.box]\nstroke-width = inf", "not a finite number"),
    ('[fonts.sizes]\ntext = "big"', "fonts.sizes.text: expected a number"),
    ("[fonts]\nfamily = 3", "fonts.family: expected text"),
    ('[roles.box]\nfill = "{palette.nope}"', "unknown reference"),
    ("name = ", "invalid theme file"),
])
def test_errors(text: str, message: str) -> None:
    with pytest.raises(ThemeError, match=message):
        svg.Theme.from_toml(text)


NIGHT = """# Night: a darker brand theme
name = "night"  # shown in menus
extends = {theme = "default", color_scheme = "dark"}

[palette]
# brand colors
primary = "#38bdf8"   # sky
accent = "{palette.primary}"
secondary = [255, 128, 0]

[fonts.sizes]
title = 26

[roles.arrow.head]
fill = "{palette.accent}"  # the tip
"""


def test_unchanged_file_saves_verbatim(tmp_path: Path) -> None:
    path = tmp_path / "night.toml"
    path.write_text(NIGHT, encoding="utf-8")
    theme = svg.Theme.open(path)
    assert theme.extends == "default" and theme.is_dark and theme.palette.secondary.hex == "#ff8000"
    theme.save(path)
    assert path.read_text(encoding="utf-8") == NIGHT


def test_edit_changes_only_edited_keys() -> None:
    theme = svg.Theme.from_toml(NIGHT).replace(
        palette={"primary": "#ff0000"}, fonts={"sizes": {"caption": 10}},
        roles={"arrow.head": {"stroke": "{palette.border}"}, "badge": {"fill": "{palette.secondary}"}})
    text = theme.to_toml()
    assert text == NIGHT.replace('"#38bdf8"', '"#ff0000"').replace(
        "title = 26\n", "title = 26\ncaption = 10\n").replace(
        '# the tip\n', '# the tip\nstroke = "{palette.border}"\n') + '\n[roles.badge]\nfill = "{palette.secondary}"\n'
    assert svg.Theme.from_toml(text) == theme


def test_name_and_extends_kept() -> None:
    theme = svg.Theme.from_toml('extends = "paper"\n').replace(name="sepia")
    assert theme.to_toml() == 'extends = "paper"\nname = "sepia"\n'
    assert svg.Theme.from_toml("[palette]\nprimary = \"red\"\n").to_toml() == "[palette]\nprimary = \"red\"\n"


def test_references_kept_and_functions_resolved() -> None:
    theme = svg.themes.get("default").dark.replace(
        name="night", palette={"accent": "{palette.primary}", "glow": lambda p: p.primary.with_alpha(0.5)},
        roles={"badge": {"fill": "{palette.glow}", "stroke-width": lambda t: t.fonts.sizes["caption"] / 5}})
    text = theme.to_toml()
    assert 'extends = {theme = "default", color_scheme = "dark"}' in text and 'accent = "{palette.primary}"' in text
    assert 'glow = [0.6, 0.9647058823529412, 0.8941176470588236, 0.5]' in text and "stroke-width = 2.2" in text
    assert svg.Theme.from_toml(text) == theme


def test_variant_of_registered_variant_extends_it() -> None:
    svg.registry.theme.register(svg.themes.get("default").replace(name="brand-test", palette={"primary": "navy"}))
    try:
        variant = svg.themes.get("brand-test").replace(name="brand-2")
        assert svg.themes.get("brand-test").extends == "default" and variant.extends == "brand-test"
        assert variant.to_toml() == 'name = "brand-2"\nextends = "brand-test"\n'
    finally:
        svg.registry.theme.unregister("brand-test")


def test_unregistered_theme_written_in_full() -> None:
    theme = svg.Theme("site", dict(svg.themes.get("paper").palette.sources), roles={"hero": {"fill": "red"}})
    text = theme.to_toml()
    assert "extends" not in text and "[palette]" in text and "[roles.hero]" in text
    assert svg.Theme.from_toml(text) == theme


def test_missing_base_and_file_errors(tmp_path: Path) -> None:
    svg.registry.theme.register(svg.themes.get("default").replace(name="gone-test"))
    variant = svg.themes.get("gone-test").replace(name="child")
    svg.registry.theme.unregister("gone-test")
    with pytest.raises(ThemeError, match="extends: unknown theme 'gone-test'"):
        variant.to_toml()
    path = tmp_path / "broken.toml"
    path.write_text('[palette]\nprimary = "{palette.nope}"\n', encoding="utf-8")
    with pytest.raises(ThemeError, match=r"broken\.toml: palette\.primary: unknown reference"):
        svg.Theme.open(path)


def test_expressions_saved_as_written() -> None:
    text = '[palette]\nprimary = "#fde68a"\nlabel = "=readable({palette.primary})"  # follows primary\n'
    theme = svg.Theme.from_toml(text)
    assert theme.palette.label.hex == "#000000"
    darker = theme.replace(palette={"primary": "#1e3a8a"})
    saved = darker.to_toml()
    assert saved == text.replace("#fde68a", "#1e3a8a")
    assert svg.Theme.from_toml(saved).palette.label.hex == "#ffffff"


def test_unknown_extends_suggests_a_theme():
    with pytest.raises(ThemeError, match="extends: unknown theme 'papr'; did you mean 'paper'"):
        svg.Theme.from_toml('extends = "papr"\n')


def test_type_scale_round_trip_keeps_comments():
    text = '[fonts.scale]\nratio = 1.5  # dramatic\n\n[roles.heading.2]\nfill = "red"\n'
    theme = svg.Theme.from_toml(text)
    assert theme.fonts.scale["ratio"] == 1.5 and theme.style("heading.2")["fill"] == "red"
    assert theme.to_toml() == text
    saved = theme.replace(fonts={"scale": {"base": 16}}).to_toml()
    assert "# dramatic" in saved and "base = 16" in saved
    assert svg.Theme.from_toml(saved).fonts.scale == {"base": 16, "ratio": 1.5}


@pytest.mark.parametrize(("text", "message"), [
    ("[fonts.scale]\nstep = 2\n", "unknown type scale keys"),
    ("[fonts.scale]\nratio = -1\n", "fonts.scale.ratio: expected a positive number"),
    ('[fonts.scale]\nbase = "big"\n', "fonts.scale.base: expected a number"),
])
def test_type_scale_errors(text, message):
    with pytest.raises(ThemeError, match=message):
        svg.Theme.from_toml(text)


def test_extends_a_theme_file_chains_and_saves_only_changes(tmp_path: Path) -> None:
    (tmp_path / "base.toml").write_text('name = "brand"\nextends = "paper"\n[palette]\nprimary = "#123456"\n'
                                        '[roles.badge]\nfill = "{palette.primary}"\n', encoding="utf-8")
    (tmp_path / "dark").mkdir()
    (tmp_path / "dark" / "mid.toml").write_text('extends = "../base.toml"\n[palette]\naccent = "#00ff00"\n',
                                                encoding="utf-8")
    (tmp_path / "top.toml").write_text('name = "brand-dark"\nextends = "dark/mid.toml"\n[palette]\n'
                                       'primary = "#abcdef"\n', encoding="utf-8")
    theme = svg.Theme.open(tmp_path / "top.toml")
    assert theme.name == "brand-dark"
    assert theme.extends == "dark/mid.toml"
    assert theme.style("badge")["fill"].hex == "#abcdef"
    assert theme.palette["accent"].hex == "#00ff00"
    assert theme.palette["background"] == svg.themes.get("paper").palette["background"]
    edited = theme.replace(palette={"accent": "#ff0000"})
    text = edited.to_toml()
    assert 'extends = "dark/mid.toml"' in text and "#ff0000" in text and "fill" not in text
    edited.save(tmp_path / "top.toml")
    assert svg.Theme.open(tmp_path / "top.toml") == edited


def test_extends_file_cycle_and_missing_file(tmp_path: Path) -> None:
    (tmp_path / "a.toml").write_text('extends = "b.toml"\n', encoding="utf-8")
    (tmp_path / "b.toml").write_text('extends = "a.toml"\n', encoding="utf-8")
    with pytest.raises(ThemeError, match=r"extends: cycle .*a\.toml -> .*b\.toml -> .*a\.toml"):
        svg.Theme.open(tmp_path / "a.toml")
    (tmp_path / "c.toml").write_text('extends = "nope.toml"\n', encoding="utf-8")
    with pytest.raises(ThemeError, match="nope.toml"):
        svg.Theme.open(tmp_path / "c.toml")
    with pytest.raises(ThemeError, match="Theme.open"):
        svg.Theme.from_toml('extends = "a.toml"\n')


def test_extends_list_applies_in_order_later_wins(tmp_path: Path) -> None:
    (tmp_path / "roles.toml").write_text('[roles.badge]\nfill = "{palette.primary}"\n[palette]\nprimary = "#123456"\n',
                                         encoding="utf-8")
    (tmp_path / "top.toml").write_text('name = "mix"\nextends = [{theme = "default", color_scheme = "dark"}, "roles.toml"]\n[palette]\naccent = "#00ff00"\n',
                                       encoding="utf-8")
    theme = svg.Theme.open(tmp_path / "top.toml")
    dark = svg.themes.get("default").dark
    assert theme.extends == (("default", "dark"), "roles.toml")
    assert theme.palette["background"] == dark.palette["background"]
    assert theme.palette["primary"].hex == "#123456" and theme.palette["accent"].hex == "#00ff00"
    assert theme.style("badge")["fill"].hex == "#123456"
    (tmp_path / "rev.toml").write_text('extends = ["roles.toml", "paper"]\n', encoding="utf-8")
    assert svg.Theme.open(tmp_path / "rev.toml").palette["primary"] == svg.themes.get("paper").palette["primary"]
    edited = theme.replace(palette={"accent": "#ff0000"})
    text = edited.to_toml()
    assert 'extends = [{theme = "default", color_scheme = "dark"}, "roles.toml"]' in text and "#ff0000" in text
    assert "badge" not in text
    edited.save(tmp_path / "top.toml")
    assert svg.Theme.open(tmp_path / "top.toml") == edited


def test_extends_list_cycle_and_empty(tmp_path: Path) -> None:
    (tmp_path / "a.toml").write_text('extends = ["paper", "b.toml"]\n', encoding="utf-8")
    (tmp_path / "b.toml").write_text('extends = ["a.toml"]\n', encoding="utf-8")
    with pytest.raises(ThemeError, match=r"extends: cycle .*a\.toml -> .*b\.toml -> .*a\.toml"):
        svg.Theme.open(tmp_path / "a.toml")
    with pytest.raises(ThemeError, match="non-empty list"):
        svg.Theme.from_toml("extends = []\n")


@pytest.mark.parametrize(("name", "replacement"), [
    ("light", 'extends = "default"'), ("dark", 'extends = {theme = "default", color_scheme = "dark"}'),
    ("noir", 'extends = {theme = "paper", color_scheme = "dark"}'),
    ("alucard", 'extends = {theme = "dracula", color_scheme = "light"}'), ("one-light", 'extends = "one"'),
    ("one-dark", 'extends = {theme = "one", color_scheme = "dark"}'),
])
def test_removed_names_say_what_to_write(name: str, replacement: str) -> None:
    with pytest.raises(ThemeError, match=f"extends: theme '{name}' is now .*; write {replacement}"):
        svg.Theme.from_toml(f'extends = "{name}"\n')


def test_extends_a_side(tmp_path: Path) -> None:
    noir = svg.Theme.from_toml('name = "ink"\nextends = {theme = "paper", color_scheme = "dark"}\n'
                               '[palette]\naccent = "#ff00ff"\n')
    assert noir.is_dark and noir.palette.background == svg.themes.get("paper").dark.palette.background
    assert noir.extends == "paper" and noir.palette.accent.hex == "#ff00ff"
    assert noir.to_toml() == ('name = "ink"\nextends = {theme = "paper", color_scheme = "dark"}\n'
                              '[palette]\naccent = "#ff00ff"\n')
    saved = svg.themes.get("paper").dark.replace(palette={"primary": "#123456"})
    path = tmp_path / "noir.toml"
    saved.save(path)
    assert 'extends = {theme = "paper", color_scheme = "dark"}' in path.read_text(encoding="utf-8")
    assert svg.Theme.open(path) == saved and svg.Theme.open(path).is_dark


@pytest.mark.parametrize(("text", "message"), [
    ('extends = {theme = "paper", scheme = "dark"}', "a table names a theme and the side to take"),
    ('extends = {theme = "paper", color_scheme = "dusk"}', "extends.color_scheme: expected 'light' or 'dark'"),
    ('include = ["x.toml"]', "include: only the built-in theme files use it"),
    ("[schema.palette]\nprimary = {kind = 'color'}", "schema: only the built-in theme files use it"),
])
def test_extends_table_and_package_key_errors(text: str, message: str) -> None:
    with pytest.raises(ThemeError, match=message):
        svg.Theme.from_toml(text)


def test_resetting_a_key_to_its_inherited_value_removes_it(tmp_path: Path) -> None:
    path = tmp_path / "brand.toml"
    path.write_text('extends = "paper"\n[palette]\nprimary = "#123456"\naccent = "#ff0000"\n'
                    '[dimensions]\nradius = 4\n', encoding="utf-8")
    theme = svg.Theme.open(path)
    paper = svg.themes.get("paper")
    back = theme.replace(palette={"primary": paper.palette.sources["primary"]}, dimensions={"radius": 8})
    assert back.to_toml() == 'extends = "paper"\n[palette]\naccent = "#ff0000"\n'
    unset = theme.replace(palette={"primary": None, "accent": None}, dimensions={"radius": None})
    assert unset.palette.primary == paper.palette.primary and unset.dimension("radius") == paper.dimension("radius")
    assert unset.to_toml() == 'extends = "paper"\n'
    unset.save(path)
    assert path.read_text(encoding="utf-8") == 'extends = "paper"\n'
    assert [entry.name for entry in tmp_path.iterdir()] == ["brand.toml"]


def test_a_failed_save_keeps_the_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    path = tmp_path / "brand.toml"
    path.write_text('extends = "paper"\n', encoding="utf-8")

    def broken(source: object, target: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", broken)
    with pytest.raises(OSError, match="disk full"):
        svg.themes.get("paper").replace(palette={"primary": "red"}).save(path)
    assert path.read_text(encoding="utf-8") == 'extends = "paper"\n'
    assert [entry.name for entry in tmp_path.iterdir()] == ["brand.toml"]
