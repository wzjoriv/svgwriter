"""Cameras frame nodes with ``fit_to``, and ``View3D(fit=)`` frames before drawing."""

from __future__ import annotations

import numpy as np
import pytest

from svgwriter import scene3d
from svgwriter.library.scene3d.world import mesh_points


def _seen(camera: scene3d.Camera, world: scene3d.Node, aspect: float) -> np.ndarray:
    points = mesh_points(world, np.eye(4))
    assert points is not None
    inverse = np.linalg.inv(np.asarray(camera.world_matrix))
    eye = (inverse @ np.c_[points, np.ones(len(points))].T).T[:, :3]
    return camera.project(eye, aspect)


def _world() -> scene3d.World:
    world = scene3d.World()
    world.add(scene3d.box(4, 1, 1)).translate(3, 1, 0)
    world.add(scene3d.sphere(0.5)).translate(-1, 0, 2)
    return world


@pytest.mark.parametrize("camera", [
    lambda: scene3d.PerspectiveCamera(fov=40).orbit(azimuth=30, elevation=20, distance=50),
    lambda: scene3d.OrthographicCamera().orbit(azimuth=-60, elevation=35),
])
@pytest.mark.parametrize("aspect", [0.5, 1.0, 2.0])
def test_framed_nodes_fill_the_view_centered(camera: object, aspect: float) -> None:
    world, lens = _world(), camera()  # type: ignore[operator]
    lens.fit_to(world, aspect=aspect, margin=0.1)
    seen = _seen(lens, world, aspect)
    low, high = seen.min(axis=0), seen.max(axis=0)
    assert np.all(high <= 0.8 + 1e-6) and np.all(low >= -0.8 - 1e-6)
    assert max(high.max(), -low.min()) == pytest.approx(0.8, abs=0.01)
    assert np.allclose((low + high) / 2, 0, atol=1e-3)


def test_the_direction_stays() -> None:
    camera = scene3d.PerspectiveCamera().orbit(azimuth=45, elevation=30, distance=3)
    before = np.asarray(camera.t)[:3, :3].copy()
    camera.fit_to(_world())
    assert np.allclose(np.asarray(camera.t)[:3, :3], before)


def test_several_nodes_and_a_camera_in_a_group() -> None:
    world = _world()
    rig = world.add(scene3d.Group3D()).translate(5, 0, 0)
    camera = rig.add(scene3d.PerspectiveCamera())
    camera.fit_to(world.children[:2], aspect=1.5)
    seen = _seen(camera, world, 1.5)
    assert seen.min() >= -1 and seen.max() <= 1


def test_view_fit_frames_the_world_before_drawing() -> None:
    world = scene3d.World()
    world.add(scene3d.box())
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=80)
    view = scene3d.View3D(world, camera, width=200, height=100, fit=True)
    box = view.bbox
    assert box is not None
    assert box.width == pytest.approx(180, abs=0.5) or box.height == pytest.approx(90, abs=0.5)
    reopened = scene3d.View3D.from_params(view.to_params())  # type: ignore[arg-type]
    assert reopened.bbox == view.bbox


@pytest.mark.parametrize(("kwargs", "match"), [({"aspect": 0}, "aspect"), ({"margin": 0.5}, "margin")])
def test_bad_options_raise(kwargs: dict[str, float], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        scene3d.PerspectiveCamera().fit_to(scene3d.box(), **kwargs)


def test_nothing_to_frame_raises() -> None:
    with pytest.raises(ValueError, match="no visible mesh"):
        scene3d.PerspectiveCamera().fit_to(scene3d.Group3D())
