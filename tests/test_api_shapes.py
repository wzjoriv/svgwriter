"""Public names follow the API policy: properties for cheap values, keyword-only options, one public path."""

from __future__ import annotations

import inspect

import numpy as np
import pytest

import svgwriter as svg
import svgwriter.model.theme
from svgwriter.model.pathdata import PathData


def test_catalog_modules_are_exported() -> None:
    for name in ("paths", "units", "sizes", "themes", "types"):
        assert name in svg.__all__ and getattr(svg, name) is not None


@pytest.mark.parametrize(("owner", "name"), [
    (svg, "page_size"), (svg, "size"), (svg, "Child"), (svg, "FilterInput"), (svg, "resolve_input"),
    (svg.ops, "Typeface"), (svg.ops, "resolve_operator"), (svg.video, "resolve_renderer"),
    (svgwriter.model.theme, "themes"), (svg.Text, "run_style"), (svg.Text, "visible_bbox"),
    (svg.Document, "content_bounds"), (svg.video.Scene, "render"), (svg.Matrix, "apply"), (svg.Matrix, "apply_points"),
    (svg.Transform, "apply"), (PathData, "normalized"), (svg.Circle, "bbox_exact"),
])
def test_old_names_are_gone(owner: object, name: str) -> None:
    assert not hasattr(owner, name)


def test_root_is_a_property() -> None:
    dot = svg.circle(0, 0, 1)
    group = svg.group(dot)
    assert dot.root is group and group.root is group
    assert isinstance(inspect.getattr_static(svg.Element, "root"), property)


@pytest.mark.parametrize("name", ["bbox", "local_bbox", "visual_bbox", "exact_bbox"])
def test_boxes_are_properties(name: str) -> None:
    assert isinstance(inspect.getattr_static(svg.Circle, name), property)
    assert svg.circle(5, 5, 5).exact_bbox == svg.BBox(0, 0, 10, 10)


def test_nodes_is_a_property_on_both() -> None:
    data = PathData("M0 0 h10")
    assert data.nodes.tolist() == [[0, 0], [10, 0]]
    assert svg.Path(data).nodes.tolist() == data.nodes.tolist()
    assert isinstance(inspect.getattr_static(PathData, "nodes"), property)


def test_normalize_returns_new_data() -> None:
    data = PathData("M0 0 h10 v5")
    assert str(data.normalize()) == "M0 0 L10 0 L10 5" and str(data) == "M0 0 h10 v5"


def test_local_visible_bbox() -> None:
    line = svg.Document(200, 40).text("Hello world", x=0, y=30)
    layer = line[6:11].isolate()
    assert layer._local_visible_bbox.x > line.local_bbox.x


def test_content_bbox() -> None:
    doc = svg.Document()
    doc.rect(10, 10, 20, 20)
    assert doc.content_bbox(padding=2) == svg.BBox(8, 8, 24, 24)


def test_scene_still_as_png() -> None:
    assert svg.video.Scene(svg.Document(4, 4)).snapshot(0.0).export("png")[:4] == b"\x89PNG"


@pytest.mark.parametrize(("call", "message"), [
    (lambda: svg.rect(0, 0, 1, 1).clone(True), "positional"),
    (lambda: svg.rect(0, 0, 1, 1).copy(True), "positional"),
    (lambda: svg.group().sort("y", True), "positional"),
    (lambda: svg.Document().sort("y", True), "positional"),
    (lambda: svg.Document().fit_to_content(2), "positional"),
    (lambda: svg.Document().content_bbox(2), "positional"),
    (lambda: svg.Color.from_string("red").mix("blue", 0.5, "oklch"), "positional"),
    (lambda: svg.rect(0, 0, 4, 4).round_corners(1, [0]), "positional"),
    (lambda: svg.ops.round_corners("M0 0 H10 V10", 1, [0]), "positional"),
    (lambda: svg.Matrix().isclose(svg.Matrix(), 1e-3), "positional"),
    (lambda: list(svg.video.frames(svg.Document(2, 2), 2, 1, "raster")), "positional"),
    (lambda: svg.Document(2, 2).to_video(2), "positional"),
    (lambda: svg.video.Footage.from_array([[[0]]], 2), "positional"),
    (lambda: svg.Matrix.rotate(90, 5, 5), "positional"),
    (lambda: svg.Transform.rotate(90, 5, 5), "positional"),
])
def test_options_are_keyword_only(call, message: str) -> None:
    with pytest.raises(TypeError, match=message):
        call()


def test_keyword_forms_work() -> None:
    assert svg.rect(0, 0, 1, 1).clone(linked=True).tag == "use"
    assert svg.Color.from_string("red").mix("blue", 0.5, space="oklch").hex
    assert len(svg.rect(0, 0, 4, 4).round_corners(1, where=[0]).corners()) == 3
    assert svg.Matrix().isclose(svg.Matrix.translate(1e-4), tolerance=1e-3)
    assert [frame.index for frame in svg.video.frames(svg.Document(2, 2), fps=2, duration=1, renderer="raster")] == [0, 1]


def test_rotate_about_a_point() -> None:
    assert svg.Matrix.rotate(90, about=(5, 5)).map(10, 5) == pytest.approx((5, 10))
    assert svg.Matrix.rotate(90, about=svg.Point(5, 5)).isclose(svg.Matrix.rotate(90, about=(5, 5)))
    assert str(svg.Transform.rotate(45, about=(5, 5))) == "rotate(45 5 5)"
    assert str(svg.Transform().rotate(45)) == "rotate(45)"


@pytest.mark.parametrize("transform", [svg.Matrix.translate(1, 2), svg.Transform().translate(1, 2)])
def test_map_takes_every_point_form(transform: svg.Matrix | svg.Transform) -> None:
    assert transform.map(1, 1) == svg.Point(2, 3)
    assert transform.map((1, 1)) == svg.Point(2, 3) == transform.map(svg.Point(1, 1))
    assert transform.map(np.array([1, 1])) == svg.Point(2, 3)
    np.testing.assert_allclose(transform.map([[0, 0], [1, 1]]), [[1, 2], [2, 3]])
    with pytest.raises(ValueError, match="last axis of length 2"):
        transform.map(np.zeros((2, 3)))


def test_sizes_catalog() -> None:
    page = svg.sizes.get("a4-landscape")
    assert isinstance(page, svg.PageSize) and (page.width, page.height) == (297.0, 210.0)
    assert svg.sizes.a4 == svg.registry.size.get("a4") and "a4" in svg.sizes.list()


def test_sweep_takes_duration() -> None:
    sweep = svg.sweep(lambda width: svg.rect(0, 0, width, 4), width=(1, 9), duration=1, fps=2)
    assert sweep.duration == 1
