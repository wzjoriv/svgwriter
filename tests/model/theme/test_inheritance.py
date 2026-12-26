"""Nested role mappings, dotted roles inheriting from their parents, and where a role's values come from."""

from __future__ import annotations

import re
import zipfile
import zlib
from pathlib import Path

import pytest

import vecscript as vs
from vecscript.errors import ThemeError

LIGHT = vs.themes.get("default")
MAN = {"man": {"stroke": "#000000", "stroke-width": 2,
               "head": {"fill": "#d2b48c", "smile": {"stroke": "#ff0000"}}}}


def test_nested_dicts_become_dotted_roles() -> None:
    theme = LIGHT.replace(roles=MAN)
    assert {"man", "man.head", "man.head.smile"} <= set(theme.roles)
    assert "head" not in theme.style("man")
    assert dict(theme.roles["man"].source) == {"stroke": "#000000", "stroke-width": 2}


def test_nested_and_dotted_spellings_agree() -> None:
    nested = vs.Theme("a", LIGHT.palette, roles=MAN)
    dotted = vs.Theme("a", LIGHT.palette, roles={
        "man": {"stroke": "#000000", "stroke-width": 2}, "man.head": {"fill": "#d2b48c"},
        "man.head.smile": {"stroke": "#ff0000"}})
    assert nested == dotted


@pytest.mark.parametrize(("role", "expected"), [
    ("man", "stroke:#000000;stroke-width:2px"),
    ("man.head", "stroke:#000000;stroke-width:2px;fill:#d2b48c"),
    ("man.head.smile", "stroke:#ff0000;stroke-width:2px;fill:#d2b48c"),
])
def test_dotted_roles_inherit_at_any_depth(role: str, expected: str) -> None:
    assert str(LIGHT.replace(roles=MAN).style(role)) == expected


def test_missing_middle_parent_is_skipped() -> None:
    theme = LIGHT.replace(roles={"tree": {"fill": "#00ff00"}, "tree.trunk.bark": {"stroke": "#8b4513"}})
    assert theme.roles["tree.trunk.bark"].chain == ("tree", "tree.trunk.bark")
    assert theme.style("tree.trunk.bark")["fill"] == "#00ff00"


def test_parent_with_only_children_adds_no_role() -> None:
    theme = LIGHT.replace(roles={"ghost": {"eye": {"fill": "#000000"}}})
    assert "ghost" not in theme.roles and "ghost.eye" in theme.roles


def test_replace_nested_merges_into_standard_child() -> None:
    theme = LIGHT.replace(roles={"arrow": {"stroke-width": 3, "head": {"fill": "#ff0000"}}})
    head = theme.roles["arrow.head"]
    assert head.style["fill"] == "#ff0000" and head.style["stroke-width"] == "3px"
    assert head.origins["stroke-width"] == "arrow" and head.origins["fill"] == "arrow.head"


def test_effects_and_paints_are_style_not_children() -> None:
    theme = LIGHT.replace(roles={"tile": {"effect": {"name": "drop_shadow", "blur": 3},
                                          "fill": {"gradient": "theme"}, "badge": {"stroke": "#ff0000"}}})
    assert "tile.effect" not in theme.roles and "tile.fill" not in theme.roles
    assert theme.effect("tile.badge") == theme.effect("tile")
    assert theme.style("tile.badge")["fill"] == "url(#role-tile-badge-fill)"
    assert theme.roles["tile.badge"].origins["effect"] == "tile"


def test_child_drops_inherited_effect() -> None:
    theme = LIGHT.replace(roles={"tile": {"effect": "drop_shadow", "flat": {"effect": "none"}}})
    assert theme.effect("tile") is not None and theme.effect("tile.flat") is None


def test_function_parent_is_inherited() -> None:
    theme = LIGHT.replace(roles={"tag": lambda t: {"fill": t.palette.accent}, "tag.text": {"stroke": "none"}})
    assert theme.style("tag.text")["fill"] == theme.palette.accent


