from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError

LIGHT = svg.themes.get("default")
DARK = LIGHT.dark
PAIRED = svg.themes.get("print").replace(name="duo", dark="paper")
DARK_BG = "#111827"


def _document(theme: svg.Theme = LIGHT, color_scheme: str | None = "auto") -> svg.Document:
    doc = svg.Document(40, 20, theme=theme, color_scheme=color_scheme)
    doc.rect(0, 0, 40, 20).as_role("background")
    doc.circle(10, 10, 5).as_role("shape")
    return doc


def test_every_builtin_family_has_both_sides() -> None:
    assert DARK is not None and DARK.label == "Default Dark" and DARK.is_dark and DARK.light is LIGHT
    assert DARK.palette.background.hex == DARK_BG and LIGHT.side("dark") is DARK and DARK.side("dark") is DARK
    assert svg.themes.get("paper").side("dark").label == "Noir"
    assert svg.themes.get("dracula").is_dark and svg.themes.get("dracula").side("light").label == "Alucard"
    assert svg.themes.get("dracula").dark is svg.themes.get("dracula") and svg.themes.get("dracula").light.label == "Alucard"
    assert DARK.dark is DARK and LIGHT.light is LIGHT
    assert (svg.themes.get("one").label, svg.themes.get("one").dark.label) == ("One Light", "One Dark")
    assert svg.themes.get("mono").side("dark").label == "Default Dark"


def test_pairing_forms() -> None:
    assert PAIRED.dark.label == "Noir"
    assert PAIRED.dark.dimensions == PAIRED.dimensions
    soft = svg.Theme("soft", dark={"palette": {"background": "#2b2620"}})
    assert soft.dark.palette.background.hex == "#2b2620" and soft.dark.dark is soft.dark
    assert soft.replace(palette={"primary": "red"}).dark.palette.primary.hex == "#ff0000"
    noir = svg.themes.get("paper").replace(dark={"palette": {"background": "#2b2620"}})
    assert noir.dark.palette.background.hex == "#2b2620" and noir.dark.label == "Noir"
    assert noir.replace(palette={"primary": "red"}).dark.palette.primary.hex == noir.dark.palette.primary.hex
    assert PAIRED.replace(dark="none").dark is DARK and PAIRED.replace(name="x").dark is PAIRED.dark
    assert PAIRED != svg.themes.get("print") and PAIRED == svg.themes.get("print").replace(name="duo", dark="paper")


def test_pairing_errors_suggest() -> None:
    with pytest.raises(ThemeError, match="dark: unknown theme 'papr'; did you mean 'paper'"):
        LIGHT.replace(dark="papr")
    with pytest.raises(ThemeError, match="dark: unknown key 'palete'; did you mean 'palette'"):
        LIGHT.replace(dark={"palete": {}})
    with pytest.raises(ThemeError, match="dark.dimensions: a dark side keeps the dimensions"):
        svg.Theme.from_toml("[dark.dimensions]\nradius = 2\n")


def test_the_theme_shows_as_it_is_unless_a_side_is_chosen() -> None:
    plain = _document(color_scheme=None)
    assert plain.color_scheme is None and "prefers-color-scheme" not in plain.to_string()
    assert DARK_BG not in plain.to_string()
    dark = _document(color_scheme="dark").to_string()
    assert "prefers-color-scheme" not in dark and DARK_BG in dark
    assert "prefers-color-scheme" not in _document(svg.themes.get("dracula"), None).to_string()


def test_auto_has_the_media_query_and_notebook_hosts() -> None:
    text = _document().to_string()
    light, media = text.index(".role-background { fill:#ffffff"), text.index("@media (prefers-color-scheme: dark) {")
    assert light < media and f".role-background {{ fill:{DARK_BG} }}" in text[media:]
    assert 'body.vscode-dark .role-background, body[data-jp-theme-light="false"] .role-background' in text
    assert 'body.vscode-light .role-shape, body[data-jp-theme-light="true"] .role-shape { fill:#0f766e }' in text


def test_notebook_output_keeps_the_query_over_light_attributes() -> None:
    markup = _document()._repr_svg_()
    assert "@media (prefers-color-scheme: dark)" in markup and 'fill="#ffffff"' in markup
    assert f"_role-background {{ fill:{DARK_BG} }}" in markup


def test_raster_picks_light_unless_dark_is_chosen() -> None:
    doc = _document()
    assert [round(float(c) * 255) for c in doc.rasterize()[1, 1, :3]] == [255, 255, 255]
    doc.color_scheme = "dark"
    assert [round(float(c) * 255) for c in doc.rasterize()[1, 1, :3]] == [0x11, 0x18, 0x27]
    assert "prefers-color-scheme" not in doc.to_string() and DARK_BG in doc.to_string()
    doc.color_scheme = "light"
    assert "prefers-color-scheme" not in doc.to_string() and DARK_BG not in doc.to_string()
    with pytest.raises(ValueError, match="did you mean 'dark'"):
        doc.color_scheme = "drak"


def test_files_round_trip_the_pairing() -> None:
    assert 'dark = "paper"' in PAIRED.to_toml() and svg.Theme.from_toml(PAIRED.to_toml()) == PAIRED
    custom = LIGHT.replace(name="duo", dark={"label": "Duo Night", "palette": {"background": "#000000"},
                                             "roles": {"line": {"stroke-width": 3}}})
    text = custom.to_toml()
    assert '[dark.palette]\nbackground = "#000000"' in text and "[dark.roles.line]" in text
    assert 'label = "Duo Night"' in text and svg.Theme.from_toml(text) == custom
    assert svg.Theme.from_toml(text).dark.label == "Duo Night"
    with pytest.raises(ThemeError, match="dark: unknown key 'role'; did you mean 'roles'"):
        svg.Theme.from_toml("[dark.role.box]\nfill = 'red'\n")


def test_reopened_drawing_keeps_its_light_side() -> None:
    text = _document().to_string()
    reopened = svg.Document(root=svg.io.parse(text))
    assert str(reopened.theme.style("shape")["fill"]) == "#0f766e"
    assert "prefers-color-scheme" not in reopened.to_string()


def test_dark_side_from_changes_rasterizes_with_its_own_colors() -> None:
    duo = svg.themes.get("paper").replace(dark={"palette": {"primary": "#e0a37a"}})
    doc = svg.Document(20, 20, theme=duo)
    doc.rect(0, 0, 20, 20).as_role("shape")
    doc.color_scheme = "dark"
    assert [round(float(c) * 255) for c in doc.rasterize()[10, 10, :3]] == [0xE0, 0xA3, 0x7A]
    doc.color_scheme = "auto"
    assert [round(float(c) * 255) for c in doc.rasterize()[10, 10, :3]] == [0x8C, 0x4A, 0x2F]
