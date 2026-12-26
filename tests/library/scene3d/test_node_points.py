"""Node points as attributes, values that remember their space, and the anchor pivot."""

import copy
import pickle
import warnings

import numpy as np
import pytest

import vecscript as vs
from vecscript import scene3d
from vecscript.library.scene3d._spaced import space_of


def _close(a: object, b: object) -> bool:
    return bool(np.allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float), atol=1e-9))


def test_edges_and_points_read_like_the_bbox_and_assign_to_move() -> None:
    world = scene3d.World()
    crate = world.add(scene3d.box(2, 1, 1)).translate(1, 0.5, 0)
    assert crate.top == crate.bbox.top == 1.0
    assert crate.top_center == crate.bbox.top_center
    ball = world.add(scene3d.sphere(0.25))
    ball.bottom_center = crate.top_center
    assert _close(ball.bbox.bottom_center, crate.bbox.top_center)
    ball.left = crate.right + 0.5
    assert ball.bbox.left == pytest.approx(2.5)
    assert ball.bbox.bottom == pytest.approx(1.0)


def test_an_edge_moves_only_its_own_axis() -> None:
    world = scene3d.World()
    crate = world.add(scene3d.box())
    ball = world.add(scene3d.sphere(0.5)).translate(3, 0, -2)
    ball.bottom = crate.top
    assert _close(ball.position, (3, 1, -2))


def test_values_read_from_another_group_convert_across_moves_and_turns() -> None:
    world = scene3d.World()
    crate = world.add(scene3d.box()).translate(0, 0.5, 0)
    shelf = world.add(scene3d.Group3D()).translate(5, 2, 0).rotate_y(90)
    jar = shelf.add(scene3d.box(0.2, 0.4, 0.2))
    jar.bottom_center = crate.top_center
    assert _close(jar.world_bbox.bottom_center, (0, 1, 0))
    jar.bottom = crate.top + 1
    assert jar.world_bbox.bottom == pytest.approx(2.0)


def test_lengths_added_to_a_read_value_convert_into_its_unit() -> None:
    world = scene3d.World(unit="mm")
    crate = world.add(scene3d.box(100, 50, 100))
    assert crate.top + "1cm" == pytest.approx(35.0)
    assert crate.top - vs.mm(5) == pytest.approx(20.0)
    assert "1cm" + crate.top == pytest.approx(35.0)
    assert crate.top_center + (0, "1cm", 0) == (0.0, 35.0, 0.0)
    lamp = world.add(scene3d.cylinder(10, 80))
    lamp.bottom = crate.top + "2cm"
    assert lamp.bbox.bottom == pytest.approx(45.0)


def test_lengths_follow_a_group_with_its_own_unit() -> None:
    world = scene3d.World(unit="mm")
    tray = world.add(scene3d.Group3D(unit="cm"))
    cup = tray.add(scene3d.box(2, 2, 2))
    assert cup.top + "1cm" == pytest.approx(2.0)
    lid = world.add(scene3d.box(30, 2, 30))
    lid.bottom = cup.top
    assert lid.bbox.bottom == pytest.approx(10.0)


def test_mixing_spaces_gives_plain_values() -> None:
    world = scene3d.World()
    a = world.add(scene3d.box())
    group = world.add(scene3d.Group3D())
    b = group.add(scene3d.box())
    assert space_of(a.center - b.center) is None
    assert space_of(a.center + (1, 0, 0)) is world
    assert space_of(a.center * 2) is world
    assert type(a.top + b.top) is float


def test_read_values_print_pickle_and_compare_as_plain_values() -> None:
    world = scene3d.World()
    crate = world.add(scene3d.box())
    point, box = crate.center, crate.bbox
    assert repr(point) == "Point3D(x=0.0, y=0.0, z=0.0)" and point == (0, 0, 0)
    assert repr(box).startswith("BBox3D(")
    assert type(pickle.loads(pickle.dumps(point))) is scene3d.Point3D
    assert type(pickle.loads(pickle.dumps(box))) is scene3d.BBox3D
    assert type(pickle.loads(pickle.dumps(crate.top))) is float
    assert repr(world.add(scene3d.Group3D()).bbox).startswith("BBox3D.empty_at(")
    assert type(box._replace(x=1.0)) is scene3d.BBox3D


def test_nodes_outside_a_world_give_plain_values() -> None:
    crate = scene3d.box()
    assert space_of(crate.center) is None and type(crate.top) is float
    crate.top = 2
    assert crate.bbox.top == pytest.approx(2.0)


def test_centroid_is_in_the_mesh_own_coordinates() -> None:
    world = scene3d.World()
    group = world.add(scene3d.Group3D()).translate(0, 3, 0)
    cone = group.add(scene3d.cone(1, 2)).translate(2, 0, 0)
    marker = world.add(scene3d.sphere(0.1))
    marker.center = cone.centroid
    assert _close(marker.world_bbox.center, (2, 2.5, 0))


