"""3D modeling basics: boxes with named points, pivots and mirrors, placement, clones, lengths, measures and curves."""

from __future__ import annotations

import copy
import math

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d


def test_bbox_has_27_named_points_and_2d_style_edges() -> None:
    box = scene3d.BBox3D(0.0, 0.0, 0.0, 2.0, 4.0, 6.0)
    names = box.point_names()
    assert len(names) == len(set(names)) == 27
    for name in names:
        assert getattr(box, name) == box.point(name)
    assert box.top_left_front == (0, 4, 6) and box.bottom_right_back == (2, 0, 0) and box.center == (1, 2, 3)
    assert box.point("front") == box.center_center_front == box.point("center_center_front")
    assert box.point("front_top_left") == box.top_left_front
    assert box.point("centre_middle_back") == box.center_center_back
    assert (box.left, box.right, box.bottom, box.top, box.back, box.front) == (0, 2, 0, 4, 0, 6)
    with pytest.raises(ValueError, match="names the vertical side twice"):
        box.point("top_bottom")
    with pytest.raises(ValueError, match="unknown point name"):
        box.point("upper")
    with pytest.raises(TypeError, match="one name or three places"):
        box.point(0.5, 0.5)  # type: ignore[call-overload]
    assert box.union(scene3d.BBox3D(-1, 0, 0, 1, 1, 1)).low == (-1, 0, 0)
    assert box.contains((1, 4, 0)) and not box.contains((3, 0, 0))


def test_point3d_is_a_vector_like_point() -> None:
    point = scene3d.Point3D(1.0, 2.0, 3.0)
    assert point + 1 == (2, 3, 4) and 1 - point == (0, -1, -2) and point / 2 == (0.5, 1, 1.5)
    assert np.asarray(point).tolist() == [1, 2, 3] and abs(scene3d.Point3D(0, 3, 4)) == 5
    with pytest.raises(TypeError, match="triple"):
        point + (1, 2)  # type: ignore[operator]


@pytest.mark.parametrize("turn", ["rotate_x", "rotate_y", "rotate_z"])
def test_turns_about_a_named_point_keep_that_point_still(turn: str) -> None:
    node = scene3d.box(1, 2, 3).translate(5, 1, -2)
    before = node.bbox
    assert before is not None
    pivot = before.bottom_left_back
    getattr(node, turn)(37, about="bottom_left_back")
    assert node._from_world(np.asarray(pivot)).tolist() == pytest.approx(list(pivot))
    corner = np.asarray(node.t) @ np.array([-0.5, -1.0, -1.5, 1.0])
    assert corner[:3] == pytest.approx(list(pivot))


def test_pivots_take_points_and_local_frames() -> None:
    hinge = scene3d.box(2, 0.1, 1).rotate3d(1, 0, 0, -90, about=(0, 0, -0.5))
    assert hinge.bbox is not None and hinge.bbox.back == pytest.approx(-0.55)
    local = scene3d.Node().translate(1, 0, 0).rotate_y(90, about=(0, 0, 1), local=True)
    assert local.position == pytest.approx((0.0, 0.0, 1.0), abs=1e-12)
    grown = scene3d.box().translate(0, 0.5, 0).scale(2, about="bottom")
    assert grown.bbox == pytest.approx((-1, 0, -1, 2, 2, 2))
    with pytest.raises(ValueError, match="unknown point name"):
        scene3d.box().rotate_y(10, about="nowhere")
    assert scene3d.Group3D().rotate_y(90, about="top").position == (0, 0, 0)


def test_flips_mirror_across_planes_and_keep_faces_outward() -> None:
    wedge = scene3d.extrude([(0, 0), (2, 0), (0, 1)], 1)
    flipped = wedge.clone().flip_x(about=(0, 0, 0))
    assert flipped.bbox == pytest.approx((-2, 0, -0.5, 2, 1, 1))
    assert wedge.clone().flip_y(about="bottom").bbox == pytest.approx((0, -1, -0.5, 2, 1, 1))
    assert wedge.clone().translate(0, 0, 3).flip_z(about=(0, 0, 0)).position == (0, 0, -3)
    camera = scene3d.PerspectiveCamera().orbit(azimuth=20, elevation=20, distance=6)
    shown = [len(scene3d.View3D(mesh, camera).faces) for mesh in (wedge, flipped)]
    assert shown[0] > 0 and shown[1] > 0
    assert flipped.flip_x(about=(0, 0, 0)).t.is_identity


