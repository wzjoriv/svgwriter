from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError

LIGHT = svg.themes.get("default")


def _role(**properties: object) -> svg.Theme:
    return LIGHT.replace(roles={"x": {k.replace("_", "-"): v for k, v in properties.items()}})


class TestSafeValues:
    @pytest.mark.parametrize("value", ["red} svg{display:none", "red; display:none", "red</style>", "a/*b",
                                       "x*/", "@import url(x)", "a\\7d", "'open", "a\nb"])
    def test_values_cannot_break_out_of_the_declaration(self, value: str) -> None:
        with pytest.raises(ThemeError, match=r"roles\.x\.font-family: .* is not a safe CSS value"):
            _role(font_family=value)

    def test_breakout_is_a_value_error_naming_role_and_property(self) -> None:
        with pytest.raises(ValueError, match=r"roles\.x\.fill"):
            _role(fill="red} svg{display:none")

    def test_toml_values_are_checked(self) -> None:
        with pytest.raises(ThemeError, match="not a safe CSS value"):
            svg.Theme.from_toml('[roles.box]\nfont-family = "a} svg{display:none"\n')

    def test_quoted_families_still_work(self) -> None:
        assert str(_role(font_family="Georgia, 'Times New Roman', serif").style("x")) == (
            "font-family:Georgia, 'Times New Roman', serif")


class TestPaints:
    @pytest.mark.parametrize("value", ["#ff", "nocolor", "redd"])
    def test_invalid_colors_are_rejected(self, value: str) -> None:
        with pytest.raises(ThemeError, match=rf"roles\.x\.fill: '{value}' is not a color"):
            _role(fill=value)

    def test_close_color_names_are_suggested(self) -> None:
        with pytest.raises(ThemeError, match="did you mean 'red'"):
            _role(stroke="redd")

    @pytest.mark.parametrize("prop", ["stop-color", "flood-color", "lighting-color", "color"])
    def test_every_paint_property_is_checked(self, prop: str) -> None:
        with pytest.raises(ThemeError, match="is not a color"):
            LIGHT.replace(roles={"x": {prop: "#ff"}})

    def test_keywords_references_and_expressions_resolve_first(self) -> None:
        theme = _role(fill="currentColor", stroke="none", color="{palette.accent}",
                      flood_color="=mix({palette.primary}, white, 0.5)", stop_color="url(#g) red")
        assert theme.style("x")["fill"] == "currentColor" and theme.style("x")["color"].hex == "#fbbf24"

    def test_toml_colors_are_checked(self) -> None:
        with pytest.raises(ThemeError, match="'#ff' is not a color"):
            svg.Theme.from_toml('[roles.box]\nfill = "#ff"\n')


class TestPropertyNames:
    def test_typos_suggest_the_property(self) -> None:
        with pytest.raises(ThemeError, match=r"roles\.x\.fil: unknown property 'fil'; did you mean 'fill'"):
            _role(fil="red")

    def test_toml_typos_are_reported(self) -> None:
        with pytest.raises(ThemeError, match="unknown property 'strok'"):
            svg.Theme.from_toml('[roles.box]\nstrok = "red"\n')

    def test_role_geometry_and_presentation_properties_pass(self) -> None:
        assert _role(rx=4, paint_order="stroke", stroke_linecap="round").attributes("x") == {"rx": 4}


class TestEffectsAndMotion:
    @pytest.mark.parametrize("prop", ["transition", "animation", "transition-duration"])
    def test_motion_waits_for_its_own_key(self, prop: str) -> None:
        with pytest.raises(ThemeError, match=r"\[motion\]"):
            LIGHT.replace(roles={"x": {prop: "fill 1s"}})

    @pytest.mark.parametrize("value", ["drop_shadow", "glow", "blur(2px) shiny(3)"])
    def test_non_css_filters_point_to_effect(self, value: str) -> None:
        with pytest.raises(ThemeError, match="'effect' key"):
            _role(filter=value)

    @pytest.mark.parametrize("value", ["none", "url(#f)", "blur(2px)", "drop-shadow(1px 1px 2px black) grayscale(1)"])
    def test_css_filter_lists_are_allowed(self, value: str) -> None:
        assert _role(filter=value).style("x")["filter"] == value
