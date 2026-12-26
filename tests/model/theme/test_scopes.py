"""Theme scopes: a part of a drawing in another theme or one side of the theme, in every output."""

from __future__ import annotations

import copy
import re
import zlib
from pathlib import Path

import pytest

import vecscript as vs
from vecscript._internal._pictured import notebook_markup
from vecscript.errors import ThemeError
from vecscript.model.theme.scopes import SCOPE_MARKER, find_scopes

DARK = vs.themes.get("default").dark
LIGHT = vs.themes.get("default")


def card(**scope: object) -> vs.Group:
    """A box, a caption and plain text in a group that opens a scope with *scope*."""
    return vs.group(vs.rect(0, 0, 100, 60).as_role("box"), vs.text("note", x=8, y=40).as_role("caption"),
                     vs.text("plain", x=8, y=20), **scope)  # type: ignore[arg-type]


def page(*content: vs.Element, theme: str | vs.Theme = "default", color_scheme: str | None = None) -> vs.Document:
    doc = vs.Document(240, 160, theme=theme, color_scheme=color_scheme)
    doc.rect(0, 0, 240, 160).as_role("background")
    for element in content:
        doc.add(element)
    return doc


def scoped_rules(out: str) -> str:
    sheet = out.split('id="vecscript-theme"', 1)[1].split("</style>", 1)[0]
    return sheet.partition(SCOPE_MARKER)[2]


class TestElementApi:
    def test_theme_and_color_scheme_are_read_back(self) -> None:
        group = vs.group(theme="paper", color_scheme="dark")
        assert group.theme is vs.themes.get("paper") and group.color_scheme == "dark"
        group.theme, group.color_scheme = None, "auto"
        assert group.theme is None and group.color_scheme == "auto"
        assert vs.text("x").theme is None and vs.text("x").color_scheme == "auto"

    def test_unknown_values_suggest_the_right_ones(self) -> None:
        with pytest.raises(ThemeError, match="did you mean 'paper'"):
            vs.group(theme="papr")
        with pytest.raises(ValueError, match="did you mean 'dark'"):
            vs.group(color_scheme="drak")
        with pytest.raises(TypeError, match="a Theme, a registered theme name or None"):
            vs.group().theme = 3  # type: ignore[assignment]

    def test_copies_share_the_theme(self) -> None:
        brand = LIGHT.replace(name="brand", palette={"primary": "#ff6600"})
        group = vs.group(theme=brand)
        assert group.clone().theme is brand and copy.deepcopy(group).theme is brand

    def test_a_role_only_the_scope_theme_has_is_accepted_early(self) -> None:
        extra = LIGHT.replace(name="extra", roles={"badge": {"fill": "red"}})
        doc = page()
        group = doc.add(vs.group(theme=extra))
        dot = group.add(vs.circle(5, 5, 4)).as_role("badge")
        assert "role-badge" in dot.classes
        with pytest.raises(ThemeError, match="no role 'badge'"):
            doc.circle(1, 1, 1).as_role("badge")


