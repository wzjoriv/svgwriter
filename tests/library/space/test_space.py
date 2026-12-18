"""The 3D foundation: scene graph, cameras, meshes, materials, culling, painter's sort and the rendered view."""

import subprocess
import sys
from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import space
from svgwriter.library.space.render import render

SIZE = 200.0


def _orbit(*, azimuth: float = 30.0, elevation: float = 25.0, distance: float = 5.0) -> space.PerspectiveCamera:
    return space.PerspectiveCamera().orbit(azimuth=azimuth, elevation=elevation, distance=distance)


def test_space_imports_nothing_until_used() -> None:
    code = ("import sys, svgwriter as svg; assert 'svgwriter.library.space.world' not in sys.modules;"
            "svg.space.World; assert 'svgwriter.library.space.world' in sys.modules")
    subprocess.run([sys.executable, "-c", code], check=True)


def test_world_is_y_up_and_the_page_y_down() -> None:
    world = space.World()
    world.add(space.box(0.2, 0.2, 0.2, material="flat")).translate(0, 1, 0)
    camera = space.OrthographicCamera(height=4)
    (face,) = render(world, camera, SIZE, SIZE)
    assert face.points[:, 1].mean() == pytest.approx(SIZE / 4)


def test_node_transforms_pivot_on_the_origin_and_chain() -> None:
    node = space.Node().translate(2, 0, 0)
    assert node.rotate_y(90) is node and node.position == (2.0, 0.0, 0.0)
    node.rotate_y(90, local=True).scale(2)
    assert node.position == (2.0, 0.0, 0.0)
    assert node.reset().t.is_identity
    outer = space.Group3D().translate(0, 0, 1).rotate_y(90)
    inner = outer.add(space.Node().translate(1, 0, 0))
    assert np.allclose(np.asarray(inner.world_matrix)[:3, 3], [0, 0, 0])


def test_rotations_turn_counter_clockwise_by_the_right_hand_rule() -> None:
    turned = np.asarray(space.Node().rotate_z(90).t)[:3, :3] @ [1, 0, 0]
    assert np.allclose(turned, [0, 1, 0])
    turned = np.asarray(space.Node().rotate_x(90).t)[:3, :3] @ [0, 1, 0]
    assert np.allclose(turned, [0, 0, 1])


def test_tree_edits() -> None:
    world = space.World()
    group = world.add(space.Group3D(name="pair"))
    ball = group.add(space.sphere(name="ball"))
    assert world["ball"] is ball and list(world) == [group] and len(group) == 1
    world.add(ball)
    assert ball.parent is world and len(group) == 0
    with pytest.raises(ValueError, match="below itself"):
        ball.add(world)
    with pytest.raises(KeyError, match="no node named 'lid'"):
        world["lid"]
    with pytest.raises(ValueError, match="not a child"):
        group.remove(ball)


def test_camera_aims_and_orbits() -> None:
    camera = space.PerspectiveCamera(position=(0, 0, 3))
    looking = -np.asarray(camera.world_matrix)[:3, 2]
    assert np.allclose(looking, [0, 0, -1])
    camera.orbit(azimuth=90, elevation=0)
    assert np.allclose(camera.position, (3, 0, 0))
    camera.orbit(elevation=90, distance=2, target=(1, 1, 1))
    assert np.allclose(camera.position, (1, 3, 1)) and camera.target == (1.0, 1.0, 1.0)
    with pytest.raises(ValueError, match="target away"):
        space.Node().look_at((0, 0, 0))
    with pytest.raises(ValueError, match="near < far"):
        space.PerspectiveCamera(near=5, far=1)
    with pytest.raises(ValueError, match="fov"):
        space.PerspectiveCamera(fov=180)


def test_perspective_shrinks_with_distance_and_orthographic_does_not() -> None:
    near_and_far = np.array([[1.0, 0.0, -2.0], [1.0, 0.0, -4.0]])
    x = space.PerspectiveCamera().project(near_and_far, 1.0)[:, 0]
    assert x[0] == pytest.approx(2 * x[1])
    x = space.OrthographicCamera().project(near_and_far, 1.0)[:, 0]
    assert x[0] == pytest.approx(x[1])


@pytest.mark.parametrize("make", [space.box, space.sphere])
def test_closed_primitives_face_outwards(make) -> None:
    mesh = make()
    centres = mesh.vertices[mesh.faces].mean(axis=1)
    assert ((mesh.face_normals * centres).sum(axis=1) > 0).all()


def test_primitives_are_registered_and_check_sizes() -> None:
    assert {"box", "sphere", "plane"} <= set(svg.registry.shape_3d.list())
    assert svg.registry.shape_3d.get("box") is space.box
    assert {"flat", "lambert"} <= set(svg.registry.material.list())
    with pytest.raises(ValueError, match="positive"):
        space.box(0)
    with pytest.raises(ValueError, match="segments >= 3"):
        space.sphere(segments=2)


