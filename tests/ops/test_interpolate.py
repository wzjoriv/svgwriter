import numpy as np
import pytest

import vecscript as vs
from vecscript._internal._flat._flatten import polylines
from vecscript.library.paths import star


def test_numbers_points_colors_and_discrete_values():
    assert vs.ops.interpolate(0, 10, 0.25) == 2.5
    assert vs.ops.interpolate((0, 0), (10, 20), 0.5) == (5, 10)
    assert vs.ops.interpolate("red", "blue", 0.5).hex == "#800080"


def test_values_that_do_not_blend_raise():
    with pytest.raises(TypeError, match="cannot interpolate int and str"):
        vs.ops.interpolate(1, "bold", 0.5)
    with pytest.raises(TypeError):
        vs.ops.interpolate("none", "red", 0.5)


def test_attributes_that_do_not_blend_switch_halfway():
    a, b = vs.rect(0, 0, 10, 10, fill="none"), vs.rect(0, 0, 10, 10, fill="red")
    assert vs.ops.interpolate(a, b, 0.4).get("fill") == "none"
    assert str(vs.ops.interpolate(a, b, 0.6).get("fill")) in ("red", "#ff0000")


def test_matrix_turns_the_short_way():
    a, b = vs.Matrix.rotate(350), vs.Matrix.rotate(10)
    assert vs.ops.interpolate(a, b, 0.5).decompose().angle == pytest.approx(0, abs=1e-9)


def test_same_shape_elements_blend_attributes_and_transform():
    a = vs.rect(0, 0, 10, 10, fill="red")
    b = vs.rect(10, 0, 20, 10, fill="blue").rotate(90)
    mid = vs.ops.interpolate(a, b, 0.5)
    assert mid.tag == "rect" and (mid.x, mid.width) == (5, 15) and mid.fill.hex == "#800080"
    assert str(vs.ops.interpolate(vs.rect(0, 0, 10, 10), vs.rect(0, 0, 10, 10).rotate(90), 0.5).matrix) == "rotate(45 5 5)"
    assert a.x == 0 and b.x == 10


def test_polygons_with_equal_point_counts_blend_points():
    mid = vs.ops.interpolate(vs.Polygon([(0, 0), (1, 0), (0, 1)]), vs.Polygon([(0, 0), (3, 0), (0, 3)]), 0.5)
    assert mid.tag == "polygon" and np.asarray(mid.points).tolist() == [[0, 0], [2, 0], [0, 2]]


@pytest.mark.parametrize("t", [0.0, 1.0])
def test_morph_endpoints_match_the_shapes(t):
    a, b = star(50, 50, 40), vs.circle(50, 50, 30)
    morph = vs.ops.interpolate(a, b, t)
    expected = (a if t == 0 else b).bbox
    assert morph.tag == "path"
    assert morph.bbox == pytest.approx(expected, abs=0.05)


def test_morph_handles_different_subpath_counts():
    ring = vs.circle(0, 0, 10) - vs.circle(0, 0, 5)
    mid = vs.ops.interpolate(vs.rect(-10, -10, 20, 20), ring, 0.5)
    assert len(mid.d.subpaths()) == 2


def test_item_assignment_replaces_in_place():
    doc = vs.Document(10, 10)
    doc.rect(0, 0, 1, 1, id="a")
    doc.rect(2, 2, 1, 1)
    doc[0] = vs.circle(1, 1, 1)
    assert [e.tag for e in doc] == ["circle", "rect"] and doc[0].id == "a"
    group = vs.group(vs.rect(0, 0, 1, 1), vs.rect(0, 0, 1, 1))
    group[1] = vs.circle(0, 0, 1)
    assert [e.tag for e in group] == ["rect", "circle"]


def _filled_area(path):
    total = 0.0
    for points, _ in polylines(path.d, 0.05):
        xy = np.asarray(points)
        total += float(np.dot(xy[:, 0], np.roll(xy[:, 1], -1)) - np.dot(np.roll(xy[:, 0], -1), xy[:, 1])) / 2
    return abs(total)


RING = vs.circle(0, 0, 40) - vs.circle(0, 0, 20)


@pytest.mark.parametrize("a, b", [
    (RING, star(0, 0, 45, tips=5)),
    (vs.rect(-35, -35, 70, 70), vs.circle(0, 0, 40)),
    (vs.circle(0, 0, 40), vs.Polygon([(0, -45), (40, 30), (-40, 30)])),
    (vs.Path(vs.ops.text_outline("A", font_size=100)), vs.Path(vs.ops.text_outline("B", font_size=100))),
])
def test_morph_does_not_twist(a, b):
    ends = [_filled_area(vs.ops.interpolate(a, b, t)) for t in (0, 1)]
    middle = _filled_area(vs.ops.interpolate(a, b, 0.5))
    assert 0.7 * min(ends) < middle < 1.3 * max(ends)


def test_morph_pairs_outlines_with_outlines_and_holes_with_holes():
    letter = vs.Path(vs.ops.text_outline("B", font_size=100))
    assert len(letter.d.subpaths()) == 3
    for t in (0, 0.5, 1):
        assert len(vs.ops.interpolate(letter, RING, t).d.subpaths()) == 3
    gone = vs.ops.interpolate(RING, vs.circle(0, 0, 40), 1)
    hole = gone.d.subpaths()[1].bbox
    assert hole.width == pytest.approx(0, abs=1e-9) and hole.height == pytest.approx(0, abs=1e-9)


def test_morph_is_deterministic_and_symmetric_at_the_ends():
    a, b = vs.Path(vs.ops.text_outline("A", font_size=100)), RING
    assert str(vs.ops.interpolate(a, b, 0.3).d) == str(vs.ops.interpolate(a.clone(), b.clone(), 0.3).d)
    assert vs.ops.interpolate(a, b, 0).bbox == pytest.approx(a.bbox, abs=0.05)