def test_state_roles_do_not_inherit_and_keep_their_selector() -> None:
    theme = LIGHT.replace(roles={"button": {"fill": "#0000ff", "stroke": "#000000",
                                            "hover": {"fill": "#ff0000"}, "icon": {"stroke": "#ffffff"}}})
    assert str(theme.style("button.hover")) == "fill:#ff0000"
    assert theme.roles["button.hover"].chain == ("button.hover",)
    css = theme.to_css(["button", "button.hover", "button.icon"]).to_css()
    assert ".role-button:hover { fill:#ff0000 }" in css
    assert ".role-button-icon { fill:#0000ff;stroke:#ffffff }" in css


def test_plain_role_origins_and_errors() -> None:
    found = LIGHT.roles["line"]
    assert found.chain == ("line",) and set(found.origins.values()) == {"line"}
    assert found.style == LIGHT.style("line")
    with pytest.raises(KeyError, match="no role 'nope'"):
        _ = LIGHT.roles["nope"]


def test_roles_by_name_by_dots_and_by_role_are_one() -> None:
    theme = LIGHT.replace(roles=MAN)
    smile = theme.roles["man.head.smile"]
    assert smile == theme.roles.man.head.smile == theme.roles[smile]
    assert theme.roles[vs.themes.get("sketch").replace(roles=MAN).roles.man.head] == theme.roles.man.head
    assert smile.chain == ("man", "man.head", "man.head.smile")
    assert dict(smile.origins) == {"stroke": "man.head.smile", "stroke-width": "man", "fill": "man.head"}


@pytest.mark.parametrize("read", ["style", "origins", "chain"])
def test_a_group_reads_raise_naming_its_roles(read: str) -> None:
    group = LIGHT.replace(roles={"kit.part": {"fill": "red"}, "kit.knob": {"fill": "blue"}}).roles.kit
    with pytest.raises(ThemeError, match=r"'kit' is a group of roles.*kit\.part, kit\.knob"):
        getattr(group, read)


def test_invalid_nested_name_is_reported() -> None:
    with pytest.raises(ThemeError, match="child role.*lower-case words"):
        LIGHT.replace(roles={"man": {"Head": {"fill": "#000000"}}})


def test_theme_file_round_trip_keeps_own_values(tmp_path: Path) -> None:
    theme = LIGHT.replace(name="people", roles=MAN)
    path = tmp_path / "people.toml"
    theme.save(path)
    again = vs.Theme.open(path)
    assert dict(again.roles.sources["man.head"]) == {"fill": "#d2b48c"}
    assert again.style("man.head.smile") == theme.style("man.head.smile")


def _doc() -> vs.Document:
    doc = vs.Document(40, 20, theme=LIGHT.replace(roles={"sign": {"fill": "#ff0000", "inner": {"stroke": "#0000ff"}}}))
    doc.rect(0, 0, 20, 20).as_role("sign.inner")
    return doc


def test_svg_output_writes_one_self_contained_rule() -> None:
    out = _doc().to_string()
    assert 'class="role-sign-inner"' in out
    assert ".role-sign-inner { fill:#ff0000;stroke:#0000ff }" in out
    assert ".role-sign {" not in out


def test_png_paints_the_inherited_fill() -> None:
    pixel = _doc().rasterize()[10, 10, :3]
    assert [round(float(c) * 255) for c in pixel] == [255, 0, 0]


def test_pdf_and_pptx_carry_the_inherited_fill(tmp_path: Path) -> None:
    doc = _doc()
    doc.save(tmp_path / "sign.pptx")
    with zipfile.ZipFile(tmp_path / "sign.pptx") as deck:
        slide = deck.read("ppt/slides/slide1.xml").decode()
    assert "FF0000" in slide.upper()
    doc.save(tmp_path / "sign.pdf")
    data = (tmp_path / "sign.pdf").read_bytes()
    pages = b"".join(zlib.decompress(m.group(1)) for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S)
                     if m.group(1)[:1] == b"x")
    assert b"1 0 0 rg" in pages and b"0 0 1 RG" in pages
