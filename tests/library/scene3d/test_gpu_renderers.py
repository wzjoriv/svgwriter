"""The optional renderers ("opengl" with moderngl, "open3d" with Open3D) against the numpy raster renderer.

Each skips when its library is not installed or, for OpenGL, when no context can be made (no graphics driver).
"""

from collections.abc import Callable
from typing import Any

import numpy as np
import pytest

from vecscript import scene3d

WIDTH, HEIGHT = 160, 120


def _available(name: str) -> None:
    package = {"opengl": "moderngl", "open3d": "open3d"}[name]
    pytest.importorskip(package)
    if name == "opengl":
        from vecscript.library.scene3d.renderers._opengl import _context

        try:
            _context()
        except RuntimeError as error:
            pytest.skip(str(error))


def _orbit(**options: Any) -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera().orbit(**{"azimuth": 30, "elevation": 25, "distance": 6, **options})


def _still_life() -> scene3d.World:
    world = scene3d.World(ground=0)
    world.add(scene3d.plane(4, 4))
    world.add(scene3d.box(material=scene3d.Lambert("tomato"))).translate(-0.7, 0.5, 0)
    world.add(scene3d.sphere()).translate(0.8, 0.5, 0.3)
    world.add(scene3d.box(0.5, 0.5, 0.5, material=scene3d.materials.glass())).translate(0, 1.4, 1)
    return world


def _crossing() -> scene3d.World:
    square = [[-1.0, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]]
    world = scene3d.World()
    world.add(scene3d.Mesh(square, [[0, 1, 2, 3]], material=scene3d.Flat("#ff0000", double_sided=True))).rotate_y(30)
    world.add(scene3d.Mesh(square, [[0, 1, 2, 3]], material=scene3d.Flat("#0000ff", double_sided=True))).rotate_y(-30)
    return world


SCENES: dict[str, tuple[Callable[[], scene3d.Node], Callable[[], scene3d.Camera]]] = {
    "still life": (_still_life, _orbit),
    "sphere": (lambda: scene3d.sphere(segments=48, rings=24), lambda: _orbit(distance=4)),
    "crossing": (_crossing, lambda: scene3d.OrthographicCamera(height=3).orbit(azimuth=0, elevation=0, distance=5)),
    "camera inside": (lambda: scene3d.box(4, 4, 4, material=scene3d.Lambert("white", double_sided=True)),
                      lambda: scene3d.PerspectiveCamera(position=(0, 0, 1.5), target=(0, 0, -1))),
}


@pytest.mark.parametrize("name", ["opengl", "open3d"])
@pytest.mark.parametrize("scene", list(SCENES))
def test_matches_the_raster_renderer(name: str, scene: str) -> None:
    _available(name)
    make, camera = SCENES[scene]
    expected = scene3d.View3D(make(), camera(), width=WIDTH, height=HEIGHT, renderer="raster")
    drawn = scene3d.View3D(make(), camera(), width=WIDTH, height=HEIGHT, renderer=name)
    assert drawn.renderer == name
    assert [child.tag for child in drawn] == [child.tag for child in expected]
    ours, theirs = drawn[0].to_array(alpha=True), expected[0].to_array(alpha=True)
    assert ours.shape == theirs.shape
    difference = np.abs(ours - theirs)
    assert difference.mean() * 255 < 0.5
    assert np.mean(difference.max(axis=-1) > 0.1) < 0.005


@pytest.mark.parametrize("name", ["opengl", "open3d"])
def test_registered_when_installed(name: str) -> None:
    _available(name)
    assert name in scene3d.renderers.list()
