"""The figure shapes: cloud and seal around a center, ribbon and the flowchart boxes in a box."""

import numpy as np
import pytest

import vecscript as vs

CENTERED = ("cloud", "seal")
BOXED = ("ribbon", "page", "cylinder", "decision", "parallelogram")


@pytest.mark.parametrize("name", CENTERED + BOXED)
def test_listed_reachable_and_a_path_method(name: str) -> None:
    assert name in vs.registry.shape.list() and name in vs.paths.list()
    assert getattr(vs.paths, name) is vs.registry.shape.get(name)
    assert hasattr(vs.path(), name)


@pytest.mark.parametrize("name", CENTERED)
def test_centered_figures_fill_their_size_and_take_the_short_forms(name: str) -> None:
    figure = getattr(vs.paths, name)
    box = figure(50, 40, 60).bbox
    assert box.width == pytest.approx(60, abs=0.01)
    assert box.center.x == pytest.approx(50, abs=0.01) and box.center.y == pytest.approx(40, abs=0.01)
    assert str(figure((50, 40), 60).d) == str(figure(50, 40, 60).d)
    assert figure(60).bbox.center.x == pytest.approx(0, abs=0.01)
    assert sum(type(command).__name__ == "MoveTo" for command in figure([0, 100], 0, 40).d) == 2


@pytest.mark.parametrize("name", BOXED)
def test_boxed_figures_fill_their_box_and_take_the_box_role(name: str) -> None:
    figure = getattr(vs.paths, name)(10, 20, 80, 50)
    box = figure.bbox
    assert (box.x, box.y) == pytest.approx((10, 20), abs=0.01)
    assert (box.width, box.height) == pytest.approx((80, 50), abs=0.01)
    assert figure.classes == ["role-box"]


@pytest.mark.parametrize("name", CENTERED + BOXED)
def test_each_renders_and_reopens(name: str) -> None:
    doc = vs.Document(120, 80)
    entry = vs.registry.shape.get(name)
    doc.add(entry(60, 40, 70, fill="teal") if name in CENTERED else entry(20, 15, 80, 50, fill="teal"))
    pixels = doc.rasterize(background="white")
    assert (pixels[..., 0] < 0.3).sum() > 500
    reopened = vs.Document.from_string(doc.to_string())
    assert np.abs(reopened.rasterize(background="white") - pixels).max() < 0.02


def test_the_cylinder_lid_is_filled_and_its_rim_drawn() -> None:
    doc = vs.Document(100, 100)
    doc.add(vs.paths.cylinder(10, 10, 80, 80, fill="teal", stroke="black"))
    pixels = doc.rasterize(background="white")
    assert pixels[22, 50, 0] < 0.3 and pixels[22, 50, 1] > 0.3     # inside the lid, still teal
    assert sum(type(command).__name__ == "MoveTo" for command in vs.paths.cylinder(0, 0, 60, 80).d) == 2


def test_options_shape_the_figures() -> None:
    assert len(vs.paths.seal(40, bumps=8).d) == len(vs.paths.seal(40, bumps=16).d) - 8
    assert vs.paths.parallelogram(0, 0, 100, 20, slant=-10).points[0].tolist() == [0.0, 0.0]
    assert vs.paths.ribbon(0, 0, 100, 20, notch=5).points[2].tolist() == [95.0, 10.0]
    with pytest.raises(ValueError, match="bumps"):
        vs.paths.cloud(40, bumps=1)