class TestSides:
    @pytest.mark.parametrize(("name", "light", "dark"), [
        ("default", "Default", "Default Dark"), ("paper", "Paper", "Noir"), ("dracula", "Alucard", "Dracula"),
        ("one", "One Light", "One Dark"), ("mono", "Mono", "Default Dark"), ("sketch", "Sketch", "Default Dark"),
        ("print", "Print", "Default Dark"), ("brutalist", "Brutalist", "Default Dark"),
    ])
    def test_built_in_themes_have_both_sides(self, name: str, light: str, dark: str) -> None:
        theme = vs.themes.get(name)
        assert (theme.side("light").label, theme.side("dark").label) == (light, dark)
        assert theme.side("light").side("dark") is theme.side("dark")
        assert theme.side("dark").dimensions == theme.dimensions

    @pytest.mark.parametrize(("name", "family", "scheme"), [
        ("light", "default", None), ("dark", "default", "dark"), ("noir", "paper", "dark"),
        ("alucard", "dracula", "light"), ("one-light", "one", None), ("one-dark", "one", "dark"),
    ])
    def test_removed_names_say_what_they_are_now(self, name: str, family: str, scheme: str | None) -> None:
        expected = f"theme='{family}'" + (f", color_scheme='{scheme}'" if scheme else "")
        with pytest.raises(vs.errors.UnknownNameError, match=f"theme '{name}' is now {expected}"):
            vs.themes.get(name)
        with pytest.raises(vs.errors.UnknownNameError, match=f"is now {expected}"):
            vs.Document(theme=name)

    def test_a_pairing_decides_and_its_theme_is_the_light_side(self) -> None:
        duo = vs.themes.get("mono").replace(dark="dracula")
        assert duo.side("dark").label == "Dracula" and duo.side("light") is duo

    def test_variants_find_counterparts_through_what_they_extend(self) -> None:
        vamp, alucard = vs.themes.get("dracula").replace(name="vamp").side("light"), vs.themes.get("dracula").light
        assert vamp.label == "Vamp Light" and alucard.label == "Alucard"
        assert vamp.palette.background.hex == alucard.palette.background.hex
        assert vamp.palette.primary.hex == alucard.palette.primary.hex

    def test_only_light_and_dark(self) -> None:
        with pytest.raises(ValueError, match="'light' or 'dark'"):
            LIGHT.side("auto")


class TestSheet:
    def test_a_dark_scope_styles_its_roles_and_ink_from_the_dark_theme(self) -> None:
        out = page(card(color_scheme="dark")).to_string()
        rules = scoped_rules(out)
        assert f".theme-default-dark.theme-default-dark.role-box {{ fill:{DARK.palette.surface.hex}" in rules
        assert f".theme-default-dark.theme-default-dark.role-scope {{ fill:{DARK.palette.foreground.hex};color:" in rules
        assert '<g vecscript:color-scheme="dark" class="role-scope theme-default-dark">' in out
        assert f".theme-default-dark.theme-default-dark.role-lettering {{ fill:{DARK.palette.foreground.hex} }}" in rules
        assert 'class="role-box theme-default-dark"' in out
        assert '<text x="8" y="20" class="role-lettering theme-default-dark">plain</text>' in out
        assert f".role-box {{ fill:{LIGHT.palette.surface.hex}" in out

    def test_writing_leaves_the_tree_as_it_was(self) -> None:
        group = card(color_scheme="dark")
        doc = page(group)
        before = [dict(node.attributes) for node in doc.root.iter()]
        doc.to_string()
        assert [dict(node.attributes) for node in doc.root.iter()] == before

    def test_a_fill_reaching_the_scope_keeps_its_ink(self) -> None:
        out = page(card(color_scheme="dark", fill="tomato")).to_string()
        assert "role-scope" not in out.split("</style>")[1]

    def test_nested_scopes_take_the_nearest(self) -> None:
        inner = card(theme="paper")
        outer = vs.group(vs.rect(0, 0, 10, 10).as_role("box"), inner, color_scheme="dark")
        doc = page(outer)
        out = doc.to_string()
        scopes = find_scopes(LIGHT, None, doc.root)
        assert [scope.theme.label for scope in scopes] == ["Default Dark", "Noir"]  # the inner one keeps the outer side
        assert 'class="role-box theme-noir"' in out and 'class="role-box theme-default-dark"' in out

    def test_a_scope_showing_what_is_around_adds_nothing(self) -> None:
        doc = page(card(color_scheme="light"), card(theme="default"))
        assert SCOPE_MARKER not in doc.to_string() and "theme-" not in doc.to_string()

    def test_a_light_scope_in_a_dark_document(self) -> None:
        out = page(card(color_scheme="light"), theme=DARK).to_string()
        assert f".theme-default.theme-default.role-box {{ fill:{LIGHT.palette.surface.hex}" in out

    def test_a_role_the_scope_theme_lacks_keeps_the_document_style(self) -> None:
        brand = LIGHT.replace(name="brand", roles={"badge": {"fill": "#ff6600"}})
        out = page(vs.group(vs.circle(5, 5, 4).as_role("badge"), color_scheme="dark"), theme=brand).to_string()
        assert ".role-badge { fill:#ff6600 }" in out and "theme-default-dark.role-badge" not in out

    def test_a_role_no_theme_has_names_both(self) -> None:
        doc = page(vs.group(vs.circle(5, 5, 4).add_class("role-badge"), color_scheme="dark"))
        with pytest.raises(ThemeError, match="no role 'badge'"):
            doc.to_string()

    def test_a_paired_scope_follows_the_viewer_when_the_document_does(self) -> None:
        duo = vs.themes.get("mono").replace(name="duo", dark="dracula")
        plain = page(card(theme=duo)).to_string()
        assert "prefers-color-scheme" not in plain and "theme-duo-auto" not in plain
        out = page(card(theme=duo), color_scheme="auto").to_string()
        rules = scoped_rules(out)
        assert ".theme-duo-auto.theme-duo-auto.role-box {" in rules
        assert "@media (prefers-color-scheme: dark) {\n.theme-duo-auto.theme-duo-auto.role-box" in rules
        assert "body.vscode-dark .theme-duo-auto.theme-duo-auto.role-box" in rules

    def test_the_document_color_scheme_takes_the_counterpart(self) -> None:
        doc = page(vs.rect(0, 0, 10, 10).as_role("box"))
        doc.color_scheme = "dark"
        assert f".role-box {{ fill:{DARK.palette.surface.hex}" in doc.to_string()


