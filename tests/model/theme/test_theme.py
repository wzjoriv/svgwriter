from __future__ import annotations

import threading

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError
from svgwriter.model.theme import Fonts, Palette

pytestmark = pytest.mark.pure

CODE_SHAPES = ("code.background", "code.highlight")
"""Code roles drawn as shapes, not text, though they inherit the ``code`` role's font."""

FAMILIES = ("default", "paper", "print", "mono", "brutalist", "dracula", "one", "sketch")
LOOKS: dict[str, svg.Theme] = {}
for _name in FAMILIES:
    for _scheme in ("light", "dark"):
        LOOKS.setdefault(svg.themes.get(_name).side(_scheme).label, svg.themes.get(_name).side(_scheme))
BUILTINS = tuple(LOOKS)
"""Every distinct look the built-in themes give, by label: Default, Default Dark, Paper, Noir, ..."""
AA_TEXT = 4.5
AA_LARGE_TEXT = 3.0
LARGE_TEXT_PX = 24.0


class TestPalette:
    def test_literals_references_and_functions(self) -> None:
        p = Palette({"ink": "black", "paper": "#ffffff", "edge": "{palette.ink}", "mid": lambda p: p.ink.mix(p.paper)})
        assert p.edge.hex == "#000000" and p["mid"].hex == "#808080"
        assert list(p) == ["ink", "paper", "edge", "mid"] and len(p) == 4

    def test_replace_rederives(self) -> None:
        p = Palette({"a": "red", "b": lambda p: p.a.darken(0.1)}).replace(a="blue")
        assert p.b.hex == svg.Color.from_string("blue").darken(0.1).hex

    @pytest.mark.parametrize(("sources", "message"), [
        ({"a": "{palette.missing}"}, "unknown reference"),
        ({"a": "{fonts.family}"}, "unknown reference"),
        ({"a": "{palette.b}", "b": "{palette.a}"}, "cycle: palette.a -> palette.b -> palette.a"),
        ({"a": lambda p: p.a}, "cycle"),
        ({"a": lambda p: p.nothing}, "unknown palette role"),
        ({"a": "not a color"}, "palette.a"),
    ])
    def test_errors(self, sources: dict[str, object], message: str) -> None:
        with pytest.raises(ThemeError, match=message):
            Palette(sources)  # type: ignore[arg-type]

    def test_attribute_access(self) -> None:
        p = Palette({"a": "red"})
        assert not hasattr(p, "b")
        with pytest.raises(AttributeError):
            _ = p._hidden
        assert p == Palette({"a": "#ff0000"}) and p != Palette({"a": "blue"})
        assert "a" in repr(p) and p.sources == {"a": "red"}


class TestFonts:
    def test_defaults_and_replace(self) -> None:
        fonts = Fonts().replace(monospace="Mono", weights={"light": 300})
        assert fonts.monospace == "Mono" and fonts.weights["light"] == 300 and fonts.weights["bold"] == 700
        assert fonts.lookup("family") == Fonts().family

    @pytest.mark.parametrize("path", ["sizes.huge", "nothing", "family.x"])
    def test_unknown_lookup(self, path: str) -> None:
        with pytest.raises(ThemeError, match="unknown font value"):
            Fonts().lookup(path)


