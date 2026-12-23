"""Elevation roles and the signature effects of the built-in themes, through output, theme swaps and exporters."""

from __future__ import annotations

import re
import warnings
from typing import Any

import pytest

import svgwriter as svg

ELEVATION = ("card", "raised", "overlay")
BUILTINS = svg.themes.list()
NOIR = svg.themes.get("paper").dark
SIDES = [svg.themes.get(name).side(scheme) for name in BUILTINS for scheme in ("light", "dark")]


def _page(theme: str | svg.Theme) -> svg.Document:
    doc = svg.Document(200, 120, theme=theme)
    doc.text("Results", x=10, y=30).as_role("title")
    doc.rect(10, 50, 80, 40).as_role("card")
    doc.circle(150, 70, 12).as_role("accent")
    return doc


def _filtered(out: str, tag: str) -> list[str]:
    return [line for line in out.splitlines() if f"<{tag}" in line and "filter=" in line]


@pytest.mark.parametrize("theme", SIDES, ids=lambda theme: theme.label)
def test_every_builtin_has_the_elevation_roles(theme: svg.Theme) -> None:
    for role in ELEVATION:
        assert theme.style(role)["fill"]


def test_elevation_levels_rise() -> None:
    light = svg.themes.get("default")
    assert [light.effect(role) for role in ELEVATION] == [{"name": "elevation", "level": level} for level in (1, 2, 3)]
    offsets = [[child.get("dy") for child in svg.filters.elevation(level) if child.tag == "feOffset"]
               for level in (1, 3)]
    assert offsets == [[0.5, 2.0], [1.5, 6.0]]


def test_the_ambient_layer_is_scaled_inside_the_filter() -> None:
    lifted = svg.filters.elevation()
    assert [child.tag for child in lifted].count("feColorMatrix") == 1
    out = _page("default").to_string()
    assert ".role-filter-shadow { flood-color:#1f2933;flood-opacity:0.2 }" in out


def test_text_keeps_being_text_under_a_role_effect() -> None:
    out = _page(NOIR).to_string()
    assert _filtered(out, "text") and "<text" in out and "Results" in out


def test_a_theme_swap_replaces_and_removes_role_effects() -> None:
    doc = _page(NOIR)
    assert len(_filtered(doc.to_string(), "text")) == 1 and len(_filtered(doc.to_string(), "circle")) == 1
    doc.theme = "default"
    out = doc.to_string()
    assert not _filtered(out, "text") and not _filtered(out, "circle") and len(_filtered(out, "rect")) == 1
    doc.theme = "print"
    out = doc.to_string()
    assert "<filter" not in out and "filter=" not in out
    doc.theme = "brutalist"
    out = doc.to_string()
    assert 'stdDeviation="0"' in out and 'dx="4"' in out


def test_a_layout_background_floats_on_its_role() -> None:
    stack = svg.VStack(svg.text("Storage"), svg.text("42 GB"), padding=12, shadow='raised')
    doc = svg.Document(theme="default")
    doc += stack
    out = doc.to_string()
    assert len(_filtered(out, "rect")) == 1 and 'stdDeviation="5"' in out


def test_a_path_effect_redraws_a_layout_background_at_its_final_size() -> None:
    stack = svg.VStack(svg.text("one"), svg.text("two"), svg.text("three"), padding=10, shadow='card')
    doc = svg.Document(theme="sketch")
    doc += stack
    root = svg.io.parse(doc.to_string(), plain=True)
    group = next(element for element in root.iter() if element.tag == "g" and len(element) == 4)
    background = group[0]
    assert background.tag == "path" and "role-card" in str(background.get("class"))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        again = svg.Document.from_string(doc.to_string())
    assert type(again.root[-1]) is svg.VStack and len(again.root[-1]) == 3
    with svg.ops.settled(stack):
        width, height = stack.bbox.width, stack.bbox.height
    box = background.bbox
    assert box.width == pytest.approx(width, abs=4) and box.height == pytest.approx(height, abs=4)


def test_role_effects_round_trip_through_toml() -> None:
    theme = svg.themes.get("default").replace(name="fx", roles={
        "title": {"effect": {"name": "long_shadow", "length": 4}},
        "card": {"effect": {"name": "elevation", "level": 2}},
        "accent": {"effect": "none"},
    })
    again = svg.Theme.from_toml(theme.to_toml())
    for role in ("title", "card", "accent", "raised"):
        assert again.effect(role) == theme.effect(role)
    assert 'effect = {name = "long_shadow", length = 4}' in theme.to_toml()


@pytest.mark.parametrize("extension", ["png", "pdf", "pptx"])
def test_exporters_take_role_effects(tmp_path: Any, extension: str) -> None:
    target = tmp_path / f"page.{extension}"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", svg.errors.ExportLossWarning)
        _page("dracula").save(target)
    assert target.stat().st_size > 0


class Panel(svg.Group):
    def __init__(self, label: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.add(svg.rect(0, 0, 80, 30).as_role("card"))
        self.add(svg.text(label, x=8, y=20).as_role("title"))


@pytest.mark.parametrize("theme", ["default", "paper", NOIR, "brutalist"])
def test_a_component_with_role_effects_reopens_after_notebook_display(theme: str | svg.Theme) -> None:
    panel = Panel("A")
    doc = svg.Document(120, 60, theme=theme)
    doc.add(panel).translate(10, 10)
    for shown in (doc._repr_svg_(), panel._repr_svg_()):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            again = svg.Document.from_string(shown)[-1]
        assert type(again) is Panel


def test_the_swatch_sheet_shows_role_effects() -> None:
    doc = svg.Document(theme="default")
    doc.add(svg.themes.get("paper").dark)
    out = doc.to_string()
    assert out.count("<filter") >= 4
    assert not re.search(r"<feFlood[^>]*role-filter-shadow", out)  # the sheet's shadows keep Noir's color


@pytest.mark.parametrize("theme", SIDES, ids=lambda theme: theme.label)
@pytest.mark.parametrize("role", ELEVATION)
def test_text_on_elevated_fills_meets_wcag_aa(theme: svg.Theme, role: str) -> None:
    ground = theme.style(role)["fill"]
    for text, least in (("text", 4.5), ("caption", 4.5), ("link", 4.5), ("title", 3.0)):
        low, high = sorted((theme.style(text)["fill"].luminance, ground.luminance))
        assert (high + 0.05) / (low + 0.05) >= least, (text, ground.hex)
