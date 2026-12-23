"""Silhouettes: what a drawing paints, merged, with outer edges clockwise so an offset grows it."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.ops import offset, silhouette


def _sticker() -> svg.Group:
    """Two overlapping discs with a stroked smile and a hole punched through the left one."""
    left = svg.circle(0, 0, 20, fill="orange") - svg.circle(0, 0, 6)
    smile = svg.path("M-10 30 Q0 40 10 30", fill="none", stroke="black", stroke_width=4, stroke_linecap="round")
    return svg.group(left, svg.circle(30, 0, 15, fill="teal"), smile)


def _covered(data: svg.PathData, points: list[tuple[float, float]]) -> list[bool]:
    return [svg.ops.contains(data, x, y) for x, y in points]


def test_fills_and_strokes_merge_into_what_is_painted() -> None:
    shape = silhouette(_sticker())
    box = shape.bbox
    assert (box.x, box.y, box.x + box.width) == pytest.approx((-20, -20, 45))
    assert box.y + box.height == pytest.approx(37.5, abs=0.5)
    assert _covered(shape, [(0, 0), (30, 0), (0, 35), (-30, 0)]) == [False, True, True, False]


def test_an_offset_grows_the_whole_silhouette_whatever_way_the_shapes_were_drawn() -> None:
    counter = svg.path("M0 -10 A10 10 0 0 0 0 10 A10 10 0 0 0 0 -10 Z")
    for item in (_sticker(), counter, svg.circle(0, 0, 10) | svg.circle(12, 0, 10)):
        shape = silhouette(item)
        grown, shrunk = offset(shape, 3), offset(shape, -3)
        assert grown.bbox.width == pytest.approx(shape.bbox.width + 6, abs=0.05)
        assert shrunk.bbox.width == pytest.approx(shape.bbox.width - 6, abs=0.05)


def test_holes_run_the_other_way_and_shrink_as_the_area_grows() -> None:
    ring = svg.circle(0, 0, 20, fill="none", stroke="black", stroke_width=10)
    shape = silhouette(ring)
    grown = offset(shape, 2)
    assert len(grown.subpaths()) == 2
    assert _covered(grown, [(0, 0), (0, 13.5), (0, 26.5)]) == [False, True, True]


def test_without_holes_only_the_outer_edges_stay() -> None:
    island = svg.group(svg.circle(0, 0, 20, fill="none", stroke="black", stroke_width=4),
                       svg.circle(0, 0, 5, fill="red"))
    assert len(silhouette(island).subpaths()) == 3
    solid = silhouette(island, holes=False)
    assert len(solid.subpaths()) == 1
    assert _covered(solid, [(0, 0), (0, 10)]) == [True, True]


def test_hidden_and_unpainted_shapes_and_group_transforms() -> None:
    group = svg.group(svg.rect(0, 0, 10, 10), svg.rect(100, 0, 10, 10, display="none"),
                      svg.rect(200, 0, 10, 10, visibility="hidden"), svg.rect(300, 0, 10, 10, fill="none"))
    assert silhouette(group).bbox.width == pytest.approx(10)
    assert silhouette(svg.group(group).translate(5, 0)).bbox.x == pytest.approx(5)
    assert len(silhouette(svg.group())) == 0


def test_path_data_and_the_element_method() -> None:
    assert str(silhouette("M0 0 V10 H10 V0 Z")) == "M0 0 L10 0 L10 10 L0 10 Z"
    face = svg.circle(0, 0, 10, fill="gold", stroke="black", stroke_width=2)
    path = face.silhouette()
    assert path.get("fill") == "gold" and path.get("stroke") is None
    assert path.bbox.width == pytest.approx(22)
    cut = face.silhouette(holes=False).offset(4, join="round")
    assert cut.bbox.width == pytest.approx(30, abs=0.05)


def test_text_paints_its_glyphs() -> None:
    word = svg.text("O", x=0, y=50, font_size=60, font_family="DejaVu Sans")
    shape, solid = silhouette(word), silhouette(word, holes=False)
    middle = word.bbox.center
    assert not svg.ops.contains(shape, middle.x, middle.y)
    assert svg.ops.contains(solid, middle.x, middle.y)
    assert np.isclose(solid.bbox.width, shape.bbox.width)


def test_a_path_takes_the_outline_of_a_shape() -> None:
    merged = svg.circle(0, 0, 10) | svg.circle(10, 0, 10)
    copy = svg.path(merged, fill="gold")
    assert copy.bbox == merged.bbox and copy.get("fill") == "gold"
    assert str(svg.PathData(svg.rect(0, 0, 2, 2))) == "M0 0 H2 V2 H0 Z"
