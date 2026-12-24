"""Role effects and role paints: checking the ``effect`` key and gradient or pattern fills, and theme files."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError

pytestmark = pytest.mark.pure

LIGHT = svg.themes.get("default")


def test_effect_by_name_or_table() -> None:
    theme = LIGHT.replace(roles={"box": {"effect": "drop_shadow"},
                                 "tile": {"fill": "{palette.surface}", "effect": {"name": "glow", "radius": 3}}})
    assert dict(theme.effect("box")) == {"name": "drop_shadow"}
    assert dict(theme.effect("tile")) == {"name": "glow", "radius": 3}
    assert theme.effect("line") is None
    assert "effect" not in theme.style("box")


@pytest.mark.parametrize(("roles", "message"), [
    ({"box": {"effect": "drop_shadw"}}, "unknown effect 'drop_shadw'; did you mean 'drop_shadow'"),
    ({"box": {"effect": {"name": "drop_shadow", "blurr": 2}}}, "has no option 'blurr'; did you mean 'blur'"),
    ({"box": {"effect": {"blur": 2}}}, "roles.box.effect: this table has no name key, so it looks like a child role"),
    ({"box": {"effect": {"name": 2}}}, "an effect table needs a name"),
    ({"box": {"effect": 3}}, "expected an effect name"),
    ({"box": {"effect": {"name": "glow", "color": "{palette.nope}"}}}, "unknown reference {palette.nope}"),
    ({"box": {"effect": "glow", "filter": "blur(2px)"}}, "either 'filter' or 'effect'"),
    ({"box": {"fill": {"gradient": "thme"}}}, "unknown gradient 'thme'; did you mean 'theme'"),
    ({"box": {"fill": {"pattern": "dot"}}}, "unknown pattern 'dot'; did you mean 'dots'"),
    ({"box": {"fill": {"angle": 90}}}, "roles.box.fill: this table has no gradient or pattern key, so it looks like a "
                                       "child role; but 'fill' is a reserved role key"),
    ({"box": {"fill": {"gradient": "theme", "pattern": "dots"}}}, "a paint table names one preset"),
    ({"box": {"fill": {"gradient": "theme", "angel": 90}}}, "has no option 'angel'; did you mean 'angle'"),
    ({"box": {"fill": {"gradient": "theme", "start": [1, 2]}}}, "unsupported option value"),
    ({"box": {"fill": svg.circle(0, 0, 1)}}, "a gradient or a pattern, not <circle>"),
])
def test_bad_specs_name_the_role(roles: dict, message: str) -> None:
    with pytest.raises(ThemeError, match=message.replace("(", r"\(").replace("{", r"\{").replace("}", r"\}")):
        LIGHT.replace(roles=roles)


@pytest.mark.parametrize(("text", "where", "example"), [
    ("[roles.box.fill]\nstroke = 'red'\n", "roles.box.fill", '{gradient = "theme"}'),
    ("[roles.box.stroke.hover]\nfill = 'red'\n", "roles.box.stroke", '{gradient = "theme"}'),
    ("[roles.box.effect]\nblur = 2\n", "roles.box.effect", '{name = "drop_shadow"}'),
    ("[roles.box.path_effect]\ndeviation = 2\n", "roles.box.path_effect", '{name = "roughen"}'),
])
def test_reserved_keys_cannot_be_child_roles(text: str, where: str, example: str) -> None:
    with pytest.raises(ThemeError) as caught:
        svg.Theme.from_toml(text)
    message = str(caught.value)
    assert message.startswith(f"{where}: this table has no ") and "so it looks like a child role" in message
    assert f"like {example}." in message
    assert message.endswith("The reserved keys are 'effect', 'path-effect', 'path_effect', 'fill', 'stroke'; give the "
                            "child role another name")


def test_effect_none_drops_an_inherited_effect() -> None:
    soft = LIGHT.replace(roles={"box": {"effect": "drop_shadow"}})
    assert soft.replace(roles={"box": {"effect": "none"}}).effect("box") is None


def test_paints_become_role_urls() -> None:
    theme = LIGHT.replace(roles={"tile": {"fill": {"gradient": "theme", "angle": 90}, "stroke": {"pattern": "dots"}}})
    style = theme.style("tile")
    assert style["fill"] == "url(#role-tile-fill)" and style["stroke"] == "url(#role-tile-stroke)"


def test_paint_element_in_python() -> None:
    paint = svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue"))
    assert LIGHT.replace(roles={"tile": {"fill": paint}}).style("tile")["fill"] == "url(#role-tile-fill)"


def test_hover_styles_reject_effects_and_paints() -> None:
    from svgwriter.model.theme.sheet import themed_properties

    with pytest.raises(ThemeError, match="belongs in a theme role"):
        themed_properties(LIGHT, "hover", {"effect": "{palette.x}"})


def test_equality_sees_effects_and_motion() -> None:
    assert LIGHT.replace(roles={"box": {"effect": "glow"}}) != LIGHT
    assert LIGHT.replace(motion={"duration": 2}) != LIGHT
    assert LIGHT.replace(roles={"box": {"effect": "glow"}}) == LIGHT.replace(roles={"box": {"effect": "glow"}})


TOML = '''# brand
name = "brand"
extends = {theme = "default", color_scheme = "dark"}

[motion]
duration = 0.5   # snappy
easing = "ease-out"

[roles.tile]
fill = {gradient = "theme", angle = 90}   # soft
effect = {name = "drop_shadow", blur = 4, animate = false}

[roles.tile.hover]
fill = "{palette.accent}"
'''


def test_toml_reads_effects_paints_motion_and_states() -> None:
    theme = svg.Theme.from_toml(TOML.replace(", animate = false", ""))
    assert dict(theme.effect("tile")) == {"name": "drop_shadow", "blur": 4}
    assert theme.style("tile")["fill"] == "url(#role-tile-fill)"
    assert theme.style("tile.hover")["fill"] == theme.palette.accent
    assert theme.motion["duration"] == 0.5 and theme.motion["easing"] == "ease-out"


def test_toml_round_trip_keeps_comments() -> None:
    text = TOML.replace(", animate = false", "")
    theme = svg.Theme.from_toml(text)
    assert theme.to_toml() == text
    edited = theme.replace(motion={"stagger": 0.1}, roles={"tile": {"effect": "none"}}).to_toml()
    assert "duration = 0.5   # snappy" in edited and "stagger = 0.1" in edited
    assert 'effect = "none"' in edited and "fill = {gradient = \"theme\", angle = 90}   # soft" in edited
    assert svg.Theme.from_toml(edited).effect("tile") is None


def test_toml_writes_new_specs_as_inline_tables() -> None:
    theme = LIGHT.replace(name="x", roles={"box": {"effect": {"name": "drop_shadow", "blur": 2},
                                                  "stroke": {"pattern": "dots"}}})
    text = theme.to_toml()
    assert 'effect = {name = "drop_shadow", blur = 2}' in text and 'stroke = {pattern = "dots"}' in text
    assert svg.Theme.from_toml(text) == theme


def test_toml_bool_options_and_unknown_motion_keys() -> None:
    theme = svg.Theme.from_toml(TOML.replace('name = "drop_shadow", blur = 4', 'name = "neon"'))
    assert dict(theme.effect("tile")) == {"name": "neon", "animate": False}
    with pytest.raises(ThemeError, match="motion: unknown key 'stager'; did you mean 'stagger'"):
        svg.Theme.from_toml("[motion]\nstager = 1\n")


def test_paint_elements_cannot_be_saved() -> None:
    theme = LIGHT.replace(name="x", roles={"tile": {"fill": svg.RadialGradient(svg.Stop(0, "red"))}})
    with pytest.raises(ThemeError, match="cannot be written to a theme file"):
        theme.to_toml()
