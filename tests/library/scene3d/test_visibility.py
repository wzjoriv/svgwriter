"""Exact visibility: clipping, plane splitting, coplanar rules, fragment joins, seams and hidden faces.

Rendered views are checked against a ray cast of the same world: at every pixel away from an edge the
color must be that of the nearest face the pixel's ray hits.
"""

import math
import time

import numpy as np
import pytest

import vecscript as vs
from vecscript import scene3d
from vecscript._internal._typography._bundled import BUNDLED_FAMILY as FONT
from vecscript.library.scene3d._math import face_normals
from vecscript.library.scene3d.render import bsp, render
from vecscript.library.scene3d.render.project import collect

SIZE = 120
WHITE = np.array([255.0, 255.0, 255.0])
MISMATCH = 0.002
"""Share of interior pixels allowed to differ from the ray cast (anti-aliasing aside)."""


def _ray_cast(world: scene3d.Node, camera: scene3d.PerspectiveCamera, size: int) -> np.ndarray:
    """``(size, size, 3)`` color of the nearest front face hit through each pixel center (white for none)."""
    view = np.linalg.inv(np.asarray(camera.world_matrix))
    focal = 1.0 / math.tan(math.radians(camera.fov) / 2)
    centers = (np.arange(size) + 0.5) / size * 2 - 1
    x, y = np.meshgrid(centers, -centers)
    rays = np.stack([x / focal, y / focal, -np.ones_like(x)], axis=-1).reshape(-1, 3)
    nearest = np.full(len(rays), np.inf)
    color = np.tile(WHITE, (len(rays), 1))
    for mesh, matrix in collect(world):
        points = (mesh.vertices @ matrix[:3, :3].T + matrix[:3, 3]) @ view[:3, :3].T + view[:3, 3]
        rgb = np.array(mesh.material.rgb) * 255
        for face in points[mesh.faces]:
            normal = face_normals(face[None])[0]
            facing = normal @ -face[0] > 0
            if not (facing or mesh.material.double_sided):
                continue
            along = rays @ normal
            with np.errstate(divide="ignore", invalid="ignore"):
                t = (face[0] @ normal) / along
            hit = rays * t[:, None]
            inside = (t * 1.0 > 0) & (-hit[:, 2] >= camera.near)
            for i in range(len(face)):
                edge = np.cross(face[(i + 1) % len(face)] - face[i], hit - face[i]) @ normal
                inside &= edge >= 0
            better = inside & (t < nearest)
            nearest[better] = t[better]
            color[better] = rgb
    return color.reshape(size, size, 3)


