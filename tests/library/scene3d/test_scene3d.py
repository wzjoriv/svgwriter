"""The 3D foundation: scene graph, cameras, meshes, materials, culling, painter's sort and the rendered view."""

import subprocess
import sys
from typing import Any

import numpy as np
import pytest

import vecscript as vs
from vecscript import scene3d
from vecscript.library.scene3d.render import render

SIZE = 200.0


def _orbit(*, azimuth: float = 30.0, elevation: float = 25.0, distance: float = 5.0) -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera().orbit(azimuth=azimuth, elevation=elevation, distance=distance)


def test_space_imports_nothing_until_used() -> None:
    code = ("import sys, vecscript as vs; assert 'vecscript.library.scene3d.world' not in sys.modules;"
            "vs.scene3d.World; assert 'vecscript.library.scene3d.world' in sys.modules")
    subprocess.run([sys.executable, "-c", code], check=True)


def test_world_is_y_up_and_the_page_y_down() -> None:
    world = scene3d.World()
    world.add(scene3d.box(0.2, 0.2, 0.2, material="flat")).translate(0, 1, 0)
    camera = scene3d.OrthographicCamera(height=4)
    (face,) = render(world, camera, SIZE, SIZE)
    assert face.polygons[0][:, 1].mean() == pytest.approx(SIZE / 4)


def test_node_transforms_pivot_on_the_origin_and_chain() -> None:
    node = scene3d.Node().translate(2, 0, 0)
    assert node.rotate_y(90) is node and node.position == (2.0, 0.0, 0.0)
    node.rotate_y(90, local=True).scale(2)
    assert node.position == (2.0, 0.0, 0.0)
    assert node.reset().t.is_identity
    outer = scene3d.Group3D().translate(0, 0, 1).rotate_y(90)
    inner = outer.add(scene3d.Node().translate(1, 0, 0))
    assert np.allclose(np.asarray(inner.world_matrix)[:3, 3], [0, 0, 0])


def test_rotations_turn_counter_clockwise_by_the_right_hand_rule() -> None:
    turned = np.asarray(scene3d.Node().rotate_z(90).t)[:3, :3] @ [1, 0, 0]
    assert np.allclose(turned, [0, 1, 0])
    turned = np.asarray(scene3d.Node().rotate_x(90).t)[:3, :3] @ [0, 1, 0]
    assert np.allclose(turned, [0, 0, 1])


def test_tree_edits() -> None:
    world = scene3d.World()
    group = world.add(scene3d.Group3D(name="pair"))
    ball = group.add(scene3d.sphere(name="ball"))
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
    camera = scene3d.PerspectiveCamera(position=(0, 0, 3))
    looking = -np.asarray(camera.world_matrix)[:3, 2]
    assert np.allclose(looking, [0, 0, -1])
    camera.orbit(azimuth=90, elevation=0)
    assert np.allclose(camera.position, (3, 0, 0))
    camera.orbit(elevation=90, distance=2, target=(1, 1, 1))
    assert np.allclose(camera.position, (1, 3, 1)) and camera.target == (1.0, 1.0, 1.0)
    with pytest.raises(ValueError, match="target away"):
        scene3d.Node().look_at((0, 0, 0))
    with pytest.raises(ValueError, match="near < far"):
        scene3d.PerspectiveCamera(near=5, far=1)
    with pytest.raises(ValueError, match="fov"):
        scene3d.PerspectiveCamera(fov=180)


def test_perspective_shrinks_with_distance_and_orthographic_does_not() -> None:
    near_and_far = np.array([[1.0, 0.0, -2.0], [1.0, 0.0, -4.0]])
    x = scene3d.PerspectiveCamera().project(near_and_far, 1.0)[:, 0]
    assert x[0] == pytest.approx(2 * x[1])
    x = scene3d.OrthographicCamera().project(near_and_far, 1.0)[:, 0]
    assert x[0] == pytest.approx(x[1])


@pytest.mark.parametrize("make", [scene3d.box, scene3d.sphere])
def test_closed_primitives_face_outwards(make) -> None:
    mesh = make()
    centers = mesh.vertices[mesh.faces].mean(axis=1)
    assert ((mesh.face_normals * centers).sum(axis=1) > 0).all()


def test_primitives_are_registered_and_check_sizes() -> None:
    assert {"box", "sphere", "plane"} <= set(vs.registry.shape3d.list())
    assert vs.registry.shape3d.get("box") is scene3d.box
    assert {"flat", "lambert"} <= set(vs.registry.material.list())
    with pytest.raises(ValueError, match="positive"):
        scene3d.box(0)
    with pytest.raises(ValueError, match="segments >= 3"):
        scene3d.sphere(segments=2)


