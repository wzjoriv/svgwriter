"""Public names follow the API policy: properties for cheap values, keyword-only options, one public path."""

from __future__ import annotations

import inspect

import numpy as np
import pytest

import vecscript as vs
import vecscript.model.theme
from vecscript.model.pathdata import PathData


def test_catalog_modules_are_exported() -> None:
    for name in ("paths", "units", "sizes", "themes", "types"):
        assert name in vs.__all__ and getattr(vs, name) is not None


@pytest.mark.parametrize(("owner", "name"), [
    (vs, "page_size"), (vs, "size"), (vs, "Child"), (vs, "FilterInput"), (vs, "resolve_input"),
    (vs.ops, "Typeface"), (vs.ops, "resolve_operator"), (vs.video, "resolve_renderer"),
    (vecscript.model.theme, "themes"), (vs.Text, "run_style"), (vs.Text, "visible_bbox"),
    (vs.Document, "content_bounds"), (vs.video.Scene, "render"), (vs.Matrix, "apply"), (vs.Matrix, "apply_points"),
    (vs.Transform, "apply"), (PathData, "normalized"), (vs.Circle, "bbox_exact"),
])
def test_old_names_are_gone(owner: object, name: str) -> None:
    assert not hasattr(owner, name)


def test_root_is_a_property() -> None:
    dot = vs.circle(0, 0, 1)
    group = vs.group(dot)
    assert dot.root is group and group.root is group
    assert isinstance(inspect.getattr_static(vs.Element, "root"), property)


@pytest.mark.parametrize("name", ["bbox", "local_bbox", "visual_bbox", "exact_bbox"])
def test_boxes_are_properties(name: str) -> None:
    assert isinstance(inspect.getattr_static(vs.Circle, name), property)
    assert vs.circle(5, 5, 5).exact_bbox == vs.BBox(0, 0, 10, 10)


def test_nodes_is_a_property_on_both() -> None:
    data = PathData("M0 0 h10")
    assert data.nodes.tolist() == [[0, 0], [10, 0]]
    assert vs.Path(data).nodes.tolist() == data.nodes.tolist()
    assert isinstance(inspect.getattr_static(PathData, "nodes"), property)


def test_normalize_returns_new_data() -> None:
    data = PathData("M0 0 h10 v5")
    assert str(data.normalize()) == "M0 0 L10 0 L10 5" and str(data) == "M0 0 h10 v5"


def test_local_visible_bbox() -> None:
    line = vs.Document(200, 40).text("Hello world", x=0, y=30)
    layer = line[6:11].isolate()
    assert layer._local_visible_bbox.x > line.local_bbox.x


def test_content_bbox() -> None:
    doc = vs.Document()
    doc.rect(10, 10, 20, 20)
    assert doc.content_bbox(padding=2) == vs.BBox(8, 8, 24, 24)


def test_scene_still_as_png() -> None:
    assert vs.video.Scene(vs.Document(4, 4)).snapshot(0.0).export("png")[:4] == b"\x89PNG"


@pytest.mark.parametrize(("call", "message"), [
    (lambda: vs.rect(0, 0, 1, 1).clone(True), "positional"),
    (lambda: vs.rect(0, 0, 1, 1).copy(True), "positional"),
    (lambda: vs.group().sort("y", True), "positional"),
    (lambda: vs.Document().sort("y", True), "positional"),
    (lambda: vs.Document().fit_to_content(2), "positional"),
    (lambda: vs.Document().content_bbox(2), "positional"),
    (lambda: vs.Color.from_string("red").mix("blue", 0.5, "oklch"), "positional"),
    (lambda: vs.rect(0, 0, 4, 4).round_corners(1, [0]), "positional"),
    (lambda: vs.ops.round_corners("M0 0 H10 V10", 1, [0]), "positional"),
    (lambda: vs.Matrix().isclose(vs.Matrix(), 1e-3), "positional"),
    (lambda: list(vs.video.frames(vs.Document(2, 2), 2, 1, "raster")), "positional"),
    (lambda: vs.Document(2, 2).to_video(2), "positional"),
    (lambda: vs.video.Footage.from_array([[[0]]], 2), "positional"),
    (lambda: vs.Matrix.rotate(90, 5, 5), "positional"),
    (lambda: vs.Transform.rotate(90, 5, 5), "positional"),
])
def test_options_are_keyword_only(call, message: str) -> None:
    with pytest.raises(TypeError, match=message):
        call()


def test_keyword_forms_work() -> None:
    assert vs.rect(0, 0, 1, 1).clone(linked=True).tag == "use"
    assert vs.Color.from_string("red").mix("blue", 0.5, space="oklch").hex
    assert len(vs.rect(0, 0, 4, 4).round_corners(1, where=[0]).corners()) == 3
    assert vs.Matrix().isclose(vs.Matrix.translate(1e-4), tolerance=1e-3)
    assert [frame.index for frame in vs.video.frames(vs.Document(2, 2), fps=2, duration=1, renderer="raster")] == [0, 1]


def test_rotate_about_a_point() -> None:
    assert vs.Matrix.rotate(90, about=(5, 5)).map(10, 5) == pytest.approx((5, 10))
    assert vs.Matrix.rotate(90, about=vs.Point(5, 5)).isclose(vs.Matrix.rotate(90, about=(5, 5)))
    assert str(vs.Transform.rotate(45, about=(5, 5))) == "rotate(45 5 5)"
    assert str(vs.Transform().rotate(45)) == "rotate(45)"


@pytest.mark.parametrize("transform", [vs.Matrix.translate(1, 2), vs.Transform().translate(1, 2)])
def test_map_takes_every_point_form(transform: vs.Matrix | vs.Transform) -> None:
    assert transform.map(1, 1) == vs.Point(2, 3)
    assert transform.map((1, 1)) == vs.Point(2, 3) == transform.map(vs.Point(1, 1))
    assert transform.map(np.array([1, 1])) == vs.Point(2, 3)
    np.testing.assert_allclose(transform.map([[0, 0], [1, 1]]), [[1, 2], [2, 3]])
    with pytest.raises(ValueError, match="last axis of length 2"):
        transform.map(np.zeros((2, 3)))


def test_sizes_catalog() -> None:
    page = vs.sizes.get("a4-landscape")
    assert isinstance(page, vs.PageSize) and (page.width, page.height) == (297.0, 210.0)
    assert vs.sizes.a4 == vs.registry.size.get("a4") and "a4" in vs.sizes.list()


def test_sweep_takes_duration() -> None:
    sweep = vs.sweep(lambda width: vs.rect(0, 0, width, 4), width=(1, 9), duration=1, fps=2)
    assert sweep.duration == 1
