"""A world's unit says what its plain numbers mean; lengths convert into it, also those given before a node joins."""

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d

PX_PER_MM = 96 / 25.4


def _close(value: float, expected: float) -> bool:
    return abs(value - expected) < 1e-9 * max(1.0, abs(expected))


def test_a_world_is_in_pixels_unless_told() -> None:
    assert scene3d.World().unit == "px"
    assert scene3d.World(unit="mm").unit == "mm"
    assert scene3d.World(unit=svg.Unit.CM).unit == "cm"


@pytest.mark.parametrize("unit", ["em", "%", "km", ""])
def test_a_world_refuses_a_unit_it_cannot_measure_in(unit: str) -> None:
    with pytest.raises(ValueError, match="world unit"):
        scene3d.World(unit=unit)


def test_plain_numbers_are_in_the_world_unit_and_lengths_convert_into_it() -> None:
    world = scene3d.World(unit="mm")
    plate = world.add(scene3d.box(120, 4, "8cm"))
    assert plate.bbox.size == (120.0, 4.0, 80.0)
    ball = world.add(scene3d.sphere(10)).above(plate, gap="1cm")
    assert ball.bbox.bottom == 12.0


def test_a_shape_made_outside_a_world_reads_in_pixels_until_it_joins_one() -> None:
    crate = scene3d.box("1cm", 2, "1in")
    assert _close(crate.bbox.width, 10 * PX_PER_MM) and crate.bbox.depth == 96.0
    scene3d.World(unit="mm").add(crate)
    assert crate.bbox.size == (10.0, 2.0, 25.4)


def test_a_shape_settles_in_the_unit_of_the_world_its_group_joins() -> None:
    group = scene3d.Group3D()
    rod = group.add(scene3d.cylinder(radius="2mm", height="3cm"))
    scene3d.World(unit="cm").add(group)
    assert rod.bbox.height == 3.0
    assert np.linalg.norm(rod.vertices[:, [0, 2]], axis=1).max() == pytest.approx(0.2)


def test_shapes_made_with_plain_numbers_keep_nothing() -> None:
    assert scene3d.box(2)._remake is None
    assert scene3d.Node().translate(1, 2, 3)._t_split is None


def test_a_curve_tolerance_given_as_a_length_cuts_in_the_world_unit() -> None:
    disc = scene3d.extrude(svg.circle(0, 0, 10), "1mm", tolerance="0.01mm")
    scene3d.World(unit="mm").add(disc)
    assert disc.bbox.depth == 1.0
    assert disc.bbox.width == pytest.approx(20.0, abs=0.02)


def test_a_mesh_from_lengths_and_its_moved_copy_settle() -> None:
    triangle = scene3d.Mesh([["1cm", 0, 0], [0, "1cm", 0], [0, 0, 0]], [[0, 1, 2]])
    moved = triangle.transformed(svg.Matrix3D.translate(5, 0, 0))
    world = scene3d.World(unit="mm")
    world.add(triangle, moved)
    assert triangle.vertices.max() == 10.0
    assert moved.vertices[:, 0].tolist() == [15.0, 5.0, 5.0]


def test_a_move_by_lengths_outside_a_world_converts_when_the_node_joins() -> None:
    node = scene3d.Node().translate(1, 0, 0).translate("1cm", "1in", 0)
    assert _close(node.position.x, 1 + 10 * PX_PER_MM) and node.position.y == 96.0
    scene3d.World(unit="mm").add(node)
    assert tuple(node.position) == (11.0, 25.4, 0.0)
    assert node._t_split is None


def test_a_move_inside_a_world_converts_at_once() -> None:
    world = scene3d.World(unit="cm")
    crate = world.add(scene3d.box()).translate("5mm", 0, 0).rotate_y(90, about=("1cm", 0, 0))
    assert crate._t_split is None
    assert crate.position.x == pytest.approx(1.0) and crate.position.z == pytest.approx(0.5)


def test_turns_and_scales_keep_what_a_move_by_lengths_kept() -> None:
    node = scene3d.Node().translate("1cm", 0, 0).rotate_y(90).scale(2)
    scene3d.World(unit="mm").add(node)
    assert node.position.x == pytest.approx(10.0)
    assert np.allclose(np.asarray(node.t)[:3, :3], 2 * np.asarray(svg.Matrix3D.rotate_y(90))[:3, :3])


def test_placing_beside_a_shape_made_from_lengths_settles_with_both() -> None:
    first = scene3d.box("1cm")
    second = scene3d.box("1cm").right_of(first, gap="2mm")
    scene3d.World(unit="mm").add(first, second)
    assert second.bbox.left == 7.0 and second.position.x == 12.0


