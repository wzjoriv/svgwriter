"""Drawing order: to_front, to_back, bring_forward, send_backward, swap, sort and z_index."""

import numpy as np
import pytest

import svgwriter as svg


def tags(parent):
    return [child.tag for child in parent]


@pytest.fixture
def trio():
    a, b, c = svg.rect(0, 0, 1, 1), svg.circle(0, 0, 1), svg.line(0, 0, 1, 1)
    return svg.group(a, b, c), a, b, c


def test_to_front_and_back(trio):
    g, a, b, c = trio
    assert a.to_front() is a
    assert tags(g) == ["circle", "line", "rect"]
    assert a.to_back() is a
    assert tags(g) == ["rect", "circle", "line"]


@pytest.mark.parametrize(("n", "expected"), [(1, ["circle", "rect", "line"]), (2, ["circle", "line", "rect"]),
                                             (9, ["circle", "line", "rect"]), (0, ["rect", "circle", "line"])])
def test_bring_forward_clamps(trio, n, expected):
    g, a, _, _ = trio
    assert a.bring_forward(n) is a
    assert tags(g) == expected


@pytest.mark.parametrize(("n", "expected"), [(1, ["rect", "line", "circle"]), (9, ["line", "rect", "circle"])])
def test_send_backward_clamps(trio, n, expected):
    g, _, _, c = trio
    assert c.send_backward(n) is c
    assert tags(g) == expected


@pytest.mark.parametrize("move", ["to_front", "to_back", "bring_forward", "send_backward"])
def test_moving_without_parent_raises(move):
    with pytest.raises(ValueError, match="no parent"):
        getattr(svg.rect(0, 0, 1, 1), move)()


def test_non_content_keeps_its_place():
    doc = svg.Document(10, 10)
    gradient = doc.linear_gradient()
    first, second = doc.rect(0, 0, 1, 1, fill=gradient), doc.circle(1, 1, 1)
    second.to_back()
    assert doc.root.children[0].tag == "defs"
    assert list(doc) == [second, first]
    first.bring_forward()
    assert list(doc) == [second, first]


def test_text_nodes_keep_their_places():
    text = svg.text("a", svg.tspan("b"), "c", svg.tspan("d"))
    tspan = text.children[1]
    assert isinstance(tspan, svg.Element)
    tspan.to_front()
    assert text.text_content == "adcb"


def test_drawing_order_keeps_layout_slots():
    a, b = svg.rect(0, 0, 10, 4), svg.rect(0, 0, 10, 4)
    row = svg.HStack(a, b, gap=2, fill="panel")
    a.to_front()
    row.settle()
    assert a.matrix.map(0, 0).x < b.matrix.map(0, 0).x
    assert row.children[0] is row.box
    assert list(row) == [b, a] and row[0] is b


def test_swap_siblings(trio):
    g, a, _, c = trio
    assert a.swap(c) is a
    assert tags(g) == ["line", "circle", "rect"]
    assert a.swap(a) is a


def test_swap_across_parents():
    a, b = svg.rect(0, 0, 1, 1), svg.circle(0, 0, 1)
    left, right = svg.group(svg.line(0, 0, 1, 1), a), svg.group(b)
    a.swap(b)
    assert tags(left) == ["line", "circle"] and tags(right) == ["rect"]
    assert a.parent is right and b.parent is left


def test_swap_errors():
    inner = svg.rect(0, 0, 1, 1)
    outer = svg.group(inner)
    svg.group(outer)
    with pytest.raises(ValueError, match="no parent"):
        inner.swap(svg.circle(0, 0, 1))
    with pytest.raises(ValueError, match="contains"):
        inner.swap(outer)
    with pytest.raises(ValueError, match="contains"):
        outer.swap(inner)


def test_sort_by_key_and_name():
    g = svg.group(*(svg.circle(0, 0, r) for r in (3, 1, 2)))
    assert g.sort(key="r") is g
    assert [c.r for c in g] == [1, 2, 3]
    g.sort(key=lambda c: -c.r)
    assert [c.r for c in g] == [3, 2, 1]
    g.sort(key="r", reverse=True)
    assert [c.r for c in g] == [3, 2, 1]