def test_anchor_is_the_pivot_of_turns_and_scales() -> None:
    door = scene3d.box(1, 2, 0.1)
    door.anchor = "left"
    hinge = door.bbox.center_left
    door.rotate_y(-90)
    assert _close(door.position, hinge)
    door.scale(2)
    assert _close(door.position, hinge)
    door.rotate_x(30, local=True)
    assert _close(door.position, hinge)


def test_about_overrides_the_anchor() -> None:
    post = scene3d.box(1, 1, 1)
    post.anchor = "bottom"
    post.rotate_z(90, about=(0, 0, 0))
    assert _close(post.bbox.center, (0, 0, 0))


def test_anchor_names_points_origin_and_none() -> None:
    lamp = scene3d.cylinder(0.1, 1)
    assert lamp.anchor == (0, 0, 0)
    lamp.anchor = "bottom"
    assert _close(lamp.anchor, (0, -0.5, 0)) and lamp._anchor == "bottom"
    lamp.anchor = (0, 0.25, 0)
    assert lamp.anchor == (0, 0.25, 0)
    lamp.anchor = "origin"
    assert lamp._anchor is None
    lamp.anchor = "bottom"
    lamp.anchor = None
    assert lamp._anchor is None
    with pytest.raises(ValueError, match="unknown point name"):
        lamp.anchor = "bottomish"


def test_position_and_place_use_the_anchor() -> None:
    world = scene3d.World()
    table = world.add(scene3d.box(2, 0.1, 1)).translate(0, 1, 0)
    vase = world.add(scene3d.cylinder(0.2, 0.6))
    vase.anchor = "bottom"
    vase.position = table.top_center
    assert vase.bbox.bottom == pytest.approx(table.top)
    vase.place(table.top_center + (0.5, 0, 0))
    assert _close(vase.bbox.bottom_center, (0.5, table.top, 0))
    assert _close(vase.world_position, vase.position)


def test_a_named_anchor_follows_the_geometry() -> None:
    world = scene3d.World()
    stack = world.add(scene3d.Group3D())
    stack.add(scene3d.box())
    stack.anchor = "top"
    assert stack.anchor.y == pytest.approx(0.5)
    stack.add(scene3d.box()).translate(0, 1, 0)
    assert stack.anchor.y == pytest.approx(1.5)


def test_anchor_on_an_empty_node_is_its_origin() -> None:
    node = scene3d.Group3D().translate(1, 0, 0)
    node.anchor = "top"
    assert node.anchor == (0, 0, 0) and node.position == (1, 0, 0)
    node.rotate_y(90)
    assert _close(node.position, (1, 0, 0))


def test_cameras_and_look_at_keep_turning_about_the_origin() -> None:
    camera = scene3d.PerspectiveCamera().orbit(azimuth=90, distance=3)
    assert _close(camera.position, (3, 0, 0))
    node = scene3d.box().translate(0, 0, 5)
    node.anchor = "top"
    node.look_at((0, 0, 0))
    assert _close(node._origin(), (0, 0, 5))


def test_clone_keeps_the_anchor() -> None:
    lamp = scene3d.cylinder(0.1, 1)
    lamp.anchor = "bottom"
    twin = lamp.clone()
    assert twin._anchor == "bottom" and copy.deepcopy(lamp)._anchor == "bottom"
    twin.anchor = None
    assert lamp._anchor == "bottom"


def test_a_ring_of_clones() -> None:
    world = scene3d.World()
    post = scene3d.box(0.2, 1, 0.2)
    ring = world.add(scene3d.Arc3D(*(post.clone() for _ in range(5)), radius=2, span=360))
    assert len(ring.children) == 5
    centers = [child.world_bbox.center for child in ring.children]
    assert all(abs(np.hypot(c.x, c.z) - 2) < 0.01 for c in centers)


def test_anchor_saves_and_reopens() -> None:
    world = scene3d.World(unit="cm")
    lamp = world.add(scene3d.cylinder(1, 10, name="lamp"))
    lamp.anchor = "bottom"
    post = world.add(scene3d.box(name="post"))
    post.anchor = (0.5, 0, 0)
    doc = vs.Document(200, 150)
    doc.add(scene3d.View3D(world, scene3d.PerspectiveCamera().orbit(distance=40), width=200, height=150))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        opened = vs.Document.from_string(doc.to_string())[0]
    again = opened.world
    assert again["lamp"]._anchor == "bottom" and again["post"]._anchor == (0.5, 0.0, 0.0)
    again["lamp"].rotate_z(90)
    lamp.rotate_z(90)
    assert _close(again["lamp"].bbox.low, lamp.bbox.low)
