"""Stacks and grids: placement for every alignment, gaps, padding, tracks, nesting, re-layout, units and export."""

import numpy as np
import pytest

import vecscript as vs
import vecscript.model.layout._measure
from vecscript.model.layout._tracks import auto_place, parse_tracks, size_tracks


def boxes(*sizes):
    return [vs.rect(0, 0, w, h) for w, h in sizes]


def corner(element):
    box = element.bbox
    assert not box.empty
    return (round(box.x, 6), round(box.y, 6))


@pytest.mark.parametrize(("align", "xs"), [("start", [0, 0]), ("center", [0, 5]), ("end", [0, 10])])
def test_vstack_aligns_across(align, xs):
    a, b = boxes((20, 4), (10, 4))
    vs.VStack(a, b, gap=3, align=align)
    assert [corner(a), corner(b)] == [(xs[0], 0), (xs[1], 7)]


@pytest.mark.parametrize(("align", "ys"), [("start", [0, 0]), ("center", [0, 3]), ("end", [0, 6])])
def test_hstack_aligns_across(align, ys):
    a, b = boxes((5, 10), (5, 4))
    vs.HStack(a, b, gap=2, align=align)
    assert [corner(a), corner(b)] == [(0, ys[0]), (7, ys[1])]


def test_stretch_resizes_rects_and_skips_other_shapes():
    a, b = boxes((20, 4), (10, 4))
    dot = vs.circle(0, 0, 2)
    vs.VStack(a, b, dot, align="stretch")
    assert b.bbox.width == 20 and dot.bbox.width == 4 and corner(dot) == (0, 8)


def test_stretch_restores_the_natural_size_when_the_stack_shrinks():
    wide, narrow = boxes((30, 4), (10, 4))
    stack = vs.VStack(wide, narrow, align="stretch")
    assert narrow.bbox.width == 30
    wide.width = 12
    assert stack.bbox.width == 12 and narrow.bbox.width == 12
    stack.align_items = "start"
    assert narrow.bbox.width == 10


@pytest.mark.parametrize(("justify", "xs"), [
    ("start", [0, 10, 20]), ("center", [20, 30, 40]), ("end", [40, 50, 60]),
    ("space_between", [0, 30, 60]), ("space_around", [20 / 3, 30, 160 / 3]), ("space_evenly", [10, 30, 50]),
])
def test_hstack_distributes_along(justify, xs):
    items = boxes((10, 5), (10, 5), (10, 5))
    vs.HStack(*items, width=70, justify=justify)
    assert [corner(item)[0] for item in items] == pytest.approx(xs)


def test_vstack_justifies_vertically_and_overflow_falls_back():
    a, b = boxes((5, 10), (5, 10))
    vs.VStack(a, b, height=40, justify="end")
    assert corner(a) == (0, 20)
    c, d = boxes((5, 10), (5, 10))
    vs.VStack(c, d, height=10, justify="space_evenly")
    assert corner(c) == (0, -5)


@pytest.mark.parametrize(("padding", "expected"), [
    (2, (2, 2, 14, 14)), ((1, 3), (3, 1, 16, 12)), ((1, 2, 3, 4), (4, 1, 16, 14)),
])
def test_padding_forms(padding, expected):
    (a,) = boxes((10, 10))
    stack = vs.VStack(a, padding=padding)
    box = stack.bbox
    assert not box.empty
    assert (*corner(a), box.width, box.height) == expected


def test_gap_spacer_and_fixed_size():
    a, b, c = boxes((10, 10), (10, 10), (10, 10))
    row = vs.HStack(a, vs.Spacer(), b, vs.Spacer(2), c, width=100, gap=5)
    assert [corner(a)[0], corner(b)[0], corner(c)[0]] == pytest.approx([0, 20 + 50 / 3, 90])
    assert row.bbox.width == 100


def test_box_takes_a_fill_role_and_goes_with_it():
    (a,) = boxes((20, 10))
    card = vs.VStack(a, padding=5, fill="surface")
    assert card.box.classes == ["role-surface"] and card.box.bbox == card.bbox
    card.fill = None
    assert not card.has_box and len(card) == 1