class TestTheme:
    @pytest.mark.parametrize("name", BUILTINS)
    def test_builtins_resolve_every_role(self, name: str) -> None:
        theme = LOOKS[name]
        assert theme.label == name and set(svg.themes.list()) >= set(FAMILIES) and len(LOOKS) == 12
        for role in theme.roles:
            assert theme.style(role)

    @pytest.mark.parametrize("name", BUILTINS)
    def test_builtin_text_meets_wcag_aa(self, name: str) -> None:
        theme = LOOKS[name]
        p = theme.palette

        def contrast(a: svg.Color, b: svg.Color) -> float:
            low, high = sorted((a.luminance, b.luminance))
            return (high + 0.05) / (low + 0.05)

        for role in theme.roles:
            style = theme.style(role)
            if "font-family" not in style or role in CODE_SHAPES:
                continue
            if role in ("label", "chart.inside"):
                grounds = (p.primary,)
            elif role == "graph.label":
                grounds = (svg.Color(theme.style("graph.node")["fill"]), p.background)
            elif role.startswith("ui.") and role.endswith(".on"):
                grounds = (svg.Color(theme.style(role.removesuffix(".on"))["fill"]),)
            else:
                grounds = (p.background, p.surface)
            large = "font-size" in style and float(str(style["font-size"]).removesuffix("px")) >= LARGE_TEXT_PX
            for ground in grounds:
                assert contrast(svg.Color(style["fill"]), ground) >= (AA_LARGE_TEXT if large else AA_TEXT), (role, ground.hex)

    @pytest.mark.parametrize("name", BUILTINS)
    def test_builtin_themes_are_distinct(self, name: str) -> None:
        styles = {other: (LOOKS[other].style("title")["fill"].hex, LOOKS[other].palette.surface.hex)
                  for other in BUILTINS}
        assert list(styles.values()).count(styles[name]) == 1

    def test_immutable(self) -> None:
        with pytest.raises(AttributeError, match="immutable"):
            svg.themes.get("default").name = "x"  # type: ignore[misc]

    def test_derived_entries_follow_foreground(self) -> None:
        light = svg.themes.get("default")
        red = light.replace(palette={"foreground": "#ff0000"})
        assert red.palette.border != light.palette.border
        assert red.style("text")["fill"].hex == "#ff0000"

    def test_role_property_merge_and_function_roles(self) -> None:
        theme = svg.themes.get("default").replace(roles={
            "box": {"stroke-dasharray": "4 2"},
            "badge": lambda t: {"fill": t.palette.accent, "stroke": "{palette.border}"},
            "note": {"font": lambda t: f"{t.fonts.sizes['caption']}px serif"},
        })
        assert theme.style("box")["stroke-dasharray"] == "4 2" and theme.style("box")["stroke-width"] == "1px"
        assert theme.style("badge")["fill"] == theme.palette.accent
        assert theme.style("note")["font"] == "11.0px serif"

    def test_embedded_reference_and_alpha(self) -> None:
        theme = svg.themes.get("mono").replace(palette={"shade": lambda p: p.foreground.with_alpha(0.25)},
                                              roles={"shade": {"fill": "{palette.shade}", "filter": "url(#{fonts.sizes.text})"}})
        style = theme.style("shade")
        assert style["fill-opacity"] == 0.25 and style["filter"] == "url(#14.0)"

    @pytest.mark.parametrize(("roles", "message"), [
        ({"Bad Name": {}}, "invalid role name"),
        ({"x": {"fill": "{palette.nope}"}}, "roles.x.fill: unknown reference"),
        ({"x": {"fill": "{other.nope}"}}, "use {palette.name}"),
        ({"x": {"fill": "{fonts.sizes.nope}"}}, "unknown reference"),
        ({"x": {"fill": [1, 2]}}, "unsupported value"),
        ({"x": 3}, "expected a mapping"),
        ({"x": lambda t: t.nothing}, "roles.x"),
        ({"x": {"fill": lambda t: t.nothing}}, "roles.x.fill"),
    ])
    def test_role_errors(self, roles: dict[str, object], message: str) -> None:
        with pytest.raises(ThemeError, match=message):
            svg.themes.get("default").replace(roles=roles)  # type: ignore[arg-type]

    def test_css_and_unknown_role(self) -> None:
        theme = svg.themes.get("default")
        assert len(theme.to_css()) == len(theme.roles)
        assert [s for s, _ in theme.to_css(["dot", "box"])] == [".role-box", ".role-dot"]
        with pytest.raises(ThemeError, match="no role"):
            theme.to_css(["nope"])
        with pytest.raises(ThemeError, match="no role"):
            theme.style("nope")

    def test_of_and_equality(self) -> None:
        dark = svg.themes.get("default").dark
        assert svg.Theme.of(dark) is dark and svg.Theme.of("default").dark is dark
        with pytest.raises(KeyError, match="theme 'dark' is now theme='default', color_scheme='dark'"):
            svg.Theme.of("dark")
        with pytest.raises(TypeError):
            svg.Theme.of(3)  # type: ignore[arg-type]
        with pytest.raises(KeyError):
            svg.themes.get("nope")
        assert dark == dark.replace() and dark != svg.themes.get("default") and dark != "dark"
        assert repr(svg.themes.get("paper")) == "Theme('paper')"

    def test_custom_theme_from_scratch(self) -> None:
        palette = dict(svg.themes.get("default").palette.sources)
        theme = svg.Theme("site", palette, Fonts(family="Georgia"), roles={"hero": {"fill": "{palette.primary}"}})
        assert theme.style("text")["font-family"] == "Georgia" and "hero" in theme.roles


class TestContext:
    def test_nested_blocks(self) -> None:
        dark, paper = svg.themes.get("default").dark, svg.themes.get("paper")
        with dark:
            with paper:
                assert svg.Theme.current() is paper and svg.Document().theme is paper
            with dark:
                assert svg.Theme.current() is dark
            assert svg.Theme.current() is dark
        assert svg.Theme.current().name == "default"

    def test_threads_are_independent(self) -> None:
        seen: list[str] = []
        with svg.themes.get("default").dark:
            worker = threading.Thread(target=lambda: seen.append(svg.Theme.current().name))
            worker.start()
            worker.join()
        assert seen == ["default"]


