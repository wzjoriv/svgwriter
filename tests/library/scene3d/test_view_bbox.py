"""An unpainted background does not widen a 3D view's box."""

from svgwriter import scene3d


def _view(**options: str) -> scene3d.View3D:
    camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)
    return scene3d.View3D(scene3d.box(), camera, width=200, height=150, **options)


def test_unpainted_background_is_not_in_the_box() -> None:
    box = _view().bbox
    assert box is not None
    assert box.width < 200 and box.height < 150


def test_painted_background_sets_the_box() -> None:
    box = _view(background="white").bbox
    assert box is not None
    assert (box.width, box.height) == (200, 150)


def test_empty_view_keeps_its_size() -> None:
    camera = scene3d.PerspectiveCamera()
    box = scene3d.View3D(scene3d.World(), camera, width=80, height=60).bbox
    assert box is not None
    assert (box.width, box.height) == (80, 60)
