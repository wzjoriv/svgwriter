"""Saving a View3D and opening it again: world, camera and options come back as a live view."""

import re
import warnings
from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d
from svgwriter.library.scene3d.materials import Material

WIDTH, HEIGHT = 320.0, 240.0
SIZE_OVERHEAD = 0.2
"""Largest share the saved world may add to a sphere scene's file."""
_SVGWRITER_ATTRIBUTE = re.compile(r' (?:xmlns:)?svgwriter(?::\w+)?="[^"]*"')


def _world() -> scene3d.World:
    world = scene3d.World(background="#eef")
    world.add(scene3d.plane(4, 4, name="floor", material=scene3d.Flat("#888", double_sided=True)))
    pair = world.add(scene3d.Group3D(name="pair")).translate(0, 0.5, 0)
    shared = scene3d.Lambert(svg.Color(0.9, 0.3, 0.2), ambient=0.4)
    pair.add(scene3d.sphere(name="ball", material=shared)).translate(0.8, 0, 0)
    pair.add(scene3d.box(name="box", material=shared)).rotate_y(20)
    pair.add(scene3d.box(name="hidden", material="flat")).visible = False
    return world


def _reopen(doc: svg.Document) -> tuple[Any, list[str]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        opened = svg.Document.from_string(doc.to_string())
    return opened[0], [str(w.message) for w in caught if w.category is svg.errors.ComponentWarning]


def _saved(world: scene3d.Node, camera: scene3d.Camera, **options: Any) -> tuple[Any, scene3d.View3D]:
    doc = svg.Document(WIDTH, HEIGHT)
    view = doc.add(scene3d.View3D(world, camera, width=WIDTH, height=HEIGHT, **options))
    opened, notes = _reopen(doc)
    assert not notes
    return opened, view


def _same_nodes(left: scene3d.Node, right: scene3d.Node) -> None:
    assert type(left) is type(right) and left.name == right.name and left.visible == right.visible
    assert left.t == right.t and len(left.children) == len(right.children)
    if isinstance(left, scene3d.Mesh):
        assert isinstance(right, scene3d.Mesh)
        assert np.array_equal(left.vertices, right.vertices) and np.array_equal(left.faces, right.faces)
        assert type(left.material) is type(right.material) and vars(left.material) == vars(right.material)
    for a, b in zip(left.children, right.children, strict=True):
        _same_nodes(a, b)


def test_a_saved_view_opens_as_a_view_with_its_world_and_camera() -> None:
    world = _world()
    camera = scene3d.PerspectiveCamera(fov=40, near=0.5, far=50).orbit(azimuth=35, elevation=25, distance=6)
    opened, view = _saved(world, camera, background="white")
    assert type(opened) is scene3d.View3D
    _same_nodes(opened.world, world)
    assert isinstance(opened.world, scene3d.World) and opened.world.background == world.background
    assert type(opened.camera) is scene3d.PerspectiveCamera and opened.camera.t == camera.t
    assert (opened.camera.fov, opened.camera.near, opened.camera.far) == (40.0, 0.5, 50.0)
    assert opened.camera.target == camera.target and opened.camera.up == camera.up
    assert opened.to_string() == view.to_string()


def test_visibility_options_and_coplanar_ranks_are_saved() -> None:
    world = _world()
    decal = scene3d.plane(1, 1, material=scene3d.Flat("red", render_order=3), name="decal")
    decal.render_order = 2
    world.add(decal)
    camera = scene3d.PerspectiveCamera().orbit(azimuth=35, elevation=25, distance=6)
    opened, view = _saved(world, camera, visibility="sort", hidden="keep", seam=0.5)
    assert {key: opened.to_params()[key] for key in ("visibility", "hidden", "seam")} == {
        "visibility": "sort", "hidden": "keep", "seam": 0.5}
    assert opened.world["decal"].render_order == 2 and opened.world["decal"].material.render_order == 3
    assert opened.to_string() == view.to_string()


def test_materials_shared_by_meshes_stay_shared() -> None:
    opened, _ = _saved(_world(), scene3d.PerspectiveCamera())
    assert opened.world["ball"].material is opened.world["box"].material


def test_a_reopened_view_renders_again_and_its_camera_still_moves() -> None:
    world, camera = _world(), scene3d.OrthographicCamera(height=5).orbit(azimuth=20, elevation=30, distance=8)
    opened, view = _saved(world, camera)
    again = scene3d.View3D(opened.world, opened.camera, width=WIDTH, height=HEIGHT)
    assert again.to_string() == view.to_string()
    opened.camera.orbit(azimuth=110)
    camera.orbit(azimuth=110)
    assert opened.camera.t == camera.t
    moved = scene3d.View3D(opened.world, opened.camera, width=WIDTH, height=HEIGHT)
    assert moved.to_string() == scene3d.View3D(world, camera, width=WIDTH, height=HEIGHT).to_string()


def test_a_camera_inside_the_world_stays_inside_it() -> None:
    world = _world()
    rig = world.add(scene3d.Group3D(name="rig")).translate(0, 1, 0)
    camera = scene3d.PerspectiveCamera(name="eye").orbit(azimuth=-30, elevation=10, distance=5)
    rig.add(camera)
    opened, view = _saved(world, camera)
    assert opened.camera is opened.world["eye"] and opened.to_string() == view.to_string()


def test_a_view_edited_by_another_program_opens_as_a_plain_group() -> None:
    doc = svg.Document(WIDTH, HEIGHT)
    doc.add(scene3d.View3D(_world(), scene3d.PerspectiveCamera(), width=WIDTH, height=HEIGHT))
    text = re.sub(r'(<path d="M)[-\d.]+', r"\g<1>1", doc.to_string(), count=1)
    with pytest.warns(svg.errors.ComponentWarning, match="changed by another program"):
        opened = svg.Document.from_string(text)
    assert type(opened[0]) is svg.Group


def test_saved_mesh_data_is_compact() -> None:
    world = scene3d.World()
    world.add(scene3d.sphere(segments=32, rings=16))
    doc = svg.Document(WIDTH, HEIGHT)
    doc.add(scene3d.View3D(world, scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4),
                           width=WIDTH, height=HEIGHT))
    text = doc.to_string()
    plain = _SVGWRITER_ATTRIBUTE.sub("", text)
    assert "zlib" in text and len(text) - len(plain) < SIZE_OVERHEAD * len(plain)


