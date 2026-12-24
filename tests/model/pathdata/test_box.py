from __future__ import annotations

import pickle

import pytest

import svgwriter as svg
from svgwriter.model.pathdata._constants import BOX_POINTS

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
    assert dot.bbox.top_right == (200, 0)
    assert svg.rect(0, 0, 10, 10).align(doc.view_box, "bottom_left").bbox.bottom_left == (0, 100)
