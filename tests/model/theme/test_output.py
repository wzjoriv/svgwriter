"""What a theme adds while a document is written: role effects, role gradients and patterns, state rules."""

from __future__ import annotations

import warnings

import pytest

import svgwriter as svg

LIGHT = svg.themes.get("default")
DARK = svg.themes.get("default").dark
SOFT = {"tile": {"fill": "{palette.surface}", "effect": {"name": "drop_shadow", "blur": 3}}}


def _tiles(theme: svg.Theme, count: int = 2) -> svg.Document:
    doc = svg.Document(120, 60, theme=theme)
    for index in range(count):
        doc.rect(10 + 50 * index, 10, 40, 30).as_role("tile")
    return doc


def test_filter_effect_is_shared_by_the_role() -> None:
    out = _tiles(LIGHT.replace(roles=SOFT)).to_string()
    assert out.count("<filter") == 1 and out.count('filter="url(#filter1)"') == 2
    assert 'stdDeviation="3"' in out
    assert ".role-filter-shadow { flood-color:#1f2933" in out  # the shadow color comes from the theme role


def test_output_leaves_the_tree_unchanged_and_repeats() -> None:
    doc = _tiles(LIGHT.replace(roles=SOFT))
    before = str(doc.root)
    first = doc.to_string()
    assert str(doc.root) == before and doc.to_string() == first


def test_switching_the_theme_switches_effects() -> None:
    doc = _tiles(LIGHT.replace(roles=SOFT))
    assert "flood-color:#1f2933" in doc.to_string()
    doc.theme = DARK.replace(roles=SOFT)
    out = doc.to_string()
    assert "flood-color:#000000" in out and out.count("<filter") == 1
    doc.theme = DARK.replace(roles={"tile": {"effect": "none"}})
    assert "<filter" not in doc.to_string()


def test_an_elements_own_filter_wins() -> None:
    doc = _tiles(LIGHT.replace(roles=SOFT), 1)
    doc.root.children[-1].filter = svg.filters.blur(2)
    out = doc.to_string()
    assert out.count("<filter") == 1 and "feGaussianBlur" in out and "feOffset" not in out


def test_styling_effect_runs_per_element_with_theme_colors() -> None:
    neon = {"tile": {"fill": "none", "effect": {"name": "neon", "animate": False}}}
    doc = _tiles(LIGHT.replace(roles=neon), 1)
    assert "stroke:#fbbf24" in doc.to_string()
    doc.theme = DARK.replace(roles=neon)
    assert "stroke:#b45309" in doc.to_string()


def test_effect_option_references_resolve_per_theme() -> None:
    roles = {"tile": {"effect": {"name": "glow", "color": "{palette.primary}"}}}
    doc = _tiles(LIGHT.replace(roles=roles), 1)
    assert "#0f766e" in doc.to_string()
    doc.theme = DARK.replace(roles=roles)
    assert "#99f6e4" in doc.to_string()


def test_office_export_takes_role_effects_like_filters(tmp_path) -> None:
    pytest.importorskip("pptx")
    path = tmp_path / "deck.pptx"
    doc = _tiles(LIGHT.replace(roles=SOFT), 1)
    with pytest.warns(svg.errors.ExportLossWarning, match="1 element with filters or masks drawn as an image"):
        doc.save(path)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        doc.save(tmp_path / "drop.pptx", fallback="drop")
    assert any("1 filter dropped" in str(w.message) for w in caught)


def test_gradient_role_is_written_once_into_defs() -> None:
    theme = LIGHT.replace(roles={"tile": {"fill": {"gradient": "theme", "angle": 90}}})
    doc = _tiles(theme)
    out = doc.to_string()
    assert out.count('<linearGradient id="role-tile-fill"') == 1
    assert ".role-tile { fill:url(#role-tile-fill) }" in out
    assert 'stop-color="#0f766e"' in out
    doc.theme = DARK.replace(roles={"tile": {"fill": {"gradient": "theme", "angle": 90}}})
    assert 'stop-color="#99f6e4"' in doc.to_string()


def test_pattern_role_carries_its_own_roles() -> None:
    doc = _tiles(LIGHT.replace(roles={"tile": {"fill": {"pattern": "dots"}}}), 1)
    out = doc.to_string()
    assert '<pattern id="role-tile-fill"' in out and ".role-pattern {" in out


def test_paint_element_is_copied_each_output() -> None:
    paint = svg.LinearGradient(svg.Stop(0, "red"), svg.Stop(1, "blue"))
    doc = _tiles(LIGHT.replace(roles={"tile": {"fill": paint}}), 1)
    assert 'id="role-tile-fill"' in doc.to_string()
    paint.children[0].set("stop-color", "green")
    assert 'stop-color="green"' in doc.to_string()
    assert paint.id is None


def test_reopened_file_does_not_duplicate_the_paint() -> None:
    theme = LIGHT.replace(roles={"tile": {"fill": {"gradient": "theme"}}})
    text = _tiles(theme, 1).to_string()
    again = svg.Document.from_string(text, theme=theme)
    assert again.to_string().count('id="role-tile-fill"') == 1


def test_state_roles_write_pseudo_class_rules() -> None:
    theme = LIGHT.replace(roles={"button": {"fill": "{palette.primary}"},
                                 "button.hover": {"fill": "{palette.accent}"},
                                 "button.active": {"opacity": 0.8}, "button.focus": {"stroke": "{palette.link}"}})
    doc = svg.Document(60, 30, theme=theme)
    doc.rect(0, 0, 60, 30).as_role("button")
    out = doc.to_string()
    assert ".role-button { fill:#0f766e }" in out
    assert ".role-button:hover { fill:#fbbf24 }" in out
    assert ".role-button:active { opacity:0.8 }" in out and ".role-button:focus { stroke:#4f46e5 }" in out


def test_state_rules_wait_for_their_role() -> None:
    theme = LIGHT.replace(roles={"box.hover": {"fill": "red"}})
    doc = svg.Document(60, 30, theme=theme)
    doc.circle(5, 5, 2).as_role("dot")
    assert ":hover" not in doc.to_string()


def test_state_sheet_reopens() -> None:
    theme = LIGHT.replace(name="states", roles={"box.hover": {"fill": "#123456"}})
    doc = svg.Document(60, 30, theme=theme)
    doc.rect(0, 0, 60, 30).as_role("box")
    reopened = svg.Document.from_string(doc.to_string())
    assert str(reopened.theme.style("box.hover")) == "fill:#123456"


def test_hover_interactions_resolve_theme_values() -> None:
    doc = svg.Document(60, 30, color_scheme="dark")
    doc.rect(0, 0, 20, 20, id="a").interact.hover(fill="{palette.accent}")
    doc.rect(30, 0, 20, 20, id="b").interact.highlight(stroke="{palette.primary}")
    out = doc.to_string()
    assert "#a:hover { fill:#b45309 !important }" in out and "#b:hover { stroke:#99f6e4 !important" in out
