"""Empty boxes: what ``bbox`` gives for an element with nothing to measure, and how unions and layouts skip it."""

import pickle

import pytest

import svgwriter as svg
from svgwriter.library import scene3d


def test_an_empty_group_has_an_empty_box_at_its_origin():
    box = svg.group().translate(5, 7).bbox
    assert box.empty and not box
    assert (box.x, box.y, box.width, box.height) == (5.0, 7.0, 0.0, 0.0)


def test_a_drawn_element_has_a_box_that_is_not_empty():
    box = svg.rect(1, 2, 3, 4).bbox
    assert not box.empty and box
    assert box == svg.BBox(1, 2, 3, 4)


def test_empty_at_names_the_point_and_round_trips():
    box = svg.BBox.empty_at(3, 4)
    assert repr(box) == "BBox.empty_at(3.0, 4.0)"
    again = pickle.loads(pickle.dumps(box))
    assert again.empty and (again.x, again.y) == (3.0, 4.0)
    assert not box._replace(width=2).empty


@pytest.mark.parametrize("empty", [svg.BBox.empty_at(), svg.BBox.empty_at(-50, 80)])
def test_unions_skip_empty_boxes_wherever_they_sit(empty):
    real = svg.BBox(10, 10, 5, 5)
    assert real.union(empty) == real and empty.union(real) == real
    assert empty.union(svg.BBox.empty_at(1, 1)).empty


def test_a_group_ignores_its_empty_children():
    assert svg.group(svg.rect(10, 10, 5, 5), svg.group().translate(-40, -40)).bbox == svg.BBox(10, 10, 5, 5)


def test_a_layout_lays_out_an_empty_child_without_growing():
    row = svg.HStack(svg.rect(0, 0, 10, 10), svg.group(), svg.rect(0, 0, 10, 10), gap=0)
    assert row.bbox.width == 20


def test_an_empty_document_measures_an_empty_box():
    assert svg.Document().content_bbox().empty


def test_from_points_of_nothing_is_empty():
    assert svg.BBox.from_points([]).empty
    assert svg.PathData().bbox.empty


def test_an_empty_3d_box_is_skipped_by_unions():
    empty = scene3d.BBox3D.empty_at(1, 2, 3)
    real = scene3d.BBox3D.from_points([(0, 0, 0), (1, 1, 1)])
    assert empty.empty and not empty
    assert empty.union(real) == real and real.union(empty) == real
    assert scene3d.BBox3D.from_points([]).empty


def test_required_attributes_read_their_initial_value():
    circle = svg.circle(1, 2, 3)
    del circle.r
    assert circle.r == 0.0
    circle.cx = None
    assert circle.cx == 0.0
    assert circle.opacity is None and svg.rect(0, 0, 1, 1).rx is None


def test_a_linked_image_has_no_pixels():
    linked = svg.Image(href="photo.png", width=10, height=10)
    assert not linked.has_pixels
    with pytest.raises(TypeError, match="pixels"):
        _ = linked.pixels
