"""Label3D: flat text in the world, facing the camera, painted with the faces or over them."""

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d
from svgwriter._internal._typography._bundled import BUNDLED_FAMILY as FONT
from svgwriter.library.scene3d.render.project import collect

SIZE = 200


def _camera(azimuth: float = 30) -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera(fov=40).orbit(azimuth=azimuth, elevation=20, distance=5)


def _letters(view: scene3d.View3D, color: str) -> list[int]:
    return [number for number, face in enumerate(view.faces) if str(face.fill) == color]


def test_a_label_is_one_path_per_letter_centered_on_its_node() -> None:
    label = scene3d.Label3D("Mars", size=0.5, font_family=FONT)
    low, high = label.vertices.min(axis=0), label.vertices.max(axis=0)
    assert np.allclose(low + high, 0) and high[2] == low[2] == 0
    assert (high - low)[:2] == pytest.approx((1.1304, 0.3716), abs=1e-4)
    view = scene3d.View3D(label, _camera(), width=SIZE, height=SIZE)
    assert len(view.faces) == 4
    assert not label.bbox.empty and repr(label) == "<Label3D 'Mars'>"


@pytest.mark.parametrize("azimuth", [0, 70, 180, -120])
def test_a_label_faces_the_camera_wherever_it_looks_from(azimuth: float) -> None:
    label = scene3d.Label3D("Mars").translate(1, 0.5, -1)
    camera = _camera(azimuth)
    mesh, matrix = next(iter(collect(label, camera)))
    normal = matrix[:3, :3] @ np.array([0.0, 0.0, 1.0])
    toward = np.array(camera.position) - matrix[:3, 3]
    assert normal @ toward / np.linalg.norm(toward) > 0.9
    assert np.allclose(matrix[:3, 3], (1, 0.5, -1))
    still = scene3d.Label3D("Mars", face_camera=False)
    assert np.allclose(next(iter(collect(still, camera)))[1], np.eye(4))


def test_a_label_hides_behind_faces_unless_on_top() -> None:
    for on_top, shown in ((False, False), (True, True)):
        world = scene3d.World()
        world.add(scene3d.box(2, 2, 0.2, material=scene3d.Flat("#0000ff"))).translate(0, 0, 0.5)
        world.add(scene3d.Label3D("hi", color="#ff0000", on_top=on_top))
        view = scene3d.View3D(world, scene3d.PerspectiveCamera().orbit(distance=5), width=SIZE, height=SIZE)
        letters = _letters(view, "#ff0000")
        assert bool(letters) is shown
        if shown:
            assert letters[-1] == len(view.faces) - 1 and min(letters) > _letters(view, "#0000ff")[-1]
    sorted_view = scene3d.View3D(world, scene3d.PerspectiveCamera().orbit(distance=5), visibility="sort")
    assert _letters(sorted_view, "#ff0000")[-1] == len(sorted_view.faces) - 1


def test_a_label_in_front_paints_over_and_follows_the_theme() -> None:
    world = scene3d.World()
    world.add(scene3d.box(material=scene3d.Flat("#0000ff")))
    world.add(scene3d.Label3D("x", size=0.4)).translate(0, 0, 1)
    doc = svg.Document(SIZE, SIZE, color_scheme="dark")
    view = doc.add(scene3d.View3D(world, _camera(0), width=SIZE, height=SIZE))
    light = svg.themes.default.palette["foreground"].hex.lower()
    dark = svg.themes.default.dark.palette["foreground"].hex.lower()
    assert str(view.faces[-1].fill).lower() == light
    written = doc.to_string().lower()
    assert dark in written and f'fill="{light}"' not in written


def test_label_checks() -> None:
    with pytest.raises(ValueError, match="positive"):
        scene3d.Label3D("a", size=0)
    with pytest.raises(ValueError, match="draws nothing"):
        scene3d.Label3D(" ")


def test_labels_cut_curves_like_extruded_text() -> None:
    coarse = scene3d.Label3D("Os", size=1, segments=2)
    fine = scene3d.Label3D("Os", size=1, tolerance=0.0001)
    assert len(coarse.vertices) < len(scene3d.Label3D("Os", size=1).vertices) < len(fine.vertices)
    params = scene3d.View3D(fine, _camera(0)).to_params()
    assert params is not None
    reopened = scene3d.View3D.from_params(params).world
    assert isinstance(reopened, scene3d.Label3D) and reopened.curves == {"tolerance": 0.0001}
    with pytest.raises(ValueError, match="not both"):
        scene3d.Label3D("a", segments=4, tolerance=0.01)
