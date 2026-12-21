"""A 3D view's box: an unpainted background does not widen it, and the view places like any element."""

import pytest

from svgwriter import scene3d


def _camera() -> scene3d.PerspectiveCamera:
    return scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)


def test_unpainted_background_is_not_in_the_box() -> None:
    box = scene3d.View3D(scene3d.box(), _camera(), width=200, height=150).bbox
    assert box is not None
    assert box.width < 200 and box.height < 150


def test_painted_background_sets_the_box() -> None:
    box = scene3d.View3D(scene3d.box(), _camera(), width=200, height=150, background="white").bbox
    assert box is not None
    assert (box.width, box.height) == (200, 150)


def test_empty_view_keeps_its_size() -> None:
    box = scene3d.View3D(scene3d.World(), scene3d.PerspectiveCamera(), width=80, height=60).bbox
    assert box is not None
    assert (box.width, box.height) == (80, 60)


def test_view_places_like_any_element_and_names_place_for_move_to() -> None:
    view = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera().orbit(distance=4), width=100, height=80)
    view.place(10, 20, at="top_left")
    box = view.bbox
    assert box is not None and (box.x, box.y) == pytest.approx((10, 20))
    with pytest.raises(AttributeError, match=r"use place\(\.\.\.\)"):
        view.move_to(1, 2)  # type: ignore[attr-defined]