def test_distribute_keeps_a_gap_given_as_a_length() -> None:
    boxes = [scene3d.box("1cm") for _ in range(3)]
    scene3d.distribute(boxes, gap="5mm")
    scene3d.World(unit="mm").add(*boxes)
    assert [box.position.x for box in boxes] == [0.0, 15.0, 30.0]


def test_a_turn_that_depends_on_the_unit_waits_for_the_world() -> None:
    node = scene3d.Node().translate("1cm", 0, 0)
    with pytest.raises(ValueError, match="add the node to its world first"):
        node.look_at((0, 1, 0))
    assert _close(node.position.x, 10 * PX_PER_MM)
    scene3d.World(unit="mm").add(node).look_at((0, 1, 0))
    assert node.position.x == 10.0


def test_aiming_from_lengths_at_the_origin_does_not_depend_on_the_unit() -> None:
    node = scene3d.Node().translate("1cm", "1cm", 0).look_at((0, 0, 0))
    scene3d.World(unit="mm").add(node)
    assert tuple(node.position) == (10.0, 10.0, 0.0)


def test_layout_gaps_and_radii_given_as_lengths_settle() -> None:
    row = scene3d.Stack3D(scene3d.box(5), scene3d.box(5), gap="1cm")
    ring = scene3d.Arc3D(scene3d.box(1), radius="2cm")
    grid = scene3d.Grid3D(scene3d.box(), scene3d.box(), columns=2, gap=("1cm", 2))
    assert _close(row.gap, 10 * PX_PER_MM)
    world = scene3d.World(unit="mm")
    world.add(row, ring, grid)
    assert row.gap == 10.0 and row.bbox.width == 20.0
    assert ring.radius == 20.0 and grid.gap == (10.0, 2.0)
    assert row.settings()["gap"] == 10.0


def test_a_layout_gap_set_inside_a_world_converts_at_once() -> None:
    row = scene3d.World(unit="mm").add(scene3d.Stack3D(scene3d.box(5), scene3d.box(5)))
    row.gap = "1cm"
    assert row.gap == 10.0 and row.bbox.width == 20.0


def test_a_label_sized_by_a_length_settles() -> None:
    tag = scene3d.Label3D("A", size="5mm")
    assert _close(tag.size, 5 * PX_PER_MM)
    scene3d.World(unit="mm").add(tag)
    assert tag.size == 5.0
    assert tag.vertices[:, 1].max() - tag.vertices[:, 1].min() < 5.0


def test_a_ground_height_given_as_a_length_converts_into_the_world_unit() -> None:
    world = scene3d.World(unit="mm", ground=scene3d.Ground("-1cm"))
    assert world.ground is not None and world.ground.y == -10.0
    world.ground = "5mm"
    level = world.ground
    assert level is not None and level.y == 5.0
    assert scene3d.Ground("1in").y == 96.0


def test_the_ground_blur_stays_in_page_units() -> None:
    world = scene3d.World(unit="mm", ground=scene3d.Ground(0, blur="1mm"))
    assert world.ground is not None and _close(world.ground.blur, PX_PER_MM)


def test_a_camera_outside_the_world_settles_into_the_unit_of_the_world_it_draws() -> None:
    world = scene3d.World(unit="mm")
    world.add(scene3d.box(50))
    camera = scene3d.PerspectiveCamera(near="1mm").orbit(azimuth=0, elevation=0, distance="30cm")
    view = scene3d.View3D(world, camera, width=200, height=200)
    assert _close(camera.position.z, 300.0) and camera.near == 1.0
    camera.orbit(distance="20cm")
    _ = view.faces
    assert _close(camera.position.z, 200.0)


def test_an_orthographic_drawing_at_full_size() -> None:
    world = scene3d.World(unit="mm")
    world.add(scene3d.box(40, 40, 40))
    camera = scene3d.OrthographicCamera(height="60mm").orbit(distance="30cm")
    view = scene3d.View3D(world, camera, width="60mm", height="60mm")
    assert camera.height == 60.0
    left, right = view.project((-20, 0, 20)), view.project((20, 0, 20))
    assert _close(right.x - left.x, 40 * PX_PER_MM)


def test_a_view_projects_a_point_given_in_lengths_in_the_world_unit() -> None:
    world = scene3d.World(unit="mm")
    world.add(scene3d.box(40, 40, 40))
    camera = scene3d.OrthographicCamera(height=60).orbit(distance=300)
    view = scene3d.View3D(world, camera, width=200, height=200)
    assert view.project(("2cm", 0, "2cm")) == view.project((20, 0, 20))


def test_a_section_offset_given_as_a_length_is_in_the_unit_of_the_mesh() -> None:
    world = scene3d.World(unit="mm")
    plate = world.add(scene3d.box(40, 40, 40))
    assert plate.section("z", at="1cm").d == plate.section("z", at=10).d