def test_a_registered_material_is_used_by_name() -> None:
    @svg.registry.material(name="chalk")
    def chalk() -> space.Material:
        return space.Flat("white")

    try:
        assert space.box(material="chalk").material.rgb == (1.0, 1.0, 1.0)
    finally:
        svg.registry.material.unregister("chalk")
    with pytest.raises(svg.errors.UnknownNameError):
        space.box(material="chalky")


def test_mesh_checks_its_arrays_and_bakes_transforms() -> None:
    with pytest.raises(ValueError, match=r"\(N, 3\)"):
        space.Mesh([[0, 0]], [[0, 0, 0]])
    with pytest.raises(ValueError, match="name vertices"):
        space.Mesh([[0, 0, 0]], [[0, 1, 2]])
    mirrored = space.box().transformed(svg.Matrix3D.scale(-1, 1, 1))
    centres = mirrored.vertices[mirrored.faces].mean(axis=1)
    assert ((mirrored.face_normals * centres).sum(axis=1) > 0).all()


def test_back_faces_are_culled_unless_double_sided() -> None:
    assert len(render(space.box(), _orbit(), SIZE, SIZE)) == 3
    assert len(render(space.box(material=space.Flat(double_sided=True)), _orbit(), SIZE, SIZE)) == 6
    below = _orbit(elevation=-30)
    assert render(space.plane(material="flat"), below, SIZE, SIZE) == []
    assert len(render(space.plane(), below, SIZE, SIZE)) == 1


def test_mirrored_nodes_keep_their_fronts() -> None:
    assert len(render(space.box().scale(-1, 1, 1), _orbit(), SIZE, SIZE)) == 3


def test_faces_behind_the_near_limit_are_dropped() -> None:
    camera = space.PerspectiveCamera(position=(0, 0, 0.3), near=1.0)
    assert render(space.box(material=space.Flat(double_sided=True)), camera, SIZE, SIZE) == []


def test_painter_sort_draws_far_things_first() -> None:
    world = space.World()
    world.add(space.plane(8, 8, material=space.Flat("gray", double_sided=True)))
    world.add(space.box(material=space.Flat("red"))).translate(0, 0.5, 2)
    world.add(space.box(material=space.Flat("blue"))).translate(0, 0.5, -2)
    fills = [face.fill for face in render(world, _orbit(azimuth=0, distance=9), SIZE, SIZE)]
    assert fills[0] == "#808080" and fills.index("#0000ff") < fills.index("#ff0000")


def test_lambert_lights_faces_turned_to_the_key_light() -> None:
    faces = render(space.box(material=space.Lambert("white")), _orbit(), SIZE, SIZE)
    brightness = {face.fill for face in faces}
    assert len(brightness) == 3 and "#ffffff" not in brightness


def test_theme_palette_names_follow_the_active_theme() -> None:
    material = space.Flat("accent")
    with svg.themes.dark:
        assert material.rgb == svg.themes.dark.palette["accent"].rgb
    assert material.rgb == svg.themes.light.palette["accent"].rgb


def test_view_is_a_group_sized_to_the_viewport() -> None:
    world = space.World(background="white")
    world.add(space.sphere(segments=12, rings=6))
    view = space.View3D(world, _orbit(), width=300, height=150)
    assert isinstance(view, svg.Group) and view.bbox == svg.BBox(0, 0, 300, 150)
    assert view.world is world and view.camera is not None
    background = view.children[0]
    assert isinstance(background, svg.Rect) and background.fill == svg.Color("white")
    assert all(face.tag == "path" for face in view.faces)
    doc = svg.Document(300, 150)
    doc.add(view)
    pixels = doc.to("numpy")
    assert pixels.shape[:2] == (150, 300) and pixels[75, 150, 2] > pixels[75, 150, 0]
    with pytest.raises(ValueError, match="positive size"):
        space.View3D(world, _orbit(), width=0)


def test_translucent_faces_skip_the_seam_stroke() -> None:
    view = space.View3D(space.box(material=space.Flat("red", opacity=0.5)), _orbit())
    assert all(face.get("stroke") is None and face.fill_opacity == 0.5 for face in view.faces)


@pytest.mark.parametrize("item", [space.World(), space.box(), space.Group3D(), space.Node(),
                                  space.PerspectiveCamera(position=(3, 3, 5)), space.OrthographicCamera(),
                                  space.Flat(), space.Lambert("accent"), svg.registry.shape_3d,
                                  svg.registry.material])
def test_previews(item: Any) -> None:
    assert item._repr_svg_().startswith("<svg")
    doc = svg.Document()
    assert doc.add(item).visual_bbox is not None