def test_placement_words_line_nodes_up_in_the_world() -> None:
    world = scene3d.World()
    table = world.add(scene3d.Group3D()).translate(0, 1, 0)
    top = table.add(scene3d.box(2, 0.1, 1)).translate(0, 0.05, 0)
    cup = world.add(scene3d.cylinder(0.1, 0.3)).align(top, "bottom", to="top")
    assert cup.world_bbox is not None and cup.world_bbox.bottom == pytest.approx(1.1)
    lamp = table.add(scene3d.sphere(0.2)).above(scene3d.BBox3D(0, 0, 0, 1, 1, 1), gap=0.5, align="front")
    assert lamp.bbox is not None and lamp.bbox.bottom == pytest.approx(1.5) and lamp.bbox.front == pytest.approx(1)
    a = world.add(scene3d.box())
    for word, check in (("right_of", lambda box: box.left == pytest.approx(0.75)),
                        ("left_of", lambda box: box.right == pytest.approx(-0.75)),
                        ("above", lambda box: box.bottom == pytest.approx(0.75)),
                        ("below", lambda box: box.top == pytest.approx(-0.75)),
                        ("in_front_of", lambda box: box.back == pytest.approx(0.75)),
                        ("behind", lambda box: box.front == pytest.approx(-0.75))):
        b = getattr(world.add(scene3d.box(0.5, 0.5, 0.5)), word)(a, gap=0.25)
        assert check(b.bbox), word
    assert world.add(scene3d.box()).place((1, 2, 3), at="bottom_left_back").bbox.low == (1, 2, 3)
    with pytest.raises(TypeError, match="shows something"):
        world.add(scene3d.box()).align(scene3d.Group3D())
    with pytest.raises(TypeError, match="shows something"):
        scene3d.Group3D().align(a)


def test_distribute_spaces_nodes_evenly_or_by_gap() -> None:
    crates = [scene3d.box(size, 1, 1) for size in (1.0, 2.0, 1.0, 1.0)]
    crates[-1].translate(0, 0, 0).translate(9, 0, 0)
    scene3d.distribute(crates)
    lefts = [crate.bbox.left for crate in crates]  # type: ignore[union-attr]
    rights = [crate.bbox.right for crate in crates]  # type: ignore[union-attr]
    gaps = np.subtract(lefts[1:], rights[:-1])
    assert gaps == pytest.approx([gaps[0]] * 3) and lefts[0] == -0.5
    scene3d.distribute(crates, "y", gap="0in")
    assert [crate.bbox.bottom for crate in crates] == pytest.approx([-0.5, 0.5, 1.5, 2.5])  # type: ignore[union-attr]
    with pytest.raises(ValueError, match="axis is one of"):
        scene3d.distribute(crates, "w")  # type: ignore[arg-type]


def test_place_along_follows_3d_and_floor_paths() -> None:
    car = scene3d.box(2, 1, 1).place_along([(0, 0, 0), (0, 0, -4)], 0.5)
    assert car.position == pytest.approx((0, 0, -2))
    x_axis = np.asarray(car.t)[:3, 0]
    assert x_axis == pytest.approx([0, 0, -1], abs=1e-12)
    still = scene3d.box().rotate_y(30).place_along("M0 0 H200", "1in", by="length", orient=False)
    assert still.position == pytest.approx((96, 0, 0)) and np.asarray(still.t)[0, 2] == pytest.approx(0.5)
    big = scene3d.box().scale(3).place_along("M0 0 V4", 1.0)
    assert np.linalg.norm(np.asarray(big.t)[:3, 0]) == pytest.approx(3) and big.position == pytest.approx((0, 0, 4))
    with pytest.raises(ValueError, match="no length"):
        scene3d.box().place_along([(1, 1, 1), (1, 1, 1)])