def test_box_fill_role_wins_over_a_system_color_of_the_same_name():
    (a,) = boxes((20, 10))
    card = vs.VStack(a, padding=5, fill="background")
    box = card.box
    assert box is not None and box.classes == ["role-background"] and box.get("fill") is None
    card.fill = "ButtonFace"
    box = card.box
    assert box is not None and box.classes == [] and str(box.fill).lower() == "buttonface"


def test_text_is_measured_by_its_line_box():
    labels = [vs.text(t, font_size=20) for t in "7-"]
    row = vs.HStack(*labels, gap=4)
    first, second = (vecscript.model.layout._measure.text_box(t) for t in labels)
    assert first is not None and second is not None
    assert first.height == second.height
    assert row.bbox.height == pytest.approx(first.height)
    assert labels[1].bbox.x > labels[0].bbox.x


def test_tracks_parse_and_size():
    assert parse_tracks("auto 2fr 4mm")[2].fixed == pytest.approx(vs.mm(4).to_user_units())
    assert size_tracks(parse_tracks("auto 1fr 2fr"), [5, 0, 0], [], 35, 0) == [5, 10, 20]
    assert size_tracks(parse_tracks("1fr 1fr"), [40, 0], [], 50, 0) == [40, 10]
    assert size_tracks(parse_tracks("auto auto"), [5, 5], [(0, 2, 20)], None, 2) == [9, 9]
    assert auto_place([(3, 1), (1, 1)], 2) == [(0, 0), (0, 1)]
    with pytest.raises(ValueError):
        parse_tracks("0fr")


def test_grid_fixed_auto_and_fr_tracks():
    a, b, c = boxes((5, 5), (12, 5), (5, 5))
    grid = vs.Grid(a, b, c, columns=[20, "auto", "1fr"], rows=["auto"], width=60, gap=(2, 0), justify="start")
    assert [corner(x)[0] for x in (a, b, c)] == [0, 22, 36]
    assert grid.bbox.width == 60


def test_grid_cells_align_and_span():
    keys = boxes(*[(10, 10)] * 5)
    grid = vs.Grid(*keys, columns=3, gap=2, align="center")
    grid.span(keys[3], columns=2)
    assert keys[3].bbox == vs.BBox(0, 12, 22, 10)
    grid.justify_items = "center"
    dot = grid.add(vs.circle(0, 0, 2))
    assert corner(dot) == (3, 27)
    with pytest.raises(ValueError):
        grid.span(vs.rect(0, 0, 1, 1))


def test_grid_rows_and_implicit_rows():
    items = boxes(*[(4, 4)] * 5)
    grid = vs.Grid(*items, columns=2, rows=[10])
    assert grid.bbox.height == 18
    grid.columns = 5
    assert grid.bbox.height == 10


def test_nested_layouts_stretch_and_follow_changes():
    label = vs.text("Key", font_size=12)
    key = vs.VStack(label, padding=4, fill="white", corner_radius=3)
    other = vs.VStack(vs.text("Other key", font_size=12), padding=4, fill="white", corner_radius=3)
    grid = vs.Grid(key, other, columns=2, gap=4)
    card = vs.VStack(vs.rect(0, 0, 200, 10), grid, gap=8, padding=10, align="stretch", fill="surface")
    assert key.bbox.width == other.bbox.width == pytest.approx(98)
    assert key.box.get("width") == pytest.approx(98)
    grid.gap = 20
    assert key.bbox.width == pytest.approx(90)
    label.text_content = "A much longer label than before"
    assert key.bbox.width > 90 and card.bbox.width > 220


def test_relayout_after_adding_a_child_and_reading_bounds():
    stack = vs.VStack(*boxes((10, 10)), gap=2)
    late = stack.add(vs.rect(0, 0, 10, 10))
    assert corner(late) == (0, 12)
    stack.insert(0, vs.rect(0, 0, 10, 5))
    assert corner(late) == (0, 19)