class TestEffects:
    def test_role_effects_in_a_scope_use_its_colors(self) -> None:
        out = page(vs.group(vs.rect(10, 10, 80, 40).as_role("card"), color_scheme="dark")).to_string()
        assert ".theme-default-dark.theme-default-dark.role-filter-shadow" in out
        assert "role-filter-shadow theme-default-dark" in out

    def test_path_effects_follow_the_scope(self) -> None:
        doc = page(vs.group(vs.rect(10, 10, 80, 40).as_role("box"), theme="sketch"), vs.rect(100, 10, 80, 40).as_role("box"))
        out = doc.to_string()
        assert out.count("<path") == 1 and out.count("<rect") == 2

    def test_role_paints_get_the_scope_ids(self) -> None:
        banner = DARK.replace(name="banner", roles={"box": {"fill": {"gradient": "theme", "angle": 90}}})
        out = page(vs.group(vs.rect(0, 0, 10, 10).as_role("box"), theme=banner)).to_string()
        assert 'id="theme-banner-role-box-fill"' in out and "fill:url(#theme-banner-role-box-fill)" in out


class TestOutputs:
    def test_images_draw_the_scope(self) -> None:
        doc = page(vs.group(vs.rect(20, 20, 100, 80).as_role("box"), vs.rect(40, 40, 20, 20),
                             color_scheme="dark"))
        pixels = doc.rasterize()
        assert vs.Color(tuple(pixels[30, 100][:3])).hex == DARK.palette.surface.hex  # type: ignore[arg-type]
        assert vs.Color(tuple(pixels[50, 50][:3])).hex == DARK.palette.foreground.hex  # type: ignore[arg-type]
        assert vs.Color(tuple(pixels[120, 200][:3])).hex == LIGHT.palette.background.hex  # type: ignore[arg-type]

    def test_pdf_paints_the_scope(self, tmp_path: Path) -> None:
        doc = page(vs.group(vs.rect(20, 20, 100, 80).as_role("box"), color_scheme="dark"))
        path = tmp_path / "scoped.pdf"
        doc.save(path)
        data = path.read_bytes()
        streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S)
        text = b"".join(zlib.decompress(stream) if stream[:1] == b"x" else stream for stream in streams).decode("latin-1")
        fill = " ".join(f"{round(channel, 4):g}".removeprefix("0") for channel in DARK.palette.surface.rgb[:3])
        assert f"{fill} rg" in text

    def test_notebook_viewers_without_sheets_get_the_scope_as_attributes(self) -> None:
        markup = notebook_markup(page(card(color_scheme="dark")).to_string())
        assert f'fill="{DARK.palette.surface.hex}"' in markup and f'fill="{DARK.palette.foreground.hex}"' in markup

    def test_a_nested_document_keeps_its_scope_inline(self) -> None:
        inner = page(card(color_scheme="dark"))
        outer = vs.Document(400, 300)
        outer.add(inner)
        out = outer.to_string()
        assert "theme-default-dark" not in out and DARK.palette.surface.hex in out


