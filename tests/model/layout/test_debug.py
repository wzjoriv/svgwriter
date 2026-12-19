"""The debug overlay of layouts: content, padding, gaps and sizes."""

import pytest

import svgwriter as svg


def square(size: float = 10) -> svg.Rect:
    return svg.rect(0, 0, size, size)


def areas(layer: svg.Group) -> dict[str, list[svg.BBox]]:
    found: dict[str, list[svg.BBox]] = {}
    for shape in layer:
        title = next((child for child in shape.children if getattr(child, "tag", None) == "title"), None)
        if title is not None:
            found.setdefault(title.text_content.split()[1], []).append(shape.bbox)
    return found


def test_debug_returns_a_detached_group_and_leaves_the_layout_alone():
    row = svg.HStack(square(), square(), gap=4, padding=2, fill="white")
    before = svg.Document()
    before += row
    text = before.to_string()
    view = row.debug()
    assert view.parent is None
    assert view.classes == ["svgwriter-debug"]
    assert before.to_string() == text


def test_stack_overlay_shows_content_padding_and_gaps():
    row = svg.HStack(square(), square(20), gap=4, padding=(2, 3))
    found = areas(row.debug()[0])
    assert found["content"] == [svg.BBox(3, 2, 34, 20)]
    assert found["padding"] == [svg.BBox(0, 0, 40, 24)]
    assert found["gap"] == [svg.BBox(13, 2, 4, 20)]


def test_column_gaps_span_the_content_width():
    column = svg.VStack(square(), square(), square(), gap=5, width=30)
    assert areas(column.debug()[0])["gap"] == [svg.BBox(0, 10, 30, 5), svg.BBox(0, 25, 30, 5)]


def test_grid_overlay_shows_column_and_row_gaps():
    grid = svg.Grid(*(square() for _ in range(4)), columns=2, gap=(4, 6))
    assert areas(grid.debug()[0])["gap"] == [svg.BBox(10, 0, 4, 26), svg.BBox(0, 10, 24, 6)]


def test_nested_layouts_get_layers_in_the_top_layouts_frame():
    inner = svg.VStack(square(), padding=3)
    outer = svg.HStack(square(), inner, gap=10, padding=5).translate(100, 0)
    view = outer.debug(labels=False)
    assert len(view) == 2
    assert view[0].bbox == outer.bbox
    assert view[1].bbox == svg.BBox(125, 5, 16, 16)


def test_labels_name_the_layout_and_its_size():
    view = svg.VStack(square(), padding=1).debug()
    texts = [shape.text_content for shape in view[0] if shape.tag == "text"]
    assert texts == ["VStack 12×12"]
    assert not any(shape.tag == "text" for shape in svg.VStack(square()).debug(labels=False)[0])


def test_no_padding_draws_no_padding_area():
    assert "padding" not in areas(svg.VStack(square()).debug()[0])


@pytest.mark.parametrize("layout", [svg.Overlay(square()), svg.Cascade(square(), square()), svg.TextBlock("Hi")])
def test_every_layout_has_an_overlay(layout):
    assert "content" in areas(layout.debug()[0])
