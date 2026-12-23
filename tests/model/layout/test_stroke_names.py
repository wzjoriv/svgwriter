"""A layout's stroke takes palette color names and role names, like its fill takes role names."""

import svgwriter as svg


def test_stroke_takes_a_palette_name() -> None:
    card = svg.VStack(svg.rect(0, 0, 5, 5), stroke="border")
    assert card.box is not None
    assert card.box.stroke == svg.themes.get("default").palette.border


def test_stroke_takes_a_role_name() -> None:
    card = svg.VStack(svg.rect(0, 0, 5, 5), stroke="outline")
    assert card.box is not None
    assert str(card.box.stroke) == "#bcbfc2"


def test_stroke_beside_a_role_fill_keeps_both() -> None:
    card = svg.VStack(svg.rect(0, 0, 5, 5), fill="surface", stroke="border")
    assert card.box is not None
    assert card.box.classes == ["role-surface"]
    assert card.box.stroke is not None