def test_units_follow_the_document_scale():
    doc = vs.Document(size="a6-landscape")
    a, b = boxes((10, 10), (10, 10))
    stack = doc.add(vs.VStack(a, b, gap=vs.mm(2), padding="1cm"))
    assert corner(b) == pytest.approx((10, 22))
    assert stack.bbox.height == pytest.approx(42)
    assert vs.VStack(*boxes((1, 1), (1, 1)), gap="1in").bbox.height == pytest.approx(98)
    with pytest.raises(ValueError):
        vs.VStack(gap="10%").bbox  # noqa: B018


def test_invalid_names_are_reported():
    with pytest.raises(ValueError, match="space_between"):
        vs.HStack(justify="between")
    with pytest.raises(ValueError, match="stretch"):
        vs.Grid(columns=2, align="upper")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        vs.VStack(padding=(1, 2, 3))


def test_output_is_plain_groups_and_clones_keep_layout():
    a, b = boxes((10, 10), (10, 10))
    card = vs.HStack(a, b, gap=4, fill="surface")
    text = str(card)
    assert "translate(14)" in text and "foreignObject" not in text
    twin = card.clone()
    twin.gap = 10
    assert twin[1].bbox.x == 20 and b.bbox.x == 14
    assert vs.io.parse(text).tag == "g"


def _keypad() -> vs.Document:
    keys = [vs.VStack(vs.text(k, font_size=14), padding=6, align="center", fill="teal")
            for k in "123456"]
    doc = vs.Document(120, 80)
    doc += vs.Grid(*keys, columns=3, gap=4, padding=4, fill="#eee").translate(10, 5)
    return doc


@pytest.mark.parametrize("fmt", ["pdf", "pptx"])
def test_exporters_keep_positions(fmt):
    if fmt == "pptx":
        pytest.importorskip("pptx")
    original = _keypad()
    data = original.export(fmt)
    back = vs.formats.reader(fmt).read(data)
    if fmt == "pdf":
        back.root.set("viewBox", "0 0 120 80")
    back.root.set("width", 120)
    back.root.set("height", 80)
    render = [doc.rasterize(pixels=(120, 80), background="white")[..., :3] for doc in (original, back)]
    assert np.abs(render[0] - render[1]).mean() < 0.03


def test_rendering_uses_the_arranged_positions():
    doc = vs.Document()
    doc += vs.VStack(vs.text("Hi", font_size=20), vs.text("Hi", font_size=20), fill="red")
    alpha = doc.rasterize()[..., 3]
    assert alpha[1:-1, 1:-1].min() > 0.9


def test_laying_out_twice_changes_nothing():
    doc = _keypad()
    first = doc.to_string()
    assert doc.to_string() == first


def test_shortcuts_add_children_to_a_stack():
    column = vs.VStack(gap=2)
    column.rect(0, 0, 10, 4)
    column.circle(0, 0, 3)
    column.settle()
    assert [child.tag for child in column] == ["rect", "circle"]
    assert column[1].bbox.y == 6


def test_nested_with_blocks_insert_into_the_innermost_frame():
    doc = vs.Document()
    with doc.add(vs.VStack(gap=4)) as column:
        doc.rect(0, 0, 40, 10)
        with column.add(vs.HStack(gap=2)) as row:
            doc.rect(0, 0, 10, 10)
            doc.rect(0, 0, 10, 20)
        doc.circle(0, 0, 8)
    assert [child.tag for child in column] == ["rect", "g", "circle"]
    assert len(row) == 2


def test_box_fill_accepts_colors_roles_and_paints():
    card = vs.VStack(vs.rect(0, 0, 30, 10), padding=5, fill="#eef")
    assert str(card.box.fill) == "#eeeeff"
    assert card.box.bbox == vs.BBox(0, 0, 40, 20)
    card.fill = "tomato"
    assert str(card.box.fill) == "tomato"
    card.fill = vs.Color(0, 0, 1)
    assert str(card.box.fill) == "#0000ff"
    gradient = vs.LinearGradient()
    card.fill = gradient
    assert card.box.tag == "rect" and gradient not in card.children
    card.fill = "text.muted"
    assert "role-text-muted" in card.box.to_string()
    assert len(card.children) == 2


