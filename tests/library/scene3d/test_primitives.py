"""The rounded box, the prism and extrude."""

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d
from svgwriter._internal._typography._bundled import BUNDLED_FAMILY as FONT

pytestmark = pytest.mark.pure


def _faces_out(mesh: scene3d.Mesh) -> bool:
    """Whether every face with an area points away from the mesh's center (true for convex solids)."""
    middle = (mesh.vertices.max(axis=0) + mesh.vertices.min(axis=0)) / 2
    centers = np.array([mesh.vertices[face].mean(axis=0) for face in mesh.face_list()]) - middle
    normals = mesh.face_normals
    real = np.linalg.norm(normals, axis=1) > 0
    return bool(((normals * centers).sum(axis=1)[real] > 0).all())


@pytest.mark.parametrize("make", [lambda: scene3d.box(2, 1, 1.5, radius=0.3), lambda: scene3d.prism(3),
                                  lambda: scene3d.prism(7, radius=1, height=0.2),
                                  lambda: scene3d.extrude([(0, 0), (2, 0), (2, 1), (0, 1)]),
                                  lambda: scene3d.extrude([(0, 1), (2, 1), (2, 0), (0, 0)]),
                                  lambda: scene3d.extrude(svg.circle(0, 0, 1), depth=0.2)])
def test_new_primitives_face_outwards(make) -> None:
    assert _faces_out(make())


def test_rounded_box_keeps_its_size_and_sharp_box_is_unchanged() -> None:
    soft = scene3d.box(2, 1, 1.5, radius=0.5, segments=2)
    assert np.ptp(soft.vertices, axis=0).tolist() == [2.0, 1.0, 1.5]
    sharp = scene3d.box(2, 1, 1.5, radius=0)
    assert sharp.vertices.tolist() == scene3d.box(2, 1, 1.5).vertices.tolist() and len(sharp.faces) == 6
    corner = soft.vertices[np.argmax(soft.vertices.sum(axis=1))]
    assert np.linalg.norm(corner - [0.5, 0.0, 0.25]) == pytest.approx(0.5)


def test_rounded_box_checks_its_radius() -> None:
    with pytest.raises(ValueError, match="radius"):
        scene3d.box(1, 1, 1, radius=0.6)
    with pytest.raises(ValueError, match="segments"):
        scene3d.box(radius=0.1, segments=0)


def test_prism_has_polygon_ends_and_a_front_side() -> None:
    column = scene3d.prism(4, radius=1, height=2)
    assert column.face_sizes.tolist() == [4] * 6
    front = column.face_normals[2:][np.argmax(column.face_normals[2:, 2])]
    assert front.tolist() == pytest.approx([0, 0, 1])
    with pytest.raises(ValueError, match="3 sides"):
        scene3d.prism(2)


def test_extrude_reads_points_y_up_and_shapes_y_down() -> None:
    gable = scene3d.extrude([(-1, 0), (1, 0), (0, 0.5)], depth=2)
    assert gable.face_sizes.tolist() == [3, 3, 4, 4, 4]
    assert gable.vertices[:, 1].max() == pytest.approx(0.5) and gable.vertices[:, 2].tolist().count(1.0) == 3
    drawn = scene3d.extrude("M0 0 H4 V2 H0 Z", depth=1)
    assert drawn.vertices[:, 1].min() == pytest.approx(-2) and drawn.vertices[:, 1].max() == pytest.approx(0)
    rounded = scene3d.extrude(svg.rect(0, 0, 4, 2, rx=0.5))
    assert rounded.face_sizes[0] > 4 and np.ptp(rounded.vertices[:, :2], axis=0).tolist() == pytest.approx([4, 2])


def test_extrude_takes_pieces_and_holes() -> None:
    pair = scene3d.extrude("M0 0 H1 V1 Z M3 3 H4 V4 Z")
    assert pair.face_sizes.tolist() == [3, 3, 4, 4, 4] * 2
    frame = scene3d.extrude("M0 0 H4 V4 H0 Z M1 1 V3 H3 V1 Z", depth=0.5)
    front = frame.face_list()[0]
    assert len(front) == 10 and len(set(front)) == 8
    walls = frame.face_normals[2:]
    inner = np.abs(frame.vertices[frame.faces[2:, 0], :2])
    hole = (inner > 0.5).all(axis=1) & (inner < 3.5).all(axis=1)
    centers = frame.vertices[frame.faces[2:]].mean(axis=1)[:, :2] - (2, -2)
    assert ((walls[:, :2] * centers).sum(axis=1)[hole] < 0).all()
    assert ((walls[:, :2] * centers).sum(axis=1)[~hole] > 0).all()