def test_clone_copies_the_subtree_detached_and_shares_geometry() -> None:
    world = scene3d.World()
    group = world.add(scene3d.Group3D(name="pair"))
    ball = group.add(scene3d.sphere(name="ball")).translate(0, 1, 0)
    twin = group.clone()
    assert twin.parent is None and twin is not group and twin.name == "pair"
    twin_ball = twin["ball"]
    assert twin_ball is not ball and twin_ball.parent is twin
    assert twin_ball.vertices is ball.vertices and twin_ball.material is ball.material  # type: ignore[attr-defined]
    twin_ball.translate(5, 0, 0)
    assert ball.position == (0, 1, 0)
    assert len(world) == 1 and world.add(twin).parent is world and len(world) == 2


def test_lengths_with_units_convert_and_relative_ones_raise() -> None:
    assert scene3d.box("1in", 1, 1).bbox.width == pytest.approx(96)  # type: ignore[union-attr]
    assert scene3d.Node().translate("1in", svg.mm(25.4), 0).position == pytest.approx((96, 96, 0))
    assert scene3d.Stack3D(gap="1in").gap == pytest.approx(96)
    assert scene3d.Arc3D(radius="1in").radius == pytest.approx(96)
    assert scene3d.Ground("1in").y == pytest.approx(96)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="absolute unit"):
        scene3d.box("50%")
    with pytest.raises(ValueError, match="number or a length"):
        scene3d.Node().translate("far")


def test_measures_of_closed_and_open_meshes() -> None:
    crate = scene3d.box(2, 3, 4)
    assert crate.closed and crate.area == pytest.approx(52) and crate.volume == pytest.approx(24)
    assert crate.translate(9, 0, 0).centroid == pytest.approx((0, 0, 0))
    ball = scene3d.sphere(1, segments=96, rings=48)
    assert ball.volume == pytest.approx(4 / 3 * math.pi, rel=2e-3) and ball.area == pytest.approx(4 * math.pi, rel=2e-3)
    frame = scene3d.extrude("M0 0 H4 V4 H0 Z M1 1 H3 V3 H1 Z", 1)
    assert frame.closed and frame.volume == pytest.approx(12) and frame.area == pytest.approx(2 * 12 + 16 + 8)
    floor = scene3d.plane(2, 3)
    assert not floor.closed and floor.area == pytest.approx(6) and floor.centroid == pytest.approx((0, 0, 0))
    with pytest.raises(ValueError, match="not closed"):
        _ = floor.volume
    assert scene3d.torus(1, 0.25).closed and scene3d.capsule().closed and scene3d.text("o").closed
    mirrored = crate.transformed(np.diag([-1.0, 1.0, 1.0, 1.0]))
    assert mirrored.closed and mirrored.volume == pytest.approx(24)


def test_sections_and_projections_are_flat_paths() -> None:
    crate = scene3d.box(2, 1, 4)
    assert crate.section("y", 0).bbox == pytest.approx((-1, -2, 2, 4))
    assert crate.section("z", 0).bbox == pytest.approx((-1, -0.5, 2, 1))
    assert crate.section("x", 0).bbox == pytest.approx((-2, -0.5, 4, 1))
    assert str(crate.section("y", 5).d) == ""
    ring = scene3d.torus(1, 0.25, segments=24, rings=12).section("y", 0.1)
    assert len(ring.d.subpaths()) == 2 and ring.fill_rule == "evenodd"
    tilted = crate.section((0, 1, 1), 0)
    assert tilted.bbox is not None and tilted.bbox.width == pytest.approx(2)
    assert crate.projection("front").bbox == pytest.approx((-1, -0.5, 2, 1))
    assert crate.projection("right").bbox == pytest.approx((-2, -0.5, 4, 1))
    assert scene3d.plane(2, 2).projection("bottom").bbox == pytest.approx((-1, -1, 2, 2))
    footprint = scene3d.extrude("M0 0 H4 V4 H0 Z M1 1 H3 V3 H1 Z", 1).rotate_x(90).projection("front")
    assert len(footprint.d.subpaths()) == 2
    with pytest.raises(ValueError, match="direction is one of"):
        crate.projection("above")


