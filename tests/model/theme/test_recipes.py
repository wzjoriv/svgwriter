"""Presets built from the current theme follow the theme of the document that writes them."""

from __future__ import annotations

import re

import svgwriter as svg


def _stops(text: str) -> list[str]:
    return re.findall(r'stop-color="(#[0-9a-f]{6})"', text)


def test_gradient_built_outside_follows_the_document_theme() -> None:
    paint = svg.gradients.theme(angle=90)
    doc = svg.Document(40, 20, color_scheme="dark")
    doc.rect(0, 0, 40, 20, fill=paint)
    out = doc.to_string()
    assert _stops(out)[0] == "#99f6e4" and _stops(out)[-1] == "#b45309"
    assert out.count("<linearGradient") == 1 and 'fill="url(#linearGradient1)"' in out
    assert _stops(str(paint))[0] == "#0f766e"  # the gradient itself is left as built
    assert doc.to_string() == out
    doc.color_scheme = "light"
    assert _stops(doc.to_string())[0] == "#0f766e"
    doc.color_scheme, doc.theme = "dark", "paper"
    assert _stops(doc.to_string())[0] not in ("#99f6e4", "#0f766e")


def test_same_palette_writes_the_preset_unchanged() -> None:
    paint = svg.gradients.theme()
    doc = svg.Document(40, 20)
    doc.rect(0, 0, 40, 20, fill=paint)
    assert _stops(doc.to_string()) == _stops(str(paint))


def test_explicit_colors_stay() -> None:
    paint = svg.gradients.theme("navy", "gold")
    doc = svg.Document(40, 20, color_scheme="dark")
    doc.rect(0, 0, 40, 20, fill=paint)
    assert _stops(doc.to_string()) == _stops(str(paint))


def test_one_gradient_in_two_documents_takes_each_theme() -> None:
    paint = svg.gradients.blend()
    light, dark = svg.Document(40, 20), svg.Document(40, 20, color_scheme="dark")
    light.rect(0, 0, 40, 20, fill=paint)
    dark.rect(0, 0, 40, 20, fill=paint)
    assert _stops(light.to_string())[0] == "#0f766e" and _stops(dark.to_string())[0] == "#99f6e4"


def test_mesh_renews_its_inner_gradients_without_stale_copies() -> None:
    paint = svg.gradients.mesh()
    doc = svg.Document(40, 20, color_scheme="dark")
    doc.rect(0, 0, 40, 20, fill=paint)
    out = doc.to_string()
    assert out.count("<radialGradient") == 4 and "#0f766e" not in out and "#99f6e4" in out


def test_duotone_filter_follows_the_document_theme() -> None:
    doc = svg.Document(40, 20, color_scheme="dark")
    doc.rect(0, 0, 40, 20, filter=svg.filters.duotone())
    light = svg.Document(40, 20)
    light.rect(0, 0, 40, 20, filter=svg.filters.duotone())
    assert doc.to_string() != light.to_string().replace("dark", "light")
    assert re.search(r'values="([^"]+)"', doc.to_string()).group(1) != \
        re.search(r'values="([^"]+)"', light.to_string()).group(1)


def test_material_effect_follows_the_document_theme() -> None:
    doc = svg.Document(80, 40, color_scheme="dark")
    text = doc.text("Open", x=4, y=30, font_size=24)
    text.effect.neon(animate=False)
    out = doc.to_string()
    assert 'stroke="#b45309"' in out and "flood-color=\"#b45309\"" in out
    assert text.stroke.hex == "#fbbf24"  # built light; only the output changes
    assert out.count("<filter") == 1 and doc.to_string() == out


def test_an_effect_value_changed_afterwards_is_kept() -> None:
    doc = svg.Document(80, 40, color_scheme="dark")
    text = doc.text("Open", x=4, y=30, font_size=24)
    text.effect.neon(animate=False)
    text.stroke = "red"
    out = doc.to_string()
    assert 'stroke="red"' in out and 'flood-color="#b45309"' in out


def test_glass_built_outside_takes_the_document_surface() -> None:
    doc = svg.Document(80, 40, color_scheme="dark")
    doc.rect(4, 4, 60, 30).effect.glass(animate=False)
    assert 'stop-color="#1f2937"' in doc.to_string()


def test_flood_colors_default_to_theme_roles() -> None:
    doc = svg.Document(40, 20, color_scheme="dark")
    doc.rect(0, 0, 40, 20, filter=svg.filters.drop_shadow())
    assert ".role-filter-shadow { flood-color:#000000" in doc.to_string()
