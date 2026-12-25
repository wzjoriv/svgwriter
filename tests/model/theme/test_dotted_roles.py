"""Roles read with dots: ``theme.roles.sheet.note`` gives a Role, which ``as_role`` and every role parameter take."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError
from svgwriter.model.theme import Role, Roles
from svgwriter.model.theme.theme import role_font

FILE = """
[roles.sheet]
fill = "white"
stroke = "#333333"

[roles.sheet.note]
stroke = "gold"
rx = 4

[roles.button]
fill = "navy"

[roles.button.hover]
fill = "blue"
"""


@pytest.fixture
def theme() -> svg.Theme:
    return svg.Theme.from_toml(FILE)


def test_dots_and_keys_give_one_role(theme: svg.Theme) -> None:
    roles = theme.roles
    note = roles.sheet.note
    assert isinstance(roles, Roles) and isinstance(note, Role)
    assert note == roles["sheet.note"] and hash(note) == hash(roles["sheet.note"])
    assert note.name == "sheet.note" and note.theme is theme
    assert repr(note) == "Role('sheet.note', theme='default')"
    assert "sheet.note" in roles and note in roles and "sheet.nope" not in roles
    assert list(roles) == list(roles.sources) and len(roles) == len(roles.sources)
    assert all(isinstance(role, Role) for role in roles.values())


def test_a_role_reads_its_look_inherited_values_included(theme: svg.Theme) -> None:
    note = theme.roles.sheet.note
    assert str(note.fill) == "white" and str(note.stroke) == "gold"
    assert note.style == theme.style("sheet.note")
    assert note.source == {"stroke": "gold", "rx": 4} and note.source is theme.roles.sources["sheet.note"]
    assert note.attributes == {"rx": 4} and note.effect is None and note.path_effect is None
    assert dict(svg.themes.default.roles.card.effect or {}) == {"name": "elevation", "level": 1}
    assert dict(svg.themes.sketch.roles.box.path_effect or {})["name"] == "roughen"
    assert theme.roles.line.fill == "none"


def test_groups_lead_to_their_roles_but_have_no_look() -> None:
    chart = svg.themes.default.roles.chart
    assert chart.name == "chart" and "chart" not in svg.themes.default.roles
    assert chart.axis == svg.themes.default.roles["chart.axis"]
    with pytest.raises(ThemeError, match="'chart' is a group of roles.*chart.axis"):
        _ = chart.style
    with pytest.raises(ThemeError, match="group of roles"):
        svg.rect(0, 0, 4, 4).as_role(chart)
    with pytest.raises(KeyError, match="no role 'chart'"):
        _ = svg.themes.default.roles["chart"]


def test_typos_suggest_close_names(theme: svg.Theme) -> None:
    with pytest.raises(AttributeError, match="no role 'sheet.nte'; did you mean 'sheet.note'"):
        _ = theme.roles.sheet.nte
    with pytest.raises(AttributeError, match="no role 'shet'; did you mean 'sheet'"):
        _ = theme.roles.shet
    with pytest.raises(KeyError, match="no role 'sheet.nte'; did you mean 'sheet.note'"):
        _ = theme.roles["sheet.nte"]
    with pytest.raises(ThemeError, match="no role 'nope'"):
        Role(theme, "nope")
    assert theme.roles.get("sheet.nte") is None
    with pytest.raises(AttributeError):
        _ = theme.roles._private


def test_as_role_takes_a_role_like_its_name(theme: svg.Theme) -> None:
    by_name = svg.Document(40, 20, theme=theme)
    by_name.rect(0, 0, 10, 10).as_role("sheet.note")
    by_role = svg.Document(40, 20, theme=theme)
    by_role.rect(0, 0, 10, 10).as_role(theme.roles.sheet.note)
    assert by_role.to_string() == by_name.to_string()
    assert svg.circle(0, 0, 2).as_role(theme.roles.sheet, "box").classes == ["role-sheet", "role-box"]
    with pytest.raises(ThemeError, match="hover state of role 'button'"):
        svg.rect(0, 0, 4, 4).as_role(theme.roles.button.hover)


def test_a_role_from_another_theme_follows_the_document_theme() -> None:
    doc = svg.Document(40, 20, theme="default")
    box = doc.rect(0, 0, 10, 10).as_role(svg.themes.paper.roles.card)
    default_fill = svg.themes.default.roles.card.style["fill"]
    paper_fill = svg.themes.paper.roles.card.style["fill"]
    assert default_fill != paper_fill
    assert box.classes == ["role-card"]
    assert f"fill:{default_fill}" in doc.to_string().replace(": ", ":")
    doc.theme = "paper"
    assert f"fill:{paper_fill}" in doc.to_string().replace(": ", ":")


def test_a_role_the_document_theme_lacks_raises(theme: svg.Theme) -> None:
    doc = svg.Document(40, 20, theme="default")
    with pytest.raises(ThemeError, match="no role 'sheet.note'"):
        doc.rect(0, 0, 10, 10).as_role(theme.roles.sheet.note)


def test_theme_methods_take_roles(theme: svg.Theme) -> None:
    note, line = theme.roles.sheet.note, svg.themes.paper.roles.line
    assert theme.style(note) == theme.style("sheet.note") and theme.attributes(note) == {"rx": 4}
    assert svg.themes.default.style(line) == svg.themes.default.style("line")
    assert svg.Theme.class_name(note) == "role-sheet-note" and svg.Theme.selector(note) == ".role-sheet-note"
    assert svg.Theme.selector(theme.roles.button.hover) == ".role-button:hover"
    assert theme.to_css([note]).to_css() == theme.to_css(["sheet.note"]).to_css()
    assert theme.resolve(note).chain == ("sheet", "sheet.note")
    assert theme.effect(note) is None and theme.path_effect(note) is None
    assert role_font(svg.themes.default, svg.themes.default.roles.chart.title) == role_font(
        svg.themes.default, "chart.title")


def test_role_parameters_take_roles() -> None:
    roles = svg.themes.default.roles
    card = svg.VStack(svg.rect(0, 0, 10, 10), fill=roles.surface, stroke=roles.line, shadow=roles.raised)
    assert (card.fill, card.stroke, card.shadow) == ("surface", "line", "raised")
    assert card.box is not None and card.box.classes == ["role-raised", "role-surface"]
    card.fill, card.stroke, card.shadow = roles.card, roles.accent, roles.overlay
    assert (card.fill, card.stroke, card.shadow) == ("card", "accent", "overlay")
    assert svg.Document(40, 20, background=roles.surface).background.classes == ["role-surface"]
    by_name = svg.io.to_string(svg.markers.arrow(role="chart.axis"))
    assert svg.io.to_string(svg.markers.arrow(role=roles.chart.axis)) == by_name
    assert svg.io.to_string(svg.patterns.stripes(role=roles.accent)) == svg.io.to_string(
        svg.patterns.stripes(role="accent"))
    assert 'class="role-filter-ink"' in svg.io.to_string(svg.filters.drop_shadow(role=roles.filter.ink))
    assert svg.ops.text_width("Sales", role=roles.chart.title) == svg.ops.text_width("Sales", role="chart.title")
    assert svg.geo.Legend([("Water", roles.map.water, "area")]).entries == [["Water", "map.water", "area"]]


def test_a_role_is_not_a_role_source() -> None:
    with pytest.raises(ThemeError, match=r"got Role; give 'card''s look as its style \(role.style\)"):
        svg.themes.default.replace(roles={"note": svg.themes.default.roles.card})  # type: ignore[dict-item]


def test_a_role_draws_its_look() -> None:
    assert svg.themes.default.roles.card.__svgwriter__().tag == "g"