class TestFiles:
    def test_a_saved_scope_opens_again(self, tmp_path: Path) -> None:
        doc = page(card(color_scheme="dark"), card(theme="paper"))
        path = tmp_path / "scoped.svg"
        doc.save(path)
        opened = vs.Document.open(path)
        groups = [node for node in opened.root.iter() if node.tag == "g"]
        assert opened.theme.name == "default"
        assert [(group.color_scheme, group.theme and group.theme.name) for group in groups] == [
            ("dark", None), ("auto", "paper")]
        assert all(not name.startswith("theme-") and name != "role-scope"
                   for node in opened.root.iter() for name in str(node.attributes.get("class", "")).split())
        assert opened.to_string() == doc.to_string()

    def test_an_unregistered_scope_theme_opens_with_its_look(self) -> None:
        brand = DARK.replace(name="brand-night", palette={"surface": "#203040"})
        doc = page(card(theme=brand))
        opened = vs.Document.from_string(doc.to_string())
        group = next(node for node in opened.root.iter() if node.tag == "g")
        assert group.theme is not None and group.theme.name == "brand-night"
        assert ".role-box { fill:#203040" in opened.to_string()


def test_shown_theme_follows_scopes_then_the_document_then_the_theme_in_effect():
    loose = vs.text("alone")
    assert loose.shown_theme is vs.themes.default
    with vs.themes.get("one"):
        assert loose.shown_theme is vs.themes.get("one")
    doc = vs.Document(100, 100, theme="paper", color_scheme="dark")
    outer = doc.group(theme="dracula")
    inner = outer.group(color_scheme="light")
    leaf = inner.add(vs.rect(0, 0, 1, 1))
    assert doc.root.shown_theme.label == "Noir" and outer.shown_theme.label == "Dracula"
    assert leaf.shown_theme is vs.themes.get("dracula").side("light")
    doc.color_scheme = "auto"
    assert doc.root.shown_theme is vs.themes.get("paper").side("light")
    assert leaf.theme is None and leaf.color_scheme == "auto"


def test_a_component_draws_in_the_side_a_scope_around_it_shows() -> None:
    seen: list[str] = []

    @vs.component("test.side_probe")
    class Probe(vs.Group):
        size: float = 4

        def draw(self) -> vs.Element:
            seen.append(vs.Theme.current().label)
            return vs.rect(0, 0, self.size, self.size)

    try:
        doc = vs.Document(theme="sketch")
        panel = doc.group(color_scheme="dark")
        probe = panel.add(Probe())
        probe.size = 6
        seen.clear()
        doc.to_string()
        assert seen and set(seen) == {probe.shown_theme.label} == {"Default Dark"}
        panel.color_scheme = "light"
        doc.to_string()
        assert seen[-1] == probe.shown_theme.label == "Sketch"
    finally:
        vs.registry.component.unregister("test.side_probe")


