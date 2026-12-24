"""3D layouts: stacks, grids and arcs place their children from their bounds, on top of the children's own transforms."""

from typing import Any

import numpy as np
import pytest

from svgwriter import scene3d


def _cube(size: float = 1.0) -> scene3d.Mesh:
    return scene3d.box(size, size, size)


def _bounds(node: scene3d.Node) -> tuple[np.ndarray, np.ndarray]:
    box = node.bbox
    assert box is not None
    return np.array(box.low), np.array(box.high)


def _center(node: scene3d.Node) -> np.ndarray:
    low, high = _bounds(node)
    return (low + high) / 2


@pytest.mark.parametrize(("axis", "index"), [("x", 0), ("y", 1), ("z", 2)])
def test_a_stack_lines_children_up_gap_apart_and_centered(axis: Any, index: int) -> None:
    stack = scene3d.Stack3D(_cube(1), _cube(2), _cube(1), axis=axis, gap=0.5)
    low, high = _bounds(stack)
    assert low[index] == pytest.approx(-2.5) and high[index] == pytest.approx(2.5)
    assert [_center(child)[index] for child in stack] == pytest.approx([-2.0, 0.0, 2.0])


@pytest.mark.parametrize(("align", "bottom"), [("start", -1.0), ("center", -0.5), ("end", 0.0)])
def test_stack_align_places_children_across_the_axis(align: Any, bottom: float) -> None:
    stack = scene3d.Stack3D(_cube(2), _cube(1), align=align)
    assert _bounds(stack.children[1])[0][1] == pytest.approx(bottom)


def test_a_layout_follows_its_children_and_options() -> None:
    stack = scene3d.Stack3D(_cube(), _cube())
    third = stack.add(_cube())
    assert _center(third)[0] == pytest.approx(1.0)
    stack.gap = 1
    assert _center(third)[0] == pytest.approx(2.0)
    third.scale(3)
    assert _center(stack.children[0])[0] == pytest.approx(-3.0)
    stack.remove(stack.children[1])
    assert _center(stack.children[0])[0] == pytest.approx(-2.0)


def test_a_child_keeps_its_own_transform_in_its_slot() -> None:
    lifted = _cube().translate(0, 2, 0).rotate_y(45)
    scene3d.Stack3D(_cube(), lifted, align="start")
    assert lifted.position == pytest.approx((0, 2, 0))
    assert np.asarray(lifted.world_matrix)[1, 3] == pytest.approx(0.0)
    assert _bounds(lifted)[0][1] == pytest.approx(-0.5)


def test_world_matrix_and_rendering_see_the_layout() -> None:
    world = scene3d.World()
    row = world.add(scene3d.Stack3D(_cube(), _cube(), gap=1)).translate(0, 0, -3)
    marker = row.add(scene3d.Node())
    assert np.asarray(marker.world_matrix)[:3, 3] == pytest.approx([2, 0, -3])
    view = scene3d.View3D(world, scene3d.OrthographicCamera(height=6).orbit(distance=10), width=200, height=200)
    assert view.project((-1.5, 0, -3)).x == pytest.approx(view.project(_center(row.children[0]) + (0, 0, -3)).x)


def test_empty_nodes_take_up_a_point() -> None:
    stack = scene3d.Stack3D(scene3d.Node(), scene3d.Node(), scene3d.Node(), gap=2)
    assert [np.asarray(node.world_matrix)[0, 3] for node in stack] == pytest.approx([-2, 0, 2])
    assert scene3d.Stack3D().bbox is None


def test_a_grid_fills_rows_with_columns_as_wide_as_their_widest_child() -> None:
    grid = scene3d.Grid3D(_cube(1), _cube(2), _cube(1), _cube(1), columns=2, gap=(0.5, 1))
    centers = [_center(child) for child in grid]
    assert [c[0] for c in centers] == pytest.approx([-1.25, 0.75, -1.25, 0.75])
    assert [c[2] for c in centers] == pytest.approx([-1.0, -1.0, 1.5, 1.5])


def test_an_upright_grid_reads_top_to_bottom_and_aligns_to_the_top() -> None:
    grid = scene3d.Grid3D(_cube(2), _cube(1), _cube(1), columns=2, plane="xy", align="start")
    assert _bounds(grid.children[1])[1][1] == pytest.approx(1.5)
    assert _center(grid.children[2])[1] < _center(grid.children[0])[1]