def test_a_view_of_a_world_in_millimetres_looks_like_one_in_pixels_at_the_same_numbers() -> None:
    def drawn(unit: str) -> str:
        world = scene3d.World(unit=unit)
        world.add(scene3d.box(2, 1, 1))
        camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20, distance=6)
        return scene3d.View3D(world, camera, width=120, height=90).plain().to_string()

    assert drawn("mm") == drawn("px")


def test_a_group_with_its_own_unit_is_scaled_into_the_world() -> None:
    world = scene3d.World(unit="cm")
    part = world.add(scene3d.Group3D(unit="mm")).translate(2, 0, 0)
    bolt = part.add(scene3d.cylinder(radius=4, height=30))
    assert bolt.bbox.height == 30.0
    assert bolt.world_bbox.height == pytest.approx(3.0) and bolt.world_bbox.center[0] == pytest.approx(2.0)
    inner = part.add(scene3d.Group3D(unit="m")).add(scene3d.box(0.01))
    assert inner.world_bbox.width == pytest.approx(1.0)


def test_a_node_moved_to_a_world_of_another_unit_keeps_its_size_and_place() -> None:
    desk = scene3d.World(unit="mm")
    plate = desk.add(scene3d.box(80, 2, 50)).translate(10, 0, 0)
    page = scene3d.World()
    page.add(plate)
    assert plate.unit == "mm"
    assert plate.world_bbox.width == pytest.approx(80 * PX_PER_MM)
    assert plate.position.x == pytest.approx(10 * PX_PER_MM)
    desk.add(plate)
    assert plate.unit is None
    assert plate.world_bbox.width == pytest.approx(80.0) and plate.position.x == pytest.approx(10.0)


def test_a_node_set_in_a_unit_by_hand_keeps_it_back_in_a_world_of_that_unit() -> None:
    part = scene3d.World(unit="mm").add(scene3d.Group3D(unit="mm"))
    scene3d.World().add(part)
    scene3d.World(unit="mm").add(part)
    assert part.unit == "mm"


def test_moving_a_node_within_its_world_changes_nothing() -> None:
    world = scene3d.World(unit="mm")
    group = world.add(scene3d.Group3D())
    crate = world.add(scene3d.box(5))
    group.add(crate)
    assert crate.unit is None and crate.bbox.width == 5.0


def test_a_clone_of_a_node_from_another_world_keeps_its_size() -> None:
    crate = scene3d.World(unit="cm").add(scene3d.box(1))
    copy = scene3d.World(unit="mm").add(crate.clone())
    assert copy.unit == "cm" and copy.world_bbox.width == pytest.approx(10.0)


def test_a_saved_view_keeps_its_world_unit() -> None:
    world = scene3d.World(unit="mm")
    part = world.add(scene3d.Group3D(unit="cm"))
    part.add(scene3d.box(1))
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20, distance=60)
    params = scene3d.View3D(world, camera, width=100, height=80).to_params()
    assert params is not None and params["world"]["unit"] == "mm"
    assert params["world"]["children"][0]["unit"] == "cm"
    opened = scene3d.View3D.from_params(params)
    assert opened.world.unit == "mm" and opened.world.children[0].unit == "cm"


def test_a_saved_view_of_a_world_in_pixels_records_no_unit() -> None:
    world = scene3d.World()
    world.add(scene3d.box())
    params = scene3d.View3D(world, scene3d.PerspectiveCamera()).to_params()
    assert params is not None and "unit" not in params["world"]


def test_a_model_loaded_with_its_unit_keeps_its_real_size() -> None:
    data = scene3d.box(0.2, 0.1, 0.1).export("glb")
    part = scene3d.World(unit="mm").add(scene3d.load(data, unit="m"))
    assert part.unit == "m" and part.world_bbox.width == pytest.approx(200.0, rel=1e-6)
    assert part.source is not None
    plain = scene3d.World(unit="mm").add(scene3d.load(data))
    assert plain.unit is None and plain.world_bbox.width == pytest.approx(0.2, rel=1e-6)
    with pytest.raises(ValueError, match="world unit"):
        scene3d.load(data, unit="em")


def test_a_group_with_a_unit_exports_in_the_parent_unit() -> None:
    world = scene3d.World(unit="cm")
    part = world.add(scene3d.Group3D(unit="mm"))
    part.add(scene3d.box(10))
    read = scene3d.load(world.export("glb"))
    assert read.world_bbox.width == pytest.approx(1.0, rel=1e-6)


def test_scale_factors_still_refuse_lengths() -> None:
    with pytest.raises(TypeError, match="plain number"):
        scene3d.World(unit="mm").add(scene3d.box()).scale("2mm")  # type: ignore[arg-type]