class TestRobustness:
    def test_mapping_merges_over_a_function_role(self) -> None:
        theme = svg.themes.get("default").replace(roles={"box": lambda th: {"fill": th.palette.accent}})
        merged = theme.replace(roles={"box": {"stroke": "blue"}})
        assert str(merged.style("box")) == "fill:#fbbf24;stroke:blue"
        assert callable(merged.roles["box"].source)
        assert merged.replace(palette={"accent": "red"}).style("box")["fill"].hex == "#ff0000"

    def test_unknown_role_suggests_close_names(self) -> None:
        with pytest.raises(ThemeError, match="no role 'boxx'; did you mean 'box'"):
            svg.themes.get("default").style("boxx")
        with pytest.raises(ThemeError, match="did you mean 'box'"):
            svg.themes.get("default").to_css(["boxx"])

    def test_out_of_order_exit_raises_and_keeps_the_stack(self) -> None:
        outer, inner = svg.themes.get("default").dark, svg.themes.get("mono")
        outer.__enter__()
        inner.__enter__()
        try:
            with pytest.raises(ThemeError, match="out of order.*'mono'"):
                outer.__exit__(None, None, None)
            assert svg.Theme.current() is inner
        finally:
            inner.__exit__(None, None, None)
            outer.__exit__(None, None, None)
        assert svg.Theme.current().name == "default"

    def test_exit_without_enter_raises(self) -> None:
        with pytest.raises(ThemeError, match="not active"):
            svg.themes.get("default").dark.__exit__(None, None, None)


class TestTypeScale:
    def test_headings_follow_the_scale(self) -> None:
        theme = svg.themes.get("default")
        sizes = [float(theme.style(f"heading.{level}")["font-size"].rstrip("px")) for level in range(1, 7)]
        assert sizes == sorted(sizes, reverse=True)
        assert sizes[4] == 14 and sizes[0] == pytest.approx(14 * 1.25 ** 4, abs=1e-3)
        assert theme.style("body")["font-size"] == "14px" and theme.style("footnote")["font-size"] == "11.2px"

    def test_text_roles(self) -> None:
        theme = svg.themes.get("default")
        assert theme.style("quote")["font-style"] == "italic" and theme.style("quote")["fill"] == theme.palette.muted
        assert theme.style("link")["text-decoration"] == "underline"
        assert theme.style("heading.3")["font-weight"] == 700 and theme.style("list")["fill"] == theme.palette.foreground

    def test_replacing_the_scale_resizes_and_roles_override(self) -> None:
        theme = svg.themes.get("default").replace(fonts={"scale": {"base": 10, "ratio": 2}},
                                               roles={"heading.2": {"font-size": 99}})
        assert theme.fonts.scale == {"base": 10, "ratio": 2}
        assert theme.style("heading.1")["font-size"] == "160px" and theme.style("heading.2")["font-size"] == "99px"
        assert theme.style("heading.6")["font-size"] == "5px"

    @pytest.mark.parametrize("name", BUILTINS)
    def test_every_builtin_has_the_text_roles(self, name: str) -> None:
        theme = LOOKS[name]
        for role in ("body", "quote", "list", "link", "footnote", *(f"heading.{n}" for n in range(1, 7))):
            assert theme.style(role)["font-size"]

    def test_builtins_tune_the_ratio(self) -> None:
        assert svg.themes.get("print").fonts.scale["ratio"] == 1.2
        assert svg.themes.get("brutalist").fonts.scale["ratio"] == 1.333

    @pytest.mark.parametrize(("scale", "message"), [
        ({"step": 2}, "unknown type scale keys"),
        ({"ratio": 0}, "positive number"),
        ({"base": "big"}, "positive number"),
    ])
    def test_scale_errors(self, scale: dict[str, object], message: str) -> None:
        with pytest.raises(ThemeError, match=message):
            Fonts(scale=scale)  # type: ignore[arg-type]

    @pytest.mark.parametrize("name", ["heading.1", "level.2.b", "a.1_x"])
    def test_number_segments_in_role_names(self, name: str) -> None:
        theme = svg.themes.get("default").replace(roles={name: {"fill": "red"}})
        assert theme.style(name)["fill"] == "red"
        assert svg.Theme.class_name(name) == "role-" + name.replace(".", "-")

    @pytest.mark.parametrize("name", ["1heading", "heading..1", "heading.", "Heading.1"])
    def test_role_names_still_start_with_a_letter(self, name: str) -> None:
        with pytest.raises(ThemeError, match="invalid role name"):
            svg.themes.get("default").replace(roles={name: {}})