def test_a_registered_material_is_used_by_name() -> None:
    @vs.registry.material(name="snow")
    def snow() -> scene3d.Material:
        return scene3d.Flat("white")

    try:
        assert scene3d.box(material="snow").material.rgb == (1.0, 1.0, 1.0)
    finally:
        vs.registry.material.unregister("snow")
    with pytest.raises(vs.errors.UnknownNameError):
        scene3d.box(material="snowy")


def test_mesh_checks_its_arrays_and_bakes_transforms() -> None:
    with pytest.raises(ValueError, match=r"\(N, 3\)"):
        scene3d.Mesh([[0, 0]], [[0, 0, 0]])
    with pytest.raises(ValueError, match="name vertices"):
        scene3d.Mesh([[0, 0, 0]], [[0, 1, 2]])
    mirrored = scene3d.box().transformed(vs.Matrix3D.scale(-1, 1, 1))
    centers = mirrored.vertices[mirrored.faces].mean(axis=1)
    assert ((mirrored.face_normals * centers).sum(axis=1) > 0).all()


def test_back_faces_are_culled_unless_double_sided() -> None:
    assert len(render(scene3d.box(), _orbit(), SIZE, SIZE)) == 3
    inside_out = scene3d.box(material=scene3d.Flat(double_sided=True))
    assert len(render(inside_out, _orbit(), SIZE, SIZE, hidden="keep")) == 6
    below = _orbit(elevation=-30)
    assert render(scene3d.plane(material="flat"), below, SIZE, SIZE) == []
    assert len(render(scene3d.plane(), below, SIZE, SIZE)) == 1


def test_mirrored_nodes_keep_their_fronts() -> None:
    assert len(render(scene3d.box().scale(-1, 1, 1), _orbit(), SIZE, SIZE)) == 3


def test_faces_behind_the_near_limit_are_dropped() -> None:
    camera = scene3d.PerspectiveCamera(position=(0, 0, 0.3), near=1.0)
    assert render(scene3d.box(0.5, 0.5, 0.5, material=scene3d.Flat(double_sided=True)), camera, SIZE, SIZE) == []


def test_painter_sort_draws_far_things_first() -> None:
    world = scene3d.World()
    world.add(scene3d.plane(8, 8, material=scene3d.Flat("gray", double_sided=True)))
    world.add(scene3d.box(material=scene3d.Flat("red"))).translate(0, 0.5, 2)
    world.add(scene3d.box(material=scene3d.Flat("blue"))).translate(0, 0.5, -2)
    fills = [face.fill for face in render(world, _orbit(azimuth=0, distance=9), SIZE, SIZE)]
    assert fills[0] == "#808080" and fills.index("#0000ff") < fills.index("#ff0000")


def test_lambert_lights_faces_turned_to_the_key_light() -> None:
    faces = render(scene3d.box(material=scene3d.Lambert("white")), _orbit(), SIZE, SIZE)
    brightness = {face.fill for face in faces}
    assert len(brightness) == 3 and "#ffffff" not in brightness


def test_theme_palette_names_follow_the_active_theme() -> None:
    material = scene3d.Flat("accent")
    with vs.themes.default.dark:
        assert material.rgb == vs.themes.default.dark.palette["accent"].rgb
    assert material.rgb == vs.themes.default.palette["accent"].rgb


def test_palette_names_follow_the_document_theme_when_written() -> None:
    dark, light = vs.themes.default.dark.palette["accent"].hex, vs.themes.default.palette["accent"].hex
    doc = vs.Document(100, 100, color_scheme="dark")
    view = doc.add(scene3d.View3D(scene3d.box(material=scene3d.Lambert("accent")), _orbit(), width=100, height=100))
    view.translate(5, 0)
    written = doc.to_string()
    assert "translate" in written and light.lower() not in written.lower()
    assert view.faces and doc.to_string() == written
    flat = vs.Document(100, 100, color_scheme="dark")
    flat.add(scene3d.View3D(scene3d.box(material=scene3d.Flat("accent")), _orbit(), width=100, height=100))
    assert dark.lower() in flat.to_string().lower()


def test_palette_names_in_a_scene_build_use_the_scene_theme() -> None:
    class Night(vs.video.Scene):
        width, height, theme = 100, 100, vs.themes.get("default").dark

        def build(self, doc: vs.Document) -> None:
            doc.add(scene3d.View3D(scene3d.box(material=scene3d.Flat("accent")), _orbit(), width=100, height=100))

    written = Night().document.to_string().lower()
    assert vs.themes.default.dark.palette["accent"].hex.lower() in written
    assert vs.themes.default.palette["accent"].hex.lower() not in written