def test_z_is_python_side():
    dot = svg.circle(0, 0, 1)
    assert dot.z_index == 0
    dot.z_index = 2.5
    assert dot.z_index == 2.5 and "z=" not in str(dot)
    assert dot.clone().z_index == 2.5
    dot.z_index = None
    assert dot.z_index == 0


def test_light_z_stays_an_attribute():
    light = svg.elements.FePointLight(1, 2, 3)
    assert light.z == 3
    light.z = 5
    assert 'z="5"' in str(light)


def test_sort_by_z_is_stable():
    items = [svg.circle(0, 0, r) for r in range(5)]
    for item, depth in zip(items, (1, None, -1, 1, None), strict=True):
        item.z_index = depth
    g = svg.group(*items).sort(key="z_index")
    assert [c.r for c in g] == [2, 1, 4, 0, 3]


def test_document_sort():
    doc = svg.Document(10, 10)
    top, base = doc.circle(5, 5, 2), doc.circle(5, 5, 4)
    top.z_index = 1
    assert doc.sort(key="z_index") is doc
    assert list(doc) == [base, top]
    assert doc.root.children[0] is base


def test_batch_z_compact():
    dots = svg.batch.circles([0, 10, 20, 30], 0, [1, 2, 3, 4], fill=["red", "blue", "green", "black"])
    before = dots.to_string()
    dots.item_z = [3, 1, 2, 1]
    assert dots.to_string() == before
    dots.sort(key="z_index")
    assert dots.compact
    assert dots.column("cx").tolist() == [10, 30, 20, 0]
    assert dots.column("r").tolist() == [2, 4, 3, 1]
    assert dots.item_z.tolist() == [1, 1, 2, 3]
    assert [item.z_index for item in dots] == [1, 1, 2, 3]


def test_batch_z_reverse_and_scalar():
    dots = svg.batch.circles([0, 10, 20], 0, 1)
    dots.item_z = [1, 3, 2]
    assert dots.sort(key="z_index", reverse=True).column("cx").tolist() == [10, 20, 0]
    dots.item_z = 7
    assert dots.item_z.tolist() == [7, 7, 7]
    with pytest.raises(ValueError):
        dots.item_z = [1, 2]


def test_batch_z_polylines_and_transforms():
    lines = svg.batch.polylines([np.zeros((2, 2)), np.ones((3, 2)), np.full((1, 2), 2.0)])
    lines.translate([0, 5, 9])
    expected = [lines.item_markup()[i] for i in (2, 0, 1)]
    lines.item_z = [1, 2, 0]
    assert lines.sort(key="z_index").item_markup() == expected


def test_batch_z_expanded():
    dots = svg.batch.circles([0, 10, 20], 0, 1).expand()
    dots.item_z = [2, 0, 1]
    assert [item.z_index for item in dots] == [2, 0, 1]
    dots.sort(key="z_index")
    assert [item.cx for item in dots] == [10, 20, 0]


def test_batch_sort_other_key_expands():
    dots = svg.batch.instances(svg.rect(0, 0, 1, 1), [0, 10], 0)
    dots.sort(key=lambda item: -item.matrix.e)
    assert not dots.compact and dots.shape is not None


def test_z_keyword_sets_the_depth_except_on_lights():
    rect = svg.rect(width=1, height=1, z_index=3)
    assert rect.z_index == 3 and "z=" not in str(rect)
    assert svg.group(z_index=-1).z_index == -1 and svg.circle(0, 0, 1, z_index=2).z_index == 2
    assert 'z="3"' in str(svg.elements.FePointLight(1, 2, 3)) and 'z="4"' in str(svg.elements.FeSpotLight(z=4))


def test_z_names_z_index() -> None:
    with pytest.raises(AttributeError, match="z_index"):
        _ = svg.rect(0, 0, 1, 1).z
    with pytest.raises(TypeError, match="z_index"):
        svg.rect(0, 0, 1, 1, z=2)
    with pytest.raises(AttributeError, match="add"):
        svg.group().append(svg.rect(0, 0, 1, 1))
    with pytest.raises(TypeError, match="attributes="):
        svg.rect(0, 0, 1, 1, attrs={"data-a": 1})
    with pytest.raises(TypeError, match="tips"):
        svg.paths.star(0, 0, 10, points=5)
