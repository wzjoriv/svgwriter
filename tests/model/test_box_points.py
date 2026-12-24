from __future__ import annotations

import pickle

import pytest

import svgwriter as svg
from svgwriter.model._box_points import BOX_POINTS

BOXES = [svg.BBox, svg.ViewBox]


@pytest.mark.parametrize("kind", BOXES)
@pytest.mark.parametrize("name", list(BOX_POINTS))
def test_every_box_reads_the_same_named_points(kind, name):
    box = kind(-10, 20, 40, 30)
    fx, fy = BOX_POINTS[name]
    assert box.point(name) == (-10 + fx * 40, 20 + fy * 30)
    if hasattr(type(box), name) and name not in ("left", "right", "top", "bottom"):
        assert getattr(box, name) == box.point(name)


@pytest.mark.parametrize("kind", BOXES)
def test_every_box_has_the_edges(kind):
    box = kind(-10, 20, 40, 30)
    assert (box.left, box.top, box.right, box.bottom) == (-10, 20, 30, 50)
    assert box.center == (10, 35)


@pytest.mark.parametrize("kind", BOXES)
def test_a_box_stays_a_named_tuple(kind):
    box = kind(1, 2, 3, 4)
    assert tuple(box) == (1, 2, 3, 4)
    assert pickle.loads(pickle.dumps(box)) == box
    assert type(box._replace(width=5)) is kind
    assert repr(box).startswith(f"{kind.__name__}(")
    with pytest.raises(AttributeError):
        box.extra = 1


@pytest.mark.parametrize("kind", BOXES)
def test_unknown_point_names_list_the_choices(kind):
    with pytest.raises(ValueError, match="top_left"):
        kind(0, 0, 1, 1).point("upper_left")


def test_a_document_page_is_read_like_an_element_box():
    doc = svg.Document(200, 100)
    assert doc.view_box.center == (100, 50)
    assert doc.view_box.bottom_right == (200, 100)
    dot = doc.circle(0, 0, 5).place(doc.view_box.top_right, at="top_right")
    assert dot.bbox.top_right == (200, 0)  # type: ignore[union-attr]
    assert svg.rect(0, 0, 10, 10).align(doc.view_box, "bottom_left").bbox.bottom_left == (0, 100)  # type: ignore[union-attr]


@pytest.mark.parametrize("kind", BOXES)
@pytest.mark.parametrize(("by", "edges"), [(10, (10, 10, 10, 10)), ((5, 20), (5, 20, 5, 20)),
                                            ((1, 2, 3, 4), (1, 2, 3, 4)), ("0.5in", (48, 48, 48, 48))])
def test_inset_moves_each_edge_in_and_grow_moves_it_out(kind, by, edges):
    top, right, bottom, left = edges
    box = kind(0, 0, 200, 150)
    inner, outer = box.inset(by), box.grow(by)
    assert type(inner) is kind and type(outer) is kind
    assert (inner.left, inner.top, inner.right, inner.bottom) == (left, top, 200 - right, 150 - bottom)
    assert (outer.left, outer.top, outer.right, outer.bottom) == (-left, -top, 200 + right, 150 + bottom)
    assert box.inset(by).grow(by) == box


@pytest.mark.parametrize("kind", BOXES)
def test_a_negative_inset_grows_and_an_overlarge_one_shrinks_to_the_middle(kind):
    box = kind(0, 0, 20, 10)
    assert box.inset(-5) == box.grow(5)
    assert box.inset((0, 15)) == kind(10, 0, 0, 10)
    assert box.inset((8, 0)) == kind(0, 5, 20, 0)


@pytest.mark.parametrize("kind", BOXES)
def test_inset_rejects_a_padding_of_three(kind):
    with pytest.raises(ValueError, match="top, right, bottom, left"):
        kind(0, 0, 1, 1).inset((1, 2, 3))


@pytest.mark.parametrize("kind", BOXES)
def test_inset_names_percentages_as_the_problem(kind):
    with pytest.raises(ValueError, match="not percentages"):
        kind(0, 0, 10, 10).grow("10%")
