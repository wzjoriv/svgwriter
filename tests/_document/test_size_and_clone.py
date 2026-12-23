"""Document width/height and clone()."""

from __future__ import annotations

import copy

import pytest

import svgwriter as svg


def test_width_height_follow_matching_viewbox():
    doc = svg.Document(100, 50)
    assert (doc.width, doc.height) == (100.0, 50.0)
    doc.width, doc.height = 200, 80
    assert tuple(doc.root.view_box) == (0, 0, 200, 80)
    assert doc.width == 200


def test_other_viewbox_is_kept():
    doc = svg.Document(100, 50, view_box=(0, 0, 10, 5))
    doc.width = 300
    assert tuple(doc.root.view_box) == (0, 0, 10, 5) and doc.width == 300


def test_units_and_auto_size():
    page = svg.Document(size="a4")
    page.width = "10cm"
    assert page.root.view_box.width == 100.0
    auto = svg.Document()
    assert auto.width is None
    auto.width = 40
    assert auto.width == 40 and auto.root.view_box is None
    auto.width = None
    assert auto.width is None


def test_clone_is_deep():
    doc = svg.Document(60, 40, color_scheme="dark")
    doc.circle(20, 20, 10, fill=doc.linear_gradient()).as_role("accent")
    twin = doc.clone()
    assert twin.to_string() == doc.to_string() and twin.theme is doc.theme
    twin.rect(0, 0, 5, 5)
    twin.width = 99
    assert len(twin.root) == len(doc.root) + 1 and doc.width == 60
    assert copy.deepcopy(doc).to_string() == doc.to_string() and doc.copy().to_string() == doc.to_string()


def test_size_reads_back_width_and_height():
    assert svg.Document(100, 50).size == (100.0, 50.0)
    assert svg.Document(size="a4").size == (svg.mm(210), svg.mm(297))
    assert svg.Document().size == (None, None)


@pytest.mark.parametrize(("doc", "expected"), [
    (svg.Document(size="a4"), (0, 0, 210, 297)),
    (svg.Document(100, 50), (0, 0, 100, 50)),
    (svg.Document("1in", "2in"), (0, 0, 1, 2)),
])
def test_view_box_is_the_page_area_in_user_units(doc, expected):
    assert tuple(doc.view_box) == pytest.approx(expected)


def test_a_size_without_a_view_box_is_in_css_pixels():
    doc = svg.Document()
    doc.root.update(width="1in", height=30)
    assert tuple(doc.view_box) == pytest.approx((0, 0, 96, 30))


def test_an_auto_sized_view_box_is_the_content_the_output_will_use():
    doc = svg.Document()
    with pytest.raises(ValueError, match="give the Document a size"):
        _ = doc.view_box
    doc.rect(10, 10, 20, 20)
    assert tuple(doc.view_box) == (10, 10, 20, 20)
    assert doc.auto_size


def test_setting_the_view_box_sets_the_roots():
    doc = svg.Document(100, 50)
    doc.view_box = (0, 0, 10, 5)
    assert tuple(doc.root.view_box) == (0, 0, 10, 5)
    doc.view_box = None
    assert doc.root.view_box is None and tuple(doc.view_box) == (0, 0, 100, 50)