def _mismatch(world: scene3d.Node, camera: scene3d.PerspectiveCamera, reference: scene3d.Node | None = None,
              **options) -> float:
    doc = vs.Document(SIZE, SIZE)
    doc.add(scene3d.View3D(world, camera, width=SIZE, height=SIZE, background="white", **options))
    drawn = doc.to_object("numpy")[..., :3].astype(float) * 255
    expected = _ray_cast(world if reference is None else reference, camera, SIZE)
    same = np.ones(expected.shape[:2], dtype=bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            same &= (np.roll(expected, (dy, dx), axis=(0, 1)) == expected).all(axis=-1)
    same[[0, -1], :] = same[:, [0, -1]] = False
    wrong = (np.abs(drawn - expected).max(axis=-1) > 40) & same
    return float(wrong.sum() / same.sum())


def _letters(convex: bool) -> scene3d.World:
    """Two words passing through each other, fronts and backs in one color and sides in another; with
    *convex*, every face is cut into the convex pieces the renderer paints (for the ray cast)."""
    world = scene3d.World()
    for content, turn, (cap, side) in (("e3", 0, ("#2040d0", "#d03020")), ("%B", 35, ("#20a040", "#c0a020"))):
        word = scene3d.text(content, depth=0.4, size=1.4, font_family=FONT)
        faces = word.face_list()
        if convex:
            split = word._convex_split()
            assert split is not None
            faces = [piece.tolist() for piece in split[0]]
            owners = split[1]
        else:
            owners = np.arange(len(faces))
        flat = np.abs(word.face_normals[owners][:, 2]) > 0.99
        holder = world.add(scene3d.Group3D()).rotate_y(turn)
        for mask, color in ((flat, cap), (~flat, side)):
            holder.add(scene3d.Mesh(word.vertices, [face for face, keep in zip(faces, mask, strict=True) if keep],
                                    material=scene3d.Flat(color)))
    return world


def test_letters_with_holes_and_hollows_paint_in_the_right_order() -> None:
    camera = scene3d.PerspectiveCamera(fov=45).orbit(azimuth=30, elevation=20, distance=3.2)
    assert _mismatch(_letters(False), camera, _letters(True)) < MISMATCH


def _interpenetrating() -> scene3d.World:
    world = scene3d.World()
    world.add(scene3d.box(2, 1, 1, material=scene3d.Flat("#d03020"))).rotate_y(20)
    world.add(scene3d.box(1, 2, 1, material=scene3d.Flat("#2040d0"))).rotate_x(30)
    return world


def _cycle() -> scene3d.World:
    world = scene3d.World()
    for i, color in enumerate(("#d03020", "#20a040", "#2040d0")):
        turn = world.add(scene3d.Group3D()).rotate_y(i * 120)
        turn.add(scene3d.box(4, 0.3, 0.6, material=scene3d.Flat(color))).rotate_z(12).translate(0, 0, 0.7)
    return world


def _room() -> scene3d.World:
    world = scene3d.World()
    world.add(scene3d.box(1, 1, 1, material=scene3d.Flat("#d03020"))).translate(0, 0.5, 0)
    world.add(scene3d.box(6, 3, 6, material=scene3d.Flat("#8080a0", double_sided=True))).translate(0, 1.5, 0)
    world.add(scene3d.sphere(0.4, segments=12, rings=6, material=scene3d.Flat("#20a040"))).translate(1, 0.4, 1)
    return world


def _top(distance: float = 8.0) -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera().orbit(azimuth=0, elevation=89, distance=distance)


@pytest.mark.parametrize(("world", "camera"), [
    (_interpenetrating(), scene3d.PerspectiveCamera().orbit(azimuth=35, elevation=25, distance=5)),
    (_cycle(), _top()),
    (_room(), scene3d.PerspectiveCamera(position=(2, 1.2, 2.5), target=(0, 0.5, 0))),
    (_room(), scene3d.PerspectiveCamera(position=(0.2, 0.5, 0.1), target=(1, 0.3, 1))),
], ids=["interpenetrating", "cycle", "inside", "inside-a-box"])
def test_exact_order_matches_a_ray_cast(world: scene3d.World, camera: scene3d.PerspectiveCamera) -> None:
    assert _mismatch(world, camera) < MISMATCH
    assert _mismatch(world, camera, hidden="keep") < MISMATCH


def test_sort_gets_cycles_wrong_and_exact_gets_them_right() -> None:
    assert _mismatch(_cycle(), _top(), visibility="sort") > 5 * MISMATCH
    assert _mismatch(_cycle(), _top()) < MISMATCH


def test_near_clipping_cuts_faces_through_the_camera() -> None:
    floor = scene3d.plane(10, 10, material=scene3d.Flat("gray"))
    camera = scene3d.PerspectiveCamera(position=(0, 0.5, 0), target=(0, 0, -3))
    (face,) = render(floor, camera, SIZE, SIZE)
    corners = face.polygons[0]
    assert np.isfinite(corners).all() and corners[:, 1].min() > 0
    assert corners[:, 0].min() == pytest.approx(0) and corners[:, 0].max() == pytest.approx(SIZE)
    assert corners[:, 1].max() == pytest.approx(SIZE)


def test_orthographic_views_clip_to_their_box() -> None:
    camera = scene3d.OrthographicCamera(height=1).orbit(azimuth=0, elevation=0, distance=5)
    (face,) = render(scene3d.box(4, 4, 4, material="flat"), camera, 100, 100)
    assert face.polygons[0].min() == pytest.approx(0) and face.polygons[0].max() == pytest.approx(100)


def test_coplanar_faces_follow_render_order_then_priority() -> None:
    def top(world: scene3d.World) -> str:
        return render(world, scene3d.PerspectiveCamera().orbit(elevation=60), SIZE, SIZE)[-1].fill

    def square(color: str, *, render_order: int = 0, material_order: int = 0) -> scene3d.Mesh:
        return scene3d.Mesh([[-1, 0, 1], [1, 0, 1], [1, 0, -1], [-1, 0, -1]], [[0, 1, 2, 3]],
                            material=scene3d.Flat(color, render_order=material_order), render_order=render_order)

    world = scene3d.World()
    world.add(square("#ff0000", render_order=1))
    world.add(square("#0000ff"))
    assert top(world) == "#ff0000"
    world = scene3d.World()
    world.add(square("#ff0000", material_order=2))
    world.add(square("#0000ff", material_order=1))
    assert top(world) == "#ff0000"


def test_split_pieces_join_back_into_one_path() -> None:
    world = scene3d.World()
    world.add(scene3d.plane(6, 6, material=scene3d.Flat("gray")))
    world.add(scene3d.box(0.4, 3, 0.4, material=scene3d.Flat("blue"))).translate(0.3, 0, 0.3)
    bsp._CACHE.clear()
    faces = render(world, scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=30, distance=6), SIZE, SIZE)
    (tree,) = bsp._CACHE.values()
    assert len(tree.fragments) > 7
    (floor,) = [face for face in faces if face.fill == "#808080"]
    assert len(floor.polygons) == 1