def test_text_is_a_solid_of_the_letters() -> None:
    pytest.importorskip("skia", reason="letter outlines need skia")
    word = scene3d.text("oil", depth=0.5, size=2, font_family=FONT)
    box = word.bbox
    assert box is not None
    low, high = box.low, box.high
    assert np.allclose(np.add(low, high), 0) and high[2] == 0.25
    assert np.subtract(high, low)[:2] == pytest.approx((2.0371, 1.5479), abs=1e-4)
    assert len(word.face_list()[0]) > len(set(word.face_list()[0]))
    assert len(scene3d.text("oil", size=4, font_family=FONT).vertices) == len(word.vertices)
    bold, regular = (scene3d.text("oil", font_weight=weight, font_family=FONT).bbox for weight in ("bold", "normal"))
    assert bold is not None and regular is not None
    assert bold.right > regular.right and bold.top == pytest.approx(regular.top)
    assert svg.registry.shape3d.get("text") is scene3d.text
    with pytest.raises(ValueError, match="draws nothing"):
        scene3d.text("   ")
    with pytest.raises(ValueError, match="positive"):
        scene3d.text("a", size=0)


def test_extrude_checks_its_outline() -> None:
    with pytest.raises(ValueError, match="3 distinct"):
        scene3d.extrude([(0, 0), (1, 0), (1, 0)])
    with pytest.raises(ValueError, match="no area"):
        scene3d.extrude([(0, 0), (1, 0), (2, 0)])
    with pytest.raises(ValueError, match="positive"):
        scene3d.extrude([(0, 0), (1, 0), (0, 1)], depth=0)


def test_new_primitives_are_registered_and_render() -> None:
    assert {"prism", "extrude"} <= set(svg.registry.shape3d.list())
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=6)
    for mesh in (scene3d.box(radius=0.2), scene3d.prism(), scene3d.extrude(svg.rect(-1, -0.5, 2, 1, rx=0.3), 0.4)):
        assert scene3d.View3D(mesh, camera).faces


SOLIDS = {"cylinder": lambda: scene3d.cylinder(1, 2), "cone": lambda: scene3d.cone(1, 2),
          "pyramid": lambda: scene3d.pyramid(), "capsule": lambda: scene3d.capsule(0.5, 3),
          "torus": lambda: scene3d.torus(1, 0.3)}


@pytest.mark.parametrize("name", ["cylinder", "cone", "pyramid", "capsule"])
def test_round_solids_face_outwards(name: str) -> None:
    assert _faces_out(SOLIDS[name]())


def test_torus_faces_point_away_from_its_tube() -> None:
    ring = scene3d.torus(1, 0.3, segments=12, rings=8)
    centers = np.array([ring.vertices[face].mean(axis=0) for face in ring.face_list()])
    rim = centers.copy()
    rim[:, 1] = 0
    rim *= 1 / np.linalg.norm(rim, axis=1, keepdims=True)
    assert ((ring.face_normals * (centers - rim)).sum(axis=1) > 0).all()


def test_round_solids_keep_their_size() -> None:
    sizes = {name: np.ptp(make().vertices, axis=0).round(6).tolist() for name, make in SOLIDS.items()}
    assert sizes["cylinder"] == pytest.approx([2, 2, 2], abs=0.01) and sizes["capsule"] == pytest.approx([1, 3, 1], abs=0.01)
    assert sizes["cone"][1] == 2.0 and sizes["torus"] == pytest.approx([2.6, 0.6, 2.6], abs=0.02)
    assert scene3d.pyramid(3).face_sizes.tolist() == [3, 3, 3, 3]


def test_round_solids_check_their_options() -> None:
    with pytest.raises(ValueError, match="3 segments"):
        scene3d.cylinder(segments=2)
    with pytest.raises(ValueError, match="3 sides"):
        scene3d.pyramid(2)
    with pytest.raises(ValueError, match="thinner"):
        scene3d.torus(0.5, 0.5)
    with pytest.raises(ValueError, match="twice its radius"):
        scene3d.capsule(0.5, 0.8)


@pytest.mark.parametrize("name", list(SOLIDS))
def test_round_solids_are_registered_render_and_reopen(name: str) -> None:
    assert svg.registry.shape3d.get(name) is getattr(scene3d, name)
    solid = SOLIDS[name]()
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=7)
    doc = svg.Document(160, 120)
    view = doc.add(scene3d.View3D(solid, camera, width=160, height=120))
    assert view.faces
    back = svg.Document.from_string(doc.to_string())[0]
    assert isinstance(back, scene3d.View3D)
    mesh = back.world if isinstance(back.world, scene3d.Mesh) else back.world.children[0]
    assert isinstance(mesh, scene3d.Mesh)
    assert np.allclose(mesh.vertices, solid.vertices) and np.array_equal(mesh.faces, solid.faces)