def test_a_palette_name_only_the_document_theme_has_is_read_when_written() -> None:
    brand = vs.themes.get("default").replace(name="brand", palette={"brand": "#123456"})
    doc = vs.Document(100, 100, theme=brand)
    view = doc.add(scene3d.View3D(scene3d.box(material=scene3d.Flat("brand")), _orbit(), width=100, height=100))
    assert "#123456" in doc.to_string().lower()
    assert view.faces and view.faces[0].fill != "#123456"
    stray = vs.Document(100, 100)
    stray.add(scene3d.View3D(scene3d.box(material=scene3d.Flat("brandx")), _orbit(), width=100, height=100))
    with pytest.raises(ValueError, match="brandx"):
        stray.to_string()


def test_plain_colors_are_not_redrawn_for_another_theme() -> None:
    view = scene3d.View3D(scene3d.box(material=scene3d.Flat("teal")), _orbit())
    assert view.faces and "_theme_recipe" not in view.__dict__
    themed = scene3d.View3D(scene3d.box(material=scene3d.Flat("accent")), _orbit())
    assert themed.faces and "_theme_recipe" in themed.__dict__


def test_view_is_a_group_sized_to_the_viewport() -> None:
    world = scene3d.World(background="white")
    world.add(scene3d.sphere(segments=12, rings=6))
    view = scene3d.View3D(world, _orbit(), width=300, height=150)
    assert isinstance(view, vs.Group) and view.bbox == vs.BBox(0, 0, 300, 150)
    assert view.world is world and view.camera is not None
    background = view.children[0]
    assert isinstance(background, vs.Rect) and background.fill == vs.Color("white")
    assert all(face.tag == "path" for face in view.faces)
    doc = vs.Document(300, 150)
    doc.add(view)
    pixels = doc.to_object("numpy")
    assert pixels.shape[:2] == (150, 300) and pixels[75, 150, 2] > pixels[75, 150, 0]
    with pytest.raises(ValueError, match="positive size"):
        scene3d.View3D(world, _orbit(), width=0)


@pytest.mark.parametrize("camera", [_orbit(), scene3d.OrthographicCamera(height=3).orbit(azimuth=40, elevation=30,
                                                                                          distance=6)])
def test_project_puts_world_points_on_the_drawn_faces(camera: scene3d.Camera) -> None:
    view = scene3d.View3D(scene3d.box(), camera, width=300, height=150, seam=0)
    view.translate(20, 10)
    corners = np.array([view.project((x, y, z)) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)])
    bounds = [face.bbox for face in view.faces]
    assert all(box is not None for box in bounds)
    boxes = np.array([(box.x, box.y, box.x + box.width, box.y + box.height) for box in bounds if box is not None])
    assert np.allclose(corners.min(axis=0), boxes[:, :2].min(axis=0) + (20, 10), atol=1e-6)
    assert np.allclose(corners.max(axis=0), boxes[:, 2:].max(axis=0) + (20, 10), atol=1e-6)
    with pytest.raises(ValueError, match="three numbers"):
        view.project((1, 2))


def test_translucent_faces_skip_the_seam_stroke() -> None:
    view = scene3d.View3D(scene3d.box(material=scene3d.Flat("red", opacity=0.5)), _orbit())
    assert all(face.get("stroke") is None and face.fill_opacity == 0.5 for face in view.faces)


@pytest.mark.parametrize("item", [scene3d.World(), scene3d.box(), scene3d.Group3D(), scene3d.Node(),
                                  scene3d.PerspectiveCamera(position=(3, 3, 5)), scene3d.OrthographicCamera(),
                                  scene3d.Flat(), scene3d.Lambert("accent"), vs.registry.shape3d,
                                  vs.registry.material])
def test_previews(item: Any) -> None:
    assert item._repr_svg_().startswith("<svg")
    doc = vs.Document()
    assert not doc.add(item).visual_bbox.empty


def test_surface_is_a_height_grid_facing_up() -> None:
    heights = np.array([[0.0, 0.2, 0.0], [0.1, 1.0, 0.3]])
    mesh = scene3d.surface(heights, 4, 2)
    assert "surface" in vs.registry.shape3d.list()
    assert mesh.vertices.shape == (6, 3) and mesh.faces.shape == (4, 3)
    assert mesh.vertices[:, 1].reshape(2, 3).tolist() == heights.tolist()
    assert (mesh.face_normals[:, 1] > 0).all() and mesh.material.double_sided
    with pytest.raises(ValueError, match="2 by 2"):
        scene3d.surface([[0, 1, 2]])
    with pytest.raises(ValueError, match="one color per cell"):
        scene3d.surface(heights, face_colors=["red"])