def test_hidden_faces_are_dropped_unless_kept() -> None:
    world = scene3d.World()
    world.add(scene3d.box(material=scene3d.Flat("red"))).translate(0, 0, -3)
    world.add(scene3d.box(3, 3, 0.2, material=scene3d.Flat("blue")))
    camera = scene3d.PerspectiveCamera(position=(0, 0, 5))
    assert {face.fill for face in render(world, camera, SIZE, SIZE)} == {"#0000ff"}
    kept = render(world, camera, SIZE, SIZE, hidden="keep")
    assert [face.fill for face in kept][0] == "#ff0000"
    see_through = scene3d.World()
    see_through.add(scene3d.box(material=scene3d.Flat("red"))).translate(0, 0, -3)
    see_through.add(scene3d.box(3, 3, 0.2, material=scene3d.Flat("blue", opacity=0.5)))
    assert "#ff0000" in {face.fill for face in render(see_through, camera, SIZE, SIZE)}


def test_faces_with_fewer_corners_hide_behind_larger_ones() -> None:
    from vecscript.library.scene3d.render.occlusion import hidden
    from vecscript.library.scene3d.render.polygons import Polygons

    triangle = np.array([[2.0, 2], [3, 2], [2, 3]])
    square = np.array([[0.0, 0], [10, 0], [10, 10], [0, 10]])
    assert hidden(Polygons.from_list([triangle, square], np.array([0, 1]), 2), np.ones(2, bool), 1e-9).tolist() \
        == [True, False]


def test_seam_width_is_an_option() -> None:
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25)
    view = scene3d.View3D(scene3d.box(), camera)
    assert view.stroke_width == vs.Length(0.75) and view.stroke_linejoin == "round"
    assert all(face.stroke == face.fill and face.get("stroke-width") is None for face in view.faces)
    assert scene3d.View3D(scene3d.box(), camera, stroke_width=2).stroke_width == vs.Length(2)
    bare = scene3d.View3D(scene3d.box(), camera, seam=0)
    assert all(face.get("stroke") is None for face in bare.faces) and bare.get("stroke-width") is None
    with pytest.raises(ValueError, match="seam"):
        scene3d.View3D(scene3d.box(), camera, seam=-1)
    with pytest.raises(ValueError, match="visibility"):
        scene3d.View3D(scene3d.box(), camera, visibility="raster")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="hidden"):
        scene3d.View3D(scene3d.box(), camera, hidden="dashed")  # type: ignore[arg-type]


def test_the_partition_is_reused_while_only_the_camera_moves() -> None:
    world = _cycle()
    bsp._CACHE.clear()
    render(world, _top(), SIZE, SIZE)
    (tree,) = bsp._CACHE.values()
    render(world, scene3d.PerspectiveCamera().orbit(azimuth=70, elevation=30, distance=8), SIZE, SIZE)
    assert list(bsp._CACHE.values()) == [tree]
    world.children[0].translate(0, 0.1, 0)
    render(world, _top(), SIZE, SIZE)
    assert len(bsp._CACHE) == 2


def test_a_moderate_scene_renders_quickly() -> None:
    world = scene3d.World()
    world.add(scene3d.plane(8, 8))
    for i in range(4):
        world.add(scene3d.box()).translate(-2.5 + i * 1.6, 0.5, -1).rotate_y(15 * i)
        world.add(scene3d.sphere(0.6, segments=24, rings=12)).translate(-2.5 + i * 1.6, 0.6, 1.2)
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=9)
    render(world, camera, 400, 300)
    takes = []
    for azimuth in (40, 50, 60):
        start = time.perf_counter()
        camera.orbit(azimuth=azimuth, elevation=25, distance=9)
        render(world, camera, 400, 300)
        takes.append(time.perf_counter() - start)
    assert min(takes) < 1.0, takes
