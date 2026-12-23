"""Remembered arrangements: reads reuse a layout until the tree or its context changes, never a stale one."""

import threading

import pytest

import svgwriter as svg
from svgwriter.model.layout._layout import Layout


@pytest.fixture
def arranged(monkeypatch):
    """A list that counts every real arrangement."""
    calls = []
    original = Layout._arrange_now

    def counted(self):
        calls.append(self)
        return original(self)

    monkeypatch.setattr(Layout, "_arrange_now", counted)
    return calls


def within(calls, root):
    """The arrangements of frames in *root*'s tree, leaving out any other test's or build's documents."""
    tree = {id(node) for node in root.iter()}
    return [frame for frame in calls if id(frame) in tree]


def keyboard(count=100):
    keys = [svg.VStack(svg.text(f"K{i}", font_size=12), svg.rect(0, 0, 40, 40), padding=2) for i in range(count)]
    return svg.Grid(*keys, columns=10, gap=2), keys


def fresh_boxes(grid):
    """Every child box measured on an untouched copy, the reference a remembered layout must match."""
    return [key.bbox for key in grid.clone()]


def test_reading_every_child_arranges_each_group_once(arranged):
    grid, keys = keyboard()
    boxes = [key.bbox for key in keys]
    assert len(within(arranged, grid)) <= len(keys) + 1
    arranged.clear()
    _ = [key.bbox for key in keys], grid.bbox, str(grid)
    assert within(arranged, grid) == []
    assert boxes == fresh_boxes(grid)


def test_settled_still_holds_the_arrangement(arranged):
    grid, keys = keyboard(20)
    with svg.ops.settled(grid):
        boxes = [key.bbox for key in keys]
    assert len(within(arranged, grid)) == 21 and boxes == fresh_boxes(grid)


def edit_add_child(grid, keys, doc):
    keys[0].add(svg.rect(0, 0, 80, 5))


def edit_width(grid, keys, doc):
    keys[3][1].width = 90


def edit_attribute_dict(grid, keys, doc):
    keys[3][1].attributes["height"] = 70


def edit_text(grid, keys, doc):
    keys[5][0].text_content = "a much longer legend"


def edit_transform(grid, keys, doc):
    keys[2][1].transform = svg.Matrix.scale(3)


def edit_frame_option(grid, keys, doc):
    grid.gap = 9


def edit_remove(grid, keys, doc):
    grid.remove(keys[0])


def edit_inline_style(grid, keys, doc):
    keys[5][0].style = {"font-size": "30px"}
    _ = [key.bbox for key in keys]
    keys[5][0].attributes["style"]["font-size"] = "40px"  # the stored Style itself


def edit_css_rule(grid, keys, doc):
    doc.root.add(svg.StyleTag(css="text { font-size: 40px }"))


def edit_css_text(grid, keys, doc):
    doc.root.add(svg.StyleTag(css="text { font-size: 30px }"))
    _ = [key.bbox for key in keys]
    style = next(element for element in doc.root.iter() if element.tag == "style")
    style.css = "text { font-size: 50px }"


@pytest.mark.parametrize("edit", [edit_add_child, edit_width, edit_attribute_dict, edit_text, edit_transform,
                                  edit_frame_option, edit_remove, edit_inline_style, edit_css_rule, edit_css_text])
def test_every_change_lays_out_again(edit):
    doc = svg.Document()
    grid, keys = keyboard(12)
    doc.add(grid)
    before = [key.bbox for key in keys]
    edit(grid, keys, doc)
    after = [key.bbox for key in grid]
    assert after == [key.bbox for key in doc.root.clone().iter() if key.parent is not None
                     and isinstance(key.parent, svg.Grid)]
    assert after != before[:len(after)] or len(after) != len(before)


def test_a_theme_switch_lays_out_again(arranged):
    grid, keys = keyboard(4)
    _ = [key.bbox for key in keys]
    arranged.clear()
    with svg.themes.default.dark:
        _ = keys[0].bbox
        assert within(arranged, grid)
        arranged.clear()
        _ = keys[1].bbox
        assert within(arranged, grid) == []
    _ = keys[0].bbox
    assert within(arranged, grid)


def big_titles():
    return svg.themes.get("default").replace(name="big", fonts=svg.Theme.current().fonts.replace(sizes={"title": 200}))


def test_a_role_font_size_follows_the_active_theme():
    label = svg.text("Title").as_role("title")
    stack = svg.VStack(label, svg.rect(0, 0, 10, 10))
    before = stack.bbox
    with big_titles():
        inside = stack.bbox
        assert inside == stack.clone().bbox
    assert stack.bbox == before


def test_a_role_font_size_follows_the_document_theme():
    doc = svg.Document()
    stack = doc.add(svg.VStack(svg.text("Title").as_role("title"), svg.rect(0, 0, 10, 10)))
    before = stack.bbox
    doc.theme = big_titles()
    assert stack.bbox.height > before.height


def test_a_change_inside_settled_is_not_remembered_as_settled():
    grid, keys = keyboard(4)
    with svg.ops.settled(grid):
        _ = keys[0].bbox
        keys[0][1].width = 300
    assert keys[1].bbox == fresh_boxes(grid)[1]


def test_recycled_groups_never_reuse_another_ones_layout():
    for size in range(1, 60):
        stack = svg.VStack(svg.rect(0, 0, size, size), svg.rect(0, 0, 1, 1))
        assert stack[1].bbox.y == size
        del stack


def test_threads_laying_out_their_own_trees_stay_correct():
    errors = []

    def work(size):
        for _ in range(20):
            stack = svg.VStack(svg.rect(0, 0, size, size), svg.rect(0, 0, 1, 1), gap=1)
            if stack[1].bbox.y != size + 1:
                errors.append(size)

    threads = [threading.Thread(target=work, args=(size,)) for size in (3, 5, 7, 11)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
