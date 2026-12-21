"""Layout slots apart from drawing order, ``move``, and measuring by visual or geometric boxes."""

import pytest

import svgwriter as svg


def trio():
    return [svg.rect(0, 0, 10, 10, id=name) for name in "abc"]


def xs(*items):
    return [item.bbox.x for item in items]


@pytest.mark.parametrize("reorder", [
    lambda a, b, c: a.to_front(),
    lambda a, b, c: c.to_back(),
    lambda a, b, c: a.bring_forward(),
    lambda a, b, c: c.send_backward(2),
    lambda a, b, c: a.swap(c),
    lambda a, b, c: a.parent.sort(key=lambda child: -ord(child.id)),
])
def test_drawing_order_never_moves_slots(reorder):
    a, b, c = trio()
    row = svg.HStack(a, b, c, gap=2)
    before = xs(a, b, c)
    reorder(a, b, c)
    assert xs(a, b, c) == before
    assert [child.id for child in row] != ["a", "b", "c"]


@pytest.mark.parametrize(("index", "order"), [(0, "cab"), (1, "acb"), (-1, "abc"), (-2, "acb"), (99, "abc")])
def test_move_changes_only_the_slot(index, order):
    a, b, c = trio()
    row = svg.HStack(a, b, c)
    row.reorder(c, index)
    assert "".join(child.id for child in row.slots) == order
    assert [child.id for child in row] == ["a", "b", "c"]
    placed = sorted(row.slots, key=lambda child: child.bbox.x)
    assert "".join(child.id for child in placed) == order


def test_move_in_a_grid():
    a, b, c = trio()
    grid = svg.Grid(a, b, c, columns=2)
    grid.reorder(c, 0)
    assert (c.bbox.x, c.bbox.y) == (0, 0)
    assert (b.bbox.x, b.bbox.y) == (0, 10)


def test_move_rejects_strangers():
    with pytest.raises(ValueError, match="not laid out"):
        svg.HStack(svg.rect(0, 0, 1, 1)).reorder(svg.rect(0, 0, 1, 1), 0)


def test_insert_takes_the_matching_slot():
    a, b, c = trio()
    row = svg.HStack(a, b)
    b.to_back()
    row.insert(1, c)
    assert "".join(child.id for child in row.slots) == "cab"


def test_append_after_reordering_goes_last():
    a, b, c = trio()
    row = svg.VStack(a, b)
    a.to_front()
    row.add(c)
    assert c.bbox.y == 20


def test_replacing_a_child_keeps_its_slot():
    a, b, c = trio()
    row = svg.HStack(a, b)
    row[0] = c
    assert row.slots == [c, b] and c.bbox.x == 0


def test_clone_keeps_slots():
    a, b, c = trio()
    row = svg.HStack(a, b, c, fill="surface")
    row.reorder(a, -1)
    twin = row.clone()
    assert [child.id for child in twin.slots] == ["b", "c", "a"]
    assert twin.bbox == row.bbox


def test_visual_measure_keeps_shadows_apart():
    a, b = svg.rect(0, 0, 40, 20), svg.rect(0, 0, 40, 20)
    a.filter = svg.filters.drop_shadow(dx=3, dy=3, blur=1)
    row = svg.HStack(a, b, gap=4)
    assert b.bbox.x == 49
    assert row.bbox.height == 25


def test_stroke_counts_in_stacks():
    ringed = svg.rect(0, 0, 10, 10, stroke="black", stroke_width=2)
    column = svg.VStack(ringed, svg.rect(0, 0, 10, 10))
    assert ringed.bbox.y == 1 and column[1].bbox.y == 12


def test_geometry_measure_is_the_old_box():
    a, b = svg.rect(0, 0, 40, 20), svg.rect(0, 0, 40, 20)
    a.filter = svg.filters.drop_shadow(dx=3, dy=3, blur=1)
    svg.HStack(a, b, gap=4, sizing="geometry")
    assert b.bbox.x == 44


def test_sizing_rejects_unknown_names():
    with pytest.raises(ValueError, match="sizing"):
        svg.VStack(sizing="ink")


def test_stretch_keeps_the_stroke_inside():
    ringed = svg.rect(0, 0, 10, 10, stroke="black", stroke_width=2)
    svg.VStack(svg.rect(0, 0, 40, 4), ringed, align="stretch")
    assert ringed.visual_bbox.width == pytest.approx(40)
    assert ringed.get("width") == pytest.approx(38)


def test_grid_cells_take_the_visual_box():
    a = svg.rect(0, 0, 10, 10)
    a.filter = svg.filters.blur(1)
    b = svg.circle(0, 0, 5)
    svg.Grid(a, b, columns=2, align="start", justify="start")
    assert b.bbox.x == pytest.approx(14)


@pytest.mark.parametrize("measure", ["visual_bbox", "local_outline"])
def test_measuring_a_frame_arranges_each_group_once(monkeypatch, measure):
    from svgwriter.model.layout._layout import Layout

    calls = []
    original = Layout._arrange_now
    monkeypatch.setattr(Layout, "_arrange_now", lambda self: (calls.append(self), original(self))[1])
    keys = [svg.VStack(svg.rect(0, 0, 10, 10), padding=2, fill="box") for _ in range(40)]
    grid = svg.Grid(*keys, columns=8, gap=2)
    outer = svg.VStack(grid, padding=4)
    calls.clear()
    result = getattr(grid, measure)
    result = result() if callable(result) else result
    tree = {id(node) for node in outer.iter()}
    assert result is not None
    assert len([frame for frame in calls if id(frame) in tree]) <= len(keys) + 2


def test_slots_find_their_members_by_identity_and_survive_copies():
    import copy

    from svgwriter.model.layout._layout_children import SlotList

    a, b, c = trio()
    slots = SlotList([a, b])
    slots.append(c)
    slots.remove(a)
    assert [slots.holds(item) for item in (a, b, c)] == [False, True, True]
    slots[:] = [a]
    assert slots.holds(a) and not slots.holds(b)
    twin = copy.deepcopy(slots)
    assert twin.holds(twin[0]) and not twin.holds(a)


def test_appending_a_child_again_moves_its_slot_to_the_end():
    a, b, c = trio()
    row = svg.HStack(a, b, c, gap=2)
    row.add(a)
    assert [child.id for child in row.slots] == ["b", "c", "a"]
    assert xs(b, c, a) == [0, 12, 24]
