"""The raster renderer: pixels against the vector renderer, faces through each other, see-through layers,
smooth shading, shadows, labels on top, near clipping and the picture's size."""

from typing import Any

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d

WIDTH, HEIGHT = 160, 120


def _orbit(**options: Any) -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera().orbit(**{"azimuth": 30, "elevation": 25, "distance": 4, **options})


def _pixels(world: scene3d.Node, camera: scene3d.Camera, renderer: str, **options: Any) -> np.ndarray:
    view = scene3d.View3D(world, camera, width=WIDTH, height=HEIGHT, background="white", renderer=renderer, **options)
    return view.rasterize(scale=2)[..., :3]


def _ground_world() -> scene3d.World:
    world = scene3d.World(ground=0)
    world.add(scene3d.plane(4, 4))
    world.add(scene3d.box(material=scene3d.Lambert("tomato"))).translate(0, 0.5, 0)
    return world


def _glass_world() -> scene3d.World:
    world = scene3d.World()
    world.add(scene3d.box(material=scene3d.Lambert("tomato")))
    world.add(scene3d.sphere(0.4, material=scene3d.materials.glass())).translate(0, 0, 1)
    return world


SCENES = {
    "lambert box": (lambda: scene3d.box(), _orbit),
    "flat box": (lambda: scene3d.box(material=scene3d.Flat("teal")), _orbit),
    "sphere": (lambda: scene3d.sphere(), _orbit),
    "torus": (lambda: scene3d.torus(), _orbit),
    "face colors": (lambda: scene3d.Mesh(scene3d.box().vertices, scene3d.box().faces,
                                         face_colors=["red", "green", "blue", "yellow", "white", "black"]), _orbit),
    "ground shadow": (_ground_world, lambda: _orbit(elevation=35, distance=7)),
    "orthographic": (lambda: scene3d.box(), lambda: scene3d.OrthographicCamera(height=3).orbit(azimuth=30, elevation=25)),
    "see-through": (_glass_world, _orbit),
}


@pytest.mark.parametrize("scene", list(SCENES))
def test_raster_matches_vector(scene: str) -> None:
    make, camera = SCENES[scene]
    vector = _pixels(make(), camera(), "vector")
    raster = _pixels(make(), camera(), "raster")
    difference = np.abs(vector - raster)
    assert difference.shape == (HEIGHT * 2, WIDTH * 2, 3)
    assert difference.mean() * 255 < 1.0
    assert np.mean(difference.max(axis=-1) > 0.1) < 0.02


def test_without_seams_only_edges_differ() -> None:
    difference = np.abs(_pixels(scene3d.box(), _orbit(), "vector", seam=0) - _pixels(scene3d.box(), _orbit(), "raster"))
    assert difference.mean() * 255 < 0.25 and difference.max() < 0.3


def _crossing() -> scene3d.World:
    """Two squares through each other along the y axis: red turned +30 degrees (its left half nearer), blue -30."""
    square = [[-1.0, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]]
    world = scene3d.World()
    world.add(scene3d.Mesh(square, [[0, 1, 2, 3]], material=scene3d.Flat("#ff0000", double_sided=True))).rotate_y(30)
    world.add(scene3d.Mesh(square, [[0, 1, 2, 3]], material=scene3d.Flat("#0000ff", double_sided=True))).rotate_y(-30)
    return world


def test_faces_through_each_other_cut_per_pixel() -> None:
    camera = scene3d.OrthographicCamera(height=3).orbit(azimuth=0, elevation=0, distance=5)
    view = scene3d.View3D(_crossing(), camera, width=100, height=100, renderer="raster")
    pixels = view[0].to_array()
    left, right = pixels[100, 50], pixels[100, 150]
    assert left.tolist() == [1.0, 0.0, 0.0] and right.tolist() == [0.0, 0.0, 1.0]


def test_crossing_faces_agree_with_exact_vector_not_with_sort() -> None:
    camera = scene3d.OrthographicCamera(height=3).orbit(azimuth=0, elevation=0, distance=5)
    raster = _pixels(_crossing(), camera, "raster")
    exact = _pixels(_crossing(), camera, "vector", seam=0)
    sort = _pixels(_crossing(), camera, "vector", seam=0, visibility="sort")
    assert np.mean(np.abs(raster - exact).max(axis=-1) > 0.5) < 0.01
    assert np.mean(np.abs(raster - sort).max(axis=-1) > 0.5) > 0.1


class _Smooth(scene3d.Mesh):
    """A mesh with vertex normals, as meshes read from files carry them."""

    def __init__(self, vertices: Any, faces: Any, normals: Any, **options: Any) -> None:
        super().__init__(vertices, faces, **options)
        self._normals = np.asarray(normals, dtype=float)

    @property
    def vertex_normals(self) -> np.ndarray:
        return self._normals