def _fills(view: scene3d.View3D) -> list[str]:
    return [vs.Color.from_string(str(face.fill)).hex for face in view.faces]


def test_face_colors_replace_the_material_color_and_keep_its_shading() -> None:
    camera = scene3d.PerspectiveCamera().orbit(azimuth=0, elevation=60, distance=5)
    flat = scene3d.View3D(scene3d.surface([[0, 0, 0], [0, 0, 0]], 2, 1, material="flat",
                                          face_colors=["red", "blue"]), camera)
    assert set(_fills(flat)) == {"#ff0000", "#0000ff"}
    lit = scene3d.View3D(scene3d.surface([[0, 0], [0, 0]], face_colors=np.array([[1.0, 1.0, 1.0]])), camera)
    plain = scene3d.View3D(scene3d.surface([[0, 0], [0, 0]], material=scene3d.Lambert("white")), camera)
    assert _fills(lit) == _fills(plain)
    with pytest.raises(ValueError, match="one color per face"):
        scene3d.Mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], face_colors=["red", "blue"])
    box = scene3d.box()
    moved = scene3d.Mesh(box.vertices, box.faces, face_colors=["red"] * 6).transformed(vs.Matrix3D.scale(2, 2, 2))
    assert moved.face_colors is not None and moved.face_colors.shape == (6, 3)


def test_a_world_light_stays_put_as_the_camera_turns() -> None:
    ball = scene3d.sphere(material=scene3d.Lambert("white", ambient=0.0), segments=12, rings=6)

    def lit_side(azimuth: float, light: tuple[float, float, float] | None) -> float:
        view = scene3d.View3D(ball, _orbit(azimuth=azimuth, elevation=0), width=100, height=100, light=light)
        brightest = max(view.faces, key=lambda face: sum(vs.Color(str(face.fill)).rgb))
        box = brightest.bbox
        assert not box.empty
        return box.center.x - view.project((0, 0, 0)).x

    assert lit_side(0, (1, 0, 0)) > 0 and lit_side(180, (1, 0, 0)) < 0
    assert lit_side(0, None) < 0 and lit_side(180, None) < 0
    saved = scene3d.View3D(ball, _orbit(), light=(1, 0, 0))
    params = saved.to_params()
    assert params is not None and params["light"] == [1.0, 0.0, 0.0]
    assert scene3d.View3D.from_params(params).to_string() == saved.to_string()
    with pytest.raises(ValueError, match="light direction"):
        scene3d.View3D(ball, _orbit(), light=(1, 0))  # type: ignore[arg-type]


@pytest.mark.parametrize("camera", [scene3d.PerspectiveCamera(fov=40), scene3d.OrthographicCamera(height=4)],
                         ids=["perspective", "orthographic"])
def test_project_points_equals_project(camera):
    camera.orbit(azimuth=33, elevation=27, distance=7, target=(0.1, 0.2, -0.3))
    view = scene3d.View3D(scene3d.box(), camera, width=317, height=211)
    view.translate(13.7, -4.1).rotate(17).scale(1.3)
    points = np.random.default_rng(0).normal(size=(500, 3)) * 3

    spots = view.project_points(points)

    assert spots.shape == (500, 2)
    assert np.array_equal(spots, np.array([view.project(point) for point in points]))
    assert np.array_equal(view.project_points(points.tolist()), spots)


def test_project_points_reads_lengths_in_the_world_unit():
    world = scene3d.World(unit="mm")
    world.add(scene3d.box(10, 10, 10))
    view = scene3d.View3D(world, scene3d.PerspectiveCamera().orbit(distance=100), width=200, height=100)
    points = [("2cm", 0, "0.5in"), (20, 0, 12.7), np.array([1.0, 2.0, 3.0])]

    assert np.array_equal(view.project_points(points), np.array([view.project(point) for point in points]))


def test_project_points_takes_no_points_or_rejects_what_is_not_points():
    view = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera())

    assert view.project_points([]).shape == (0, 2)
    rejected: tuple[Any, ...] = ((1, 2, 3), [(1, 2)], np.zeros((2, 4)), "abc", 5)
    for wrong in rejected:
        with pytest.raises(ValueError, match="3D point"):
            view.project_points(wrong)