def test_extrude_and_text_curves_follow_segments_or_tolerance_and_center() -> None:
    disc = svg.circle(0, 0, 10)
    coarse, fine = scene3d.extrude(disc, 1, segments=2), scene3d.extrude(disc, 1, tolerance=0.001)
    assert len(coarse.faces) == 2 + 2 * 2 and len(fine.faces) > 2 + 4 * 30
    assert len(scene3d.extrude(svg.circle(0, 0, 0.1), 1, tolerance=0.001).faces) < len(fine.faces)
    placed = scene3d.extrude(svg.rect(10, 10, 2, 2), 1)
    assert placed.bbox.center == pytest.approx((11, -11, 0))  # type: ignore[union-attr]
    assert scene3d.extrude(svg.rect(10, 10, 2, 2), 1, center=True).bbox.center == pytest.approx((0, 0, 0))  # type: ignore[union-attr]
    with pytest.raises(ValueError, match="not both"):
        scene3d.extrude(disc, 1, segments=4, tolerance=0.1)
    with pytest.raises(ValueError, match="segments is at least 1"):
        scene3d.extrude(disc, 1, segments=0)
    with pytest.raises(ValueError, match="tolerance is a positive"):
        scene3d.extrude(disc, 1, tolerance=0)


def test_text_can_sit_on_its_baseline() -> None:
    pytest.importorskip("skia", reason="letter outlines need skia")
    word = scene3d.text("Hi", center=False)
    assert word.bbox is not None and word.bbox.bottom == pytest.approx(0, abs=1e-6) and word.bbox.left >= 0


def test_huge_and_tiny_outlines_keep_their_corners() -> None:
    for scale in (1e-6, 1e6):
        square = np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) * scale
        hole = np.array([[0.25, 0.25], [0.75, 0.25], [0.75, 0.75], [0.25, 0.75]]) * scale
        mesh = scene3d.extrude(square, scale)
        assert len(mesh.vertices) == 8 and mesh.closed
        drawn = "".join("M" + " L".join(f"{x!r} {y!r}" for x, y in ring.tolist()) + "Z" for ring in (square, hole))
        framed = scene3d.extrude(drawn, scale)
        assert framed.volume == pytest.approx(0.75 * scale ** 3)


def test_arrow_runs_between_points() -> None:
    pointer = scene3d.arrow((1, 1, 1), (1, 3, 1), radius=0.1)
    assert pointer.closed and pointer.bbox.high.y == pytest.approx(3)  # type: ignore[union-attr]
    assert pointer.bbox.center[0] == pytest.approx(1)  # type: ignore[union-attr]
    slanted = scene3d.arrow((0, 0, 0), (1, 1, 1))
    assert slanted.closed and slanted.volume > 0
    assert svg.registry.shape3d.get("arrow") is scene3d.arrow
    with pytest.raises(ValueError, match="two different points"):
        scene3d.arrow((1, 1, 1), (1, 1, 1))
    with pytest.raises(ValueError, match="at least as wide"):
        scene3d.arrow(radius=0.2, head_radius=0.1)


def test_layout_alignment_is_align_items_beside_the_align_method() -> None:
    stack = scene3d.Stack3D(scene3d.box(), align="end")
    assert stack.align_items == "end" and stack.settings()["align"] == "end"
    assert stack.align(scene3d.box().translate(3, 0, 0), "left", to="right") is stack


def test_deepcopy_of_a_child_is_a_detached_clone() -> None:
    world = scene3d.World()
    child = world.add(scene3d.box())
    twin = copy.deepcopy(child)
    assert twin.parent is None and twin.vertices is child.vertices and len(world) == 1
