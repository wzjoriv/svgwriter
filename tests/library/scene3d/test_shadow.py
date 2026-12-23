"""Shadows on a World's Ground: planar casts along the light, contact spots, softness and the theme."""

import numpy as np
import pytest

import svgwriter as svg
from svgwriter import scene3d
from svgwriter.library.scene3d._shadow import above_ground, shadow_outlines

SIZE = 200
UP = np.array([0.0, 1.0, 0.0])


def _world(**ground: object) -> scene3d.World:
    world = scene3d.World(ground=scene3d.Ground(**ground))  # type: ignore[arg-type]
    world.add(scene3d.plane(6, 6, name="floor", material=scene3d.Flat("#cccccc", double_sided=True)))
    world.add(scene3d.box(name="box", material=scene3d.Flat("#ff0000"))).translate(0, 0.5, 0)
    return world


def _camera(elevation: float = 35) -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera(fov=40).orbit(azimuth=30, elevation=elevation, distance=7)


def _area(outline: np.ndarray) -> float:
    x, y = outline[:, 0], outline[:, 1]
    return float(abs((x * np.roll(y, -1) - np.roll(x, -1) * y).sum()) / 2)


def test_ground_values() -> None:
    assert scene3d.Ground() == scene3d.Ground(0, shadow="planar", opacity=0.3, blur=2, color="shadow")
    assert scene3d.World(ground=-1).ground == scene3d.Ground(-1.0)
    assert scene3d.World().ground is None
    world = scene3d.World()
    world.ground = 2
    assert world.ground.y == 2.0  # type: ignore[union-attr]
    for bad, match in (({"shadow": "soft"}, "shadow"), ({"opacity": 2}, "opacity"), ({"blur": -1}, "blur")):
        with pytest.raises(ValueError, match=match):
            scene3d.Ground(**bad)  # type: ignore[arg-type]


def test_the_shadow_sits_between_the_floor_and_the_objects() -> None:
    view = scene3d.View3D(_world(), _camera(), width=SIZE, height=SIZE)
    shadow = view.shadow
    assert shadow is not None and shadow.opacity == 0.3 and shadow.filter is not None
    order = list(view.children)
    floor = [number for number, child in enumerate(order) if str(getattr(child, "fill", "")) == "#cccccc"]
    boxes = [number for number, child in enumerate(order) if str(getattr(child, "fill", "")) == "#ff0000"]
    where = order.index(shadow)
    assert max(floor) < where < min(boxes)
    assert shadow not in view.faces and len(view.faces) == len(floor) + len(boxes)
    assert scene3d.View3D(_world(shadow=None), _camera(), width=SIZE, height=SIZE).shadow is None
    assert scene3d.View3D(_world(), _camera(-30), width=SIZE, height=SIZE).shadow is None
    assert scene3d.View3D(_world(blur=0), _camera(), width=SIZE, height=SIZE).shadow.get("filter") is None  # type: ignore[union-attr]


def test_a_light_straight_above_casts_the_footprint() -> None:
    box = scene3d.box(2, 1, 2).translate(0, 3, 0)
    camera = scene3d.OrthographicCamera(height=12).orbit(elevation=90, distance=10)
    outlines, strengths = shadow_outlines(box, camera, SIZE, SIZE, scene3d.Ground(), UP)
    assert strengths == [1.0] and _area(outlines[0]) == pytest.approx((SIZE / 6) ** 2, rel=1e-6)
    slanted, _ = shadow_outlines(box, camera, SIZE, SIZE, scene3d.Ground(), np.array([0.6, 0.8, 0.0]))
    assert sum(_area(outline) for outline in slanted) > _area(outlines[0])
    assert shadow_outlines(box, camera, SIZE, SIZE, scene3d.Ground(), np.array([1.0, 0.0, 0.0])) == ([], [])
    assert shadow_outlines(box, camera, SIZE, SIZE, scene3d.Ground(5), UP) == ([], [])


def test_contact_shadows_are_a_spot_per_object_fading_with_height() -> None:
    world = scene3d.World()
    world.add(scene3d.box()).translate(-1.5, 0.5, 0)
    world.add(scene3d.box()).translate(1.5, 1.25, 0)
    world.add(scene3d.box()).translate(0, 5, 0)
    camera = _camera()
    outlines, strengths = shadow_outlines(world, camera, SIZE, SIZE, scene3d.Ground(shadow="contact"), UP)
    assert len(outlines) == 2 and strengths == [1.0, 0.25]
    view = scene3d.View3D(world, camera, width=SIZE, height=SIZE)
    assert view.shadow is None
    world.ground = scene3d.Ground(shadow="contact")
    shadow = scene3d.View3D(world, camera, width=SIZE, height=SIZE).shadow
    assert shadow is not None and [child.get("fill-opacity") for child in shadow] == [None, 0.25]


def test_the_shadow_follows_the_document_theme() -> None:
    doc = svg.Document(SIZE, SIZE, color_scheme="dark")
    doc.add(scene3d.View3D(_world(), _camera(), width=SIZE, height=SIZE))
    written = doc.to_string().lower()
    dark, light = (svg.Color(theme.palette["shadow"].rgb).hex.lower() for theme in (svg.themes.default.dark, svg.themes.default))
    assert dark != light and f'fill="{dark}"' in written and f'fill="{light}"' not in written


def test_above_ground() -> None:
    assert above_ground(scene3d.OrthographicCamera().orbit(elevation=10), 0)
    assert not above_ground(scene3d.OrthographicCamera().orbit(elevation=-10), 0)