def test_layout_pass_arranges_a_group_whose_id_was_left_by_another():
    from vecscript.model.layout._pass import layout_pass as _layout_pass

    stale = vs.VStack(vs.rect(0, 0, 5, 5))
    stack = vs.VStack(vs.rect(0, 0, 10, 10), vs.rect(0, 0, 10, 10))
    with _layout_pass() as done:
        done[id(stack)] = stale
        stack.settle()
    assert stack.bbox.height == 20


def test_grid_fractional_spans_use_key_units():
    keys = boxes(*[(1, 1)] * 5)
    grid = vs.Grid(*keys, columns=[10] * 4, rows=[10, 10], gap=2)
    grid.span(keys[0], columns=2.25)
    grid.span(keys[1], columns=1.75)
    widths = [round(key.bbox.width, 6) for key in keys]
    assert widths[:2] == [10 * 2.25 + 2 * 1.25, 10 * 1.75 + 2 * 0.75]
    assert corner(keys[1])[0] == pytest.approx(10 * 2.25 + 2 * 2.25)
    assert corner(keys[2]) == (0, 12)
    assert grid.bbox.width == pytest.approx(46)


def test_grid_whole_spans_on_a_lattice_match_whole_cells():
    plain, fine = boxes(*[(1, 1)] * 3), boxes(*[(1, 1)] * 4)
    vs.Grid(*plain, columns=3, width=64, gap=2)
    grid = vs.Grid(*fine, columns=3, width=64, gap=2)
    grid.span(fine[3], columns=0.5)
    for a, b in zip(plain, fine, strict=False):
        assert tuple(a.bbox) == pytest.approx(tuple(b.bbox))


def test_grid_explicit_cells_and_auto_fill_around_them():
    keys = boxes(*[(10, 10)] * 4)
    grid = vs.Grid(*keys, columns=3, gap=0)
    grid.span(keys[3], column=0, row=0)
    grid.span(keys[0], row=1)
    grid.span(keys[1], column=2)
    assert [corner(key) for key in keys] == [(0, 10), (20, 0), (10, 10), (0, 0)]
    short = boxes(*[(10, 10)] * 2)
    row = vs.Grid(*short, columns=3)
    row.span(short[1], column=2, row=0)
    assert [corner(key) for key in short] == [(0, 0), (20, 0)]


def test_grid_placement_errors():
    key = vs.rect(0, 0, 1, 1)
    grid = vs.Grid(key, columns=2)
    for bad in ({"columns": 0}, {"column": -1}, {"row": -0.5}):
        with pytest.raises(ValueError):
            grid.span(key, **bad)
    grid.span(key, columns=2, column=1)
    with pytest.raises(ValueError, match="does not fit"):
        _ = grid.bbox
        assert _ is not None
    other = grid.add(vs.rect(0, 0, 1, 1))
    grid.span(key, columns=1 / 999)
    grid.span(other, columns=1 / 1000)
    with pytest.raises(ValueError, match="common step"):
        _ = grid.bbox
        assert _ is not None
    assert auto_place([(1, 1), (1, 1)], 2, [(None, 0), (None, 0)]) == [(0, 0), (1, 0)]


def test_animations_of_a_layout_take_no_slot():
    grid = vs.Grid(*boxes((10, 10), (10, 10)), columns=2, gap=2)
    grid.animate.spin(1)
    grid.insert(0, vs.Animate(attribute_name="opacity", values="0;1", dur=1))
    late = grid.add(vs.rect(0, 0, 10, 10))
    assert [child.tag for child in grid.slots] == ["rect"] * 3
    assert corner(late) == (0, 12)
    params = grid.to_params()
    assert params is not None and {child.tag for child in params["children"][-2:]} == {"animate", "animateTransform"}
