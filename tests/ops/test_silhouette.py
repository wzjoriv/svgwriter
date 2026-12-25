"""Silhouettes: what a drawing paints, merged, with outer edges clockwise so an offset grows it."""

from __future__ import annotations

import numpy as np
import pytest

import vecscript as vs
from vecscript.ops import offset, silhouette


def _box(item: vs.PathData | vs.Element) -> vs.BBox:
    found = item.bbox
    assert not found.empty
    return found


def _sticker() -> vs.Group:
    """Two overlapping discs with a stroked smile and a hole punched through the left one."""
    left = vs.circle(0, 0, 20, fill="orange") - vs.circle(0, 0, 6)
    smile = vs.path("M-10 30 Q0 40 10 30", fill="none", stroke="black", stroke_width=4, stroke_linecap="round")
    return vs.group(left, vs.circle(30, 0, 15, fill="teal"), smile)


def _covered(data: vs.PathData, points: list[tuple[float, float]]) -> list[bool]:
    return [vs.ops.contains(data, x, y) for x, y in points]


def test_fills_and_strokes_merge_into_what_is_painted() -> None:
    shape = silhouette(_sticker())
    box = _box(shape)
    assert (box.x, box.y, box.x + box.width) == pytest.approx((-20, -20, 45))
    assert box.y + box.height == pytest.approx(37.5, abs=0.5)
    assert _covered(shape, [(0, 0), (30, 0), (0, 35), (-30, 0)]) == [False, True, True, False]


def test_an_offset_grows_the_whole_silhouette_whatever_way_the_shapes_were_drawn() -> None:
    counter = vs.path("M0 -10 A10 10 0 0 0 0 10 A10 10 0 0 0 0 -10 Z")
    for item in (_sticker(), counter, vs.circle(0, 0, 10) | vs.circle(12, 0, 10)):
        shape = silhouette(item)
        grown, shrunk = offset(shape, 3), offset(shape, -3)
        assert _box(grown).width == pytest.approx(_box(shape).width + 6, abs=0.05)
        assert _box(shrunk).width == pytest.approx(_box(shape).width - 6, abs=0.05)


def test_holes_run_the_other_way_and_shrink_as_the_area_grows() -> None:
    ring = vs.circle(0, 0, 20, fill="none", stroke="black", stroke_width=10)
    shape = silhouette(ring)
    grown = offset(shape, 2)
    assert len(grown.subpaths()) == 2
    assert _covered(grown, [(0, 0), (0, 13.5), (0, 26.5)]) == [False, True, True]


def test_without_holes_only_the_outer_edges_stay() -> None:
    island = vs.group(vs.circle(0, 0, 20, fill="none", stroke="black", stroke_width=4),
                       vs.circle(0, 0, 5, fill="red"))
    assert len(silhouette(island).subpaths()) == 3
    solid = silhouette(island, holes=False)
    assert len(solid.subpaths()) == 1
    assert _covered(solid, [(0, 0), (0, 10)]) == [True, True]


def test_hidden_and_unpainted_shapes_and_group_transforms() -> None:
    group = vs.group(vs.rect(0, 0, 10, 10), vs.rect(100, 0, 10, 10, display="none"),
                      vs.rect(200, 0, 10, 10, visibility="hidden"), vs.rect(300, 0, 10, 10, fill="none"))
    assert _box(silhouette(group)).width == pytest.approx(10)
    assert _box(silhouette(vs.group(group).translate(5, 0))).x == pytest.approx(5)
    assert len(silhouette(vs.group())) == 0


def test_path_data_and_the_element_method() -> None:
    assert str(silhouette("M0 0 V10 H10 V0 Z")) == "M0 0 L10 0 L10 10 L0 10 Z"
    face = vs.circle(0, 0, 10, fill="gold", stroke="black", stroke_width=2)
    path = face.silhouette()
    assert path.get("fill") == "gold" and path.get("stroke") is None
    assert _box(path).width == pytest.approx(22)
    cut = face.silhouette(holes=False).offset(4, join="round")
    assert _box(cut).width == pytest.approx(30, abs=0.05)


def test_text_paints_its_glyphs() -> None:
    word = vs.text("O", x=0, y=50, font_size=60, font_family="DejaVu Sans")
    shape, solid = silhouette(word), silhouette(word, holes=False)
    middle = _box(word).center
    assert not vs.ops.contains(shape, middle.x, middle.y)
    assert vs.ops.contains(solid, middle.x, middle.y)
    assert np.isclose(_box(solid).width, _box(shape).width)


def test_a_path_takes_the_outline_of_a_shape() -> None:
    merged = vs.circle(0, 0, 10) | vs.circle(10, 0, 10)
    copy = vs.path(merged, fill="gold")
    assert copy.bbox == merged.bbox and copy.get("fill") == "gold"
    assert str(vs.PathData(vs.rect(0, 0, 2, 2))) == "M0 0 H2 V2 H0 Z"


def test_pieces_that_share_an_edge_are_not_holes_of_each_other() -> None:
    steam = vs.group(*(vs.path(f"M{x} -30 q-6 -8 0 -14 q6 -6 0 -14", fill="none", stroke="black", stroke_width=4,
                                 stroke_linecap="round") for x in (-12, 0, 12)))
    cup = vs.group(steam, vs.circle(34, 8, 13, fill="none", stroke="black", stroke_width=8),
                    vs.path("M-34 -22 H34 L28 40 Q27 46 20 46 H-20 Q-27 46 -28 40 Z"),
                    vs.path("M-31.5 0 H31.5 L30 22 H-30 Z"), vs.ellipse(0, -22, 34, 6))
    outer = silhouette(cup, holes=False)
    assert _box(outer).width == pytest.approx(85, abs=0.01)
    grown = vs.path(offset(outer, 5, join="round"))
    assert len(grown.d.subpaths()) == 1 and grown.contains(54, 8) and grown.contains(34, 8)


def test_the_silhouette_of_lines_alone_is_their_strokes_and_says_nothing() -> None:
    import warnings

    strokes = vs.group(vs.group(*(vs.path(f"M0 {y} L10 {y}", fill="none", stroke="black", stroke_width=2)
                                    for y in (0, 4))))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert strokes.silhouette().bbox == (0, -1, 10, 6)
