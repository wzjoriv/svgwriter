"""3D lengths with units convert to world units (CSS pixels), relative ones and unit-bearing factors raise."""

import dataclasses
from typing import cast

import pytest

import svgwriter as svg
from svgwriter import scene3d
from svgwriter.types import AngleLike

INCH = 96.0


@pytest.mark.parametrize("make", [
    lambda: scene3d.OrthographicCamera(height="1in").height,
    lambda: scene3d.PerspectiveCamera(near="1in", far="2in").near,
    lambda: scene3d.PerspectiveCamera().orbit(distance="1in").position.z,
    lambda: scene3d.Label3D("A", size="1in").size,
    lambda: scene3d.Ground(blur="1in").blur,
    lambda: scene3d.Mesh([("1in", 0, 0), (0, 1, 0), (0, 0, 1)], [(0, 1, 2)]).vertices[0, 0],
    lambda: (scene3d.Point3D(0, 0, 0) + ("1in", 0, 0)).x,
    lambda: (scene3d.Point3D(0, 0, 0) - (svg.Length(-1, "in"), 0, 0)).x,
])
def test_lengths_with_units_convert(make) -> None:
    assert make() == pytest.approx(INCH)


@pytest.mark.parametrize("make", [
    lambda: scene3d.box().scale(svg.mm(2)),
    lambda: scene3d.box().scale(2, "1cm"),
    lambda: scene3d.Point3D(1, 1, 1) * svg.mm(2),
    lambda: scene3d.Point3D(1, 1, 1) / ("1cm", 1, 1),
])
def test_factors_with_units_raise(make) -> None:
    with pytest.raises(TypeError, match="plain number"):
        make()


@pytest.mark.parametrize("make", [
    lambda: scene3d.OrthographicCamera(height="10%"),
    lambda: scene3d.Label3D("A", size="2em"),
    lambda: scene3d.box().translate("1em"),
])
def test_relative_lengths_raise(make) -> None:
    with pytest.raises(ValueError, match="absolute unit"):
        make()


def test_angles_take_units() -> None:
    quarter = svg.Angle(0.25, "turn")
    camera = scene3d.PerspectiveCamera(fov=quarter).orbit(azimuth=quarter, distance=3)
    assert camera.fov == pytest.approx(90) and camera.position.x == pytest.approx(3)
    view = scene3d.View3D(scene3d.box(), camera, edges="crease", crease=svg.Angle(45, "deg"))
    assert view.edges is not None
    with pytest.raises(TypeError, match="angle"):
        scene3d.PerspectiveCamera(fov=cast("float", "wide"))


def test_ground_takes_lengths_and_keeps_numbers() -> None:
    ground = svg.scene3d.Ground(y="1cm", blur=svg.mm(1))
    assert isinstance(ground.y, float) and isinstance(ground.blur, float)
    assert ground == svg.scene3d.Ground(y=ground.y, blur=ground.blur)
    assert dataclasses.replace(ground, opacity=0.5).y == ground.y


def test_angle_strings_type_check_where_angles_go() -> None:
    turn: AngleLike = "0.25turn"
    assert (svg.px(2) @ turn).y == 2
    assert svg.Angle(10) + turn == svg.Angle(100)