def test_a_full_span_arc_spaces_children_around_a_circle_facing_out() -> None:
    ring = scene3d.Arc3D(*(scene3d.Node() for _ in range(4)), radius=2, span=360)
    positions = [np.asarray(node.world_matrix)[:3, 3] for node in ring]
    assert np.allclose(positions, [[0, 0, 2], [2, 0, 0], [0, 0, -2], [-2, 0, 0]])
    turned = np.asarray(ring.children[1].world_matrix)[:3, :3] @ [0, 0, 1]
    assert np.allclose(turned, [1, 0, 0])


def test_a_fan_about_z_goes_left_to_right_and_leans_out() -> None:
    fan = scene3d.Arc3D(*(scene3d.plane(0.6, 0.9).rotate_x(90) for _ in range(3)), axis="z", radius=1, step=20)
    xs = [_center(card)[0] for card in fan]
    assert xs[0] < xs[1] < xs[2] and xs[1] == pytest.approx(0)
    up = np.asarray(fan.children[2].world_matrix)[:3, :3] @ [0, 0, -1]
    assert up[0] > 0


def test_an_arc_spaced_by_gap_keeps_neighbors_apart_along_it() -> None:
    arc = scene3d.Arc3D(_cube(0.5), _cube(0.5), radius=1, gap=0.5, align="start")
    assert arc.angles([(np.full(3, -0.25), np.full(3, 0.25))] * 2) == pytest.approx([-np.degrees(0.5), np.degrees(0.5)])
    assert np.asarray(arc.children[0].world_matrix)[2, 3] == pytest.approx(1.25 * np.cos(0.5))


def test_an_arc_that_does_not_face_only_moves_children() -> None:
    arc = scene3d.Arc3D(_cube(), _cube(), span=180, face=False)
    assert all(np.allclose(np.asarray(child.world_matrix)[:3, :3], np.eye(3)) for child in arc)
    assert np.allclose([_center(child) for child in arc], [[-1, 0, 0], [1, 0, 0]])


def _bad(value: str) -> Any:
    return value


@pytest.mark.parametrize(("make", "message"), [
    (lambda: scene3d.Stack3D(align=_bad("stretch")), "unknown align"),
    (lambda: scene3d.Stack3D(axis=_bad("w")), "unknown axis"),
    (lambda: scene3d.Grid3D(columns=0), "whole number of columns"),
    (lambda: scene3d.Grid3D(columns=2, plane=_bad("yz")), "unknown plane"),
    (lambda: scene3d.Arc3D(span=90, step=10), "not both"),
    (lambda: scene3d.Arc3D(radius=0), "above 0"),
])
def test_bad_options_raise(make: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()  # type: ignore[operator]


def test_world_boxes_and_points_follow_ancestors_and_layouts() -> None:
    world = scene3d.World()
    row = world.add(scene3d.Stack3D(scene3d.box(1, 1, 1), scene3d.box(1, 2, 1), gap=1)).translate(0, 5, 0)
    right = row.children[1]
    assert right.bbox == (0.5, -1.0, -0.5, 1.0, 2.0, 1.0)
    box = right.world_bbox
    assert box == (0.5, 4.0, -0.5, 1.0, 2.0, 1.0)
    assert box is not None and box.point("center", "end", "center") == (1.0, 6.0, 0.0) == box.top_center
    assert box.point("start", 0.25, "end") == (0.5, 4.5, 0.5)
    assert right.world_position == (1.0, 5.0, 0.0) and row.world_bbox == row.bbox
    spot = row.add(scene3d.Node())
    assert spot.world_bbox is None and spot.bbox is None
    hidden = world.add(scene3d.Group3D())
    assert hidden.world_bbox is None
    with pytest.raises(ValueError, match="y is one of"):
        box.point("start", "top", "end")
    for old in ("bounds", "world_bounds", "world_point"):
        with pytest.raises(AttributeError, match="is gone; use .*bbox"):
            getattr(right, old)


@pytest.mark.parametrize("make", [lambda: scene3d.Stack3D(scene3d.box()), lambda: scene3d.Grid3D(scene3d.box(), columns=1),
                                  lambda: scene3d.Arc3D(scene3d.box())])
def test_assigning_align_names_align_items_and_keeps_the_method(make):
    layout = make()
    with pytest.raises(AttributeError, match="stored as align_items: assign align_items"):
        layout.align = "end"
    assert callable(layout.align)
    layout.align_items = "end"
    assert layout.align_items == "end"