def test_vertex_normals_shade_smoothly() -> None:
    square = [[-1.0, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]]
    tilt = np.array([[-0.8, 0, 0.6], [0.8, 0, 0.6], [0.8, 0, 0.6], [-0.8, 0, 0.6]])
    camera = scene3d.OrthographicCamera(height=2.2).orbit(azimuth=0, elevation=0, distance=5)
    light = (-1, 0, 1)
    flat = scene3d.View3D(scene3d.Mesh(square, [[0, 1, 2, 3]], material=scene3d.Lambert("white", ambient=0)), camera,
                          width=100, height=100, renderer="raster", light=light)[0].to_array()
    smooth = scene3d.View3D(_Smooth(square, [[0, 1, 2, 3]], tilt, material=scene3d.Lambert("white", ambient=0)), camera,
                            width=100, height=100, renderer="raster", light=light)[0].to_array()
    row = 100
    assert np.ptp(flat[row, 20:180, 0]) < 1e-6
    assert smooth[row, 20, 0] > smooth[row, 100, 0] > smooth[row, 180, 0]
    assert smooth[row, 180, 0] < 0.05


def test_see_through_faces_blend_over_what_is_behind() -> None:
    camera = scene3d.OrthographicCamera(height=3).orbit(azimuth=0, elevation=0, distance=5)
    square = [[-1.0, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]]
    world = scene3d.World()
    world.add(scene3d.Mesh(square, [[0, 1, 2, 3]], material=scene3d.Flat("#0000ff")))
    world.add(scene3d.Mesh(square, [[0, 1, 2, 3]], material=scene3d.Flat("#ff0000", opacity=0.5))).translate(0, 0, 0.5)
    world.add(scene3d.Mesh(square, [[0, 1, 2, 3]], material=scene3d.Flat("#00ff00", opacity=0.5))).translate(0, 0, 1)
    view = scene3d.View3D(world, camera, width=100, height=100, renderer="raster")
    assert view[0].to_array()[100, 100].tolist() == pytest.approx([0.25, 0.5, 0.25], abs=1e-3)


def test_shadows_darken_the_ground_and_not_the_box() -> None:
    camera = _orbit(elevation=35, distance=7)
    lit = scene3d.View3D(_ground_world(), camera, renderer="raster", width=WIDTH, height=HEIGHT)
    world = _ground_world()
    world.ground = None
    plain = scene3d.View3D(world, camera, renderer="raster", width=WIDTH, height=HEIGHT)
    shaded, bare = lit[0].to_array(), plain[0].to_array()
    darker = (bare - shaded).max(axis=-1) > 0.02
    assert 0.01 < darker.mean() < 0.5
    assert lit.shadow is None
    assert not (shaded - bare > 1e-6).any()


def test_labels_on_top_stay_paths_over_the_picture() -> None:
    world = scene3d.World()
    world.add(scene3d.box())
    world.add(scene3d.Label3D("top", on_top=True)).translate(0, 1.2, 0)
    world.add(scene3d.Label3D("in", size=0.3)).translate(0, 0, 0.6)
    view = scene3d.View3D(world, _orbit(), renderer="raster")
    tags = [child.tag for child in view]
    assert tags[0] == "image" and set(tags[1:]) == {"path"} and len(tags) > 2
    assert view.get("stroke-width") == 0.75
    assert view.faces == view.children[1:]


def test_camera_inside_a_box_clips_at_the_near_limit() -> None:
    room = scene3d.box(4, 4, 4, material=scene3d.Lambert("white", double_sided=True))
    camera = scene3d.PerspectiveCamera(position=(0, 0, 1.5), target=(0, 0, -1))
    view = scene3d.View3D(room, camera, width=60, height=40, renderer="raster")
    image = view[0]
    assert image.alpha == 1.0 and image.shape == (80, 120)


def test_the_picture_follows_dpi() -> None:
    view = scene3d.View3D(scene3d.box(), _orbit(), width=100, height=50, renderer="raster", dpi=96)
    image = view[0]
    assert image.shape == (50, 100) and (image.width, image.height) == (100.0, 50.0)
    assert scene3d.View3D(scene3d.box(), _orbit(), width=100, height=50, renderer="raster", dpi=288)[0].shape == (150, 300)


def test_nothing_to_draw_keeps_the_view_size() -> None:
    view = scene3d.View3D(scene3d.World(), _orbit(), width=80, height=60, renderer="raster")
    assert [child.tag for child in view] == ["rect"]
    assert view.bbox == svg.BBox(0, 0, 80, 60)


def test_exports_like_any_image() -> None:
    doc = svg.Document(WIDTH, HEIGHT)
    doc.add(scene3d.View3D(_ground_world(), _orbit(), width=WIDTH, height=HEIGHT, renderer="raster"))
    assert doc.export("pdf")[:4] == b"%PDF"
    assert "data:image/png;base64," in doc.to_string()