def test_unregistered_materials_save_the_view_as_plain_svg() -> None:
    class Glow(Material):
        pass

    doc = svg.Document(WIDTH, HEIGHT)
    doc.add(scene3d.View3D(scene3d.box(material=Glow("gold")), scene3d.PerspectiveCamera()))
    with pytest.warns(svg.errors.ComponentWarning, match="registered material"):
        text = doc.to_string()
    assert "svgwriter:params" not in text


def test_material_priority_of_older_files_reads_as_render_order() -> None:
    from svgwriter.library.scene3d._saved import read_material

    material = read_material({"kind": "flat", "state": {"color": "red", "opacity": 1.0, "double_sided": False,
                                                        "priority": 3}})
    assert material.render_order == 3


def test_layouts_are_saved_with_their_options() -> None:
    world = scene3d.World()
    world.add(scene3d.Stack3D(scene3d.box(), scene3d.sphere(), gap=0.3, axis="z", align="end", name="row"))
    world.add(scene3d.Grid3D(*(scene3d.box(0.2, 0.2, 0.2) for _ in range(3)), columns=2, gap=(0.1, 0.2)))
    world.add(scene3d.Arc3D(scene3d.box(), scene3d.box(), radius=2, step=15, face=False)).translate(0, 1, 0)
    camera = scene3d.PerspectiveCamera().orbit(azimuth=35, elevation=25, distance=8)
    opened, view = _saved(world, camera)
    _same_nodes(opened.world, world)
    for left, right in zip(opened.world.children, world.children, strict=True):
        assert isinstance(left, scene3d.Layout3D) and isinstance(right, scene3d.Layout3D)
        assert left.settings() == right.settings()
    assert opened.to_string() == view.to_string()


def test_face_colors_are_saved() -> None:
    world = scene3d.World()
    world.add(scene3d.surface(np.zeros((3, 3)), 2, 2, face_colors=["red", "lime", "blue", "white"]))
    camera = scene3d.PerspectiveCamera().orbit(azimuth=20, elevation=50, distance=5)
    opened, view = _saved(world, camera)
    mesh = opened.world.children[0]
    assert mesh.face_colors is not None and mesh.face_colors.shape == (8, 3)
    assert opened.to_string() == view.to_string()


def test_labels_and_the_ground_are_saved() -> None:
    world = scene3d.World(ground=scene3d.Ground(0.1, shadow="contact", blur=0, color="#202020"))
    world.add(scene3d.box()).translate(0, 0.6, 0)
    world.add(scene3d.Label3D("tag", size=0.4, color="accent", on_top=True, font_weight="bold", name="tag"))
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=30, distance=5)
    doc = svg.Document(WIDTH, HEIGHT)
    doc.add(scene3d.View3D(world, camera, width=WIDTH, height=HEIGHT))
    written = doc.to_string()
    opened = next(element for element in svg.Document.from_string(written).root.iter()
                  if isinstance(element, scene3d.View3D))
    assert opened.world.ground == world.ground  # type: ignore[attr-defined]
    tag = opened.world["tag"]
    assert isinstance(tag, scene3d.Label3D)
    assert (tag.text, tag.size, tag.color, tag.on_top, tag.face_camera, tag.font) == \
        ("tag", 0.4, "accent", True, True, {"font_weight": "bold"})
    assert svg.Document.from_string(written).to_string() == written