def test_a_dark_scoped_mockup_measures_in_the_theme_it_shows_and_reopens_as_drawn() -> None:
    doc = vs.Document(theme="sketch")
    terminal = doc.add(vs.mockups.Terminal(color_scheme="dark"))
    alone = vs.Document(theme="default", color_scheme="dark").add(vs.mockups.Terminal())
    assert terminal.shown_theme.label == "Default Dark"
    assert terminal.bbox == alone.bbox
    text = doc.to_string()
    assert 'vecscript:component="mockups.terminal"' in text
    reopened = next(iter(vs.Document.from_string(text).find_all(vs.mockups.Terminal)))
    assert reopened.bbox == terminal.bbox


def _scoped_captions() -> tuple[vs.Document, dict[str, vs.Element]]:
    doc = vs.Document(120, 120, theme="sketch")
    outside = doc.text("a", x=0, y=10).as_role("caption")
    panel = doc.group(color_scheme="dark")
    dark = panel.add(vs.text("b", x=0, y=30).as_role("caption"))
    card = panel.add(vs.group(color_scheme="light"))
    light = card.add(vs.text("c", x=0, y=50).as_role("caption"))
    chip = card.add(vs.group(color_scheme="dark"))
    inner = chip.add(vs.text("d", x=0, y=70).as_role("caption"))
    themed = doc.group(theme="dracula").add(vs.text("e", x=0, y=90).as_role("caption"))
    for name, element in (("outside", outside), ("dark", dark), ("light", light), ("inner", inner), ("themed", themed)):
        element.id = name
    return doc, {"outside": outside, "dark": dark, "light": light, "inner": inner, "themed": themed}


def _caption_alone(theme: str, scheme: str | None) -> vs.Element:
    return vs.Document(120, 120, theme=theme, color_scheme=scheme).text("b", x=0, y=30).as_role("caption")


def test_computed_styles_come_from_the_side_the_nearest_scope_shows() -> None:
    _, found = _scoped_captions()
    family = {name: element.computed("font-family") for name, element in found.items()}
    assert family["outside"] == family["light"] == _caption_alone("sketch", None).computed("font-family")
    assert family["dark"] == family["inner"] == _caption_alone("default", "dark").computed("font-family")
    assert family["themed"] == _caption_alone("dracula", None).computed("font-family")
    assert found["dark"].bbox == _caption_alone("default", "dark").bbox


def test_computed_styles_match_the_written_file_in_and_out_of_scopes() -> None:
    doc, found = _scoped_captions()
    written = vs.io.parse(doc.to_string())
    for name, element in found.items():
        reopened = written.get_element_by_id(name)
        assert reopened is not None
        for prop in ("font-family", "font-size", "fill"):
            assert element.computed(prop) == reopened.computed(prop), (name, prop)


def test_outside_any_scope_the_tree_rules_style_the_element() -> None:
    from vecscript.model.attributes.rules import rules_for, rules_of

    doc, found = _scoped_captions()
    assert rules_for(found["outside"]) is rules_of(doc.root)
    assert rules_for(found["light"]) is rules_of(doc.root)
    assert rules_for(found["dark"]) is rules_for(found["inner"]) is not rules_of(doc.root)


def test_a_value_inherited_from_outside_a_scope_keeps_the_document_styles() -> None:
    doc = vs.Document(60, 60, theme="sketch")
    outer = doc.group().as_role("caption")
    plain = outer.add(vs.group(color_scheme="dark")).add(vs.text("x", x=0, y=20))
    assert plain.computed("font-family") == outer.computed("font-family") == \
        _caption_alone("sketch", None).computed("font-family")


def test_a_scope_change_restyles_what_is_inside() -> None:
    doc, found = _scoped_captions()
    panel = found["dark"].parent
    assert panel is not None
    panel.color_scheme = None
    assert found["dark"].computed("font-family") == found["outside"].computed("font-family")
    assert found["inner"].computed("font-family") == _caption_alone("default", "dark").computed("font-family")
