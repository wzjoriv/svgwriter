"""Several shapes in one path: shape methods of ``vs.path()``, broadcasting and ``shape + shape``."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

import vecscript as vs

SCALAR_CALLS = {
    "star": ((0, 0, 10), {}),
    "gear": ((0, 0, 20), {"teeth": 8}),
    "arrow": ((0, 0, 10, 5), {}),
    "regular_polygon": ((0, 0, 10, 5), {"corner_radius": 1}),
    "heart": ((0, 0, 10), {}),
    "callout": ((0, 0, 100, 40), {"tail": (20, 70)}),
    "cross": ((0, 0, 9), {}),
    "grid": ((0, 0, 10, 10), {"rows": 2, "columns": 3}),
    "spiral": ((0, 0), {"turns": 2, "start_radius": 1, "end_radius": 9}),
    "wave": ((0, 0, 40), {"amplitude": 5, "wavelength": 20}),
}


def subpaths(path: vs.Path) -> list[str]:
    return [str(part) for part in path.d.subpaths()]


class TestShapeMethods:
    def test_chain_draws_one_path_with_a_subpath_per_shape(self) -> None:
        p = vs.path(fill="gold").star(0, 0, 10).circle(30, 0, 3).heart(60, 0, 10)
        assert p.tag == "path" and p.get("fill") == "gold"
        assert subpaths(p) == [
            str(vs.paths.star(0, 0, 10).to_path().d),
            str(vs.circle(30, 0, 3).to_path().d),
            str(vs.paths.heart(60, 0, 10).d),
        ]

    def test_primitives_match_the_element_outlines(self) -> None:
        p = (vs.path().circle(5, 5, 5).ellipse(0, 0, 4, 2).rect(0, 0, 4, 3, rx=1).line(0, 0, 3, 4)
             .polygon([(0, 0), (4, 0), (2, 3)]).polyline([(0, 0), (1, 1), (2, 0)]))
        expected = [vs.circle(5, 5, 5), vs.ellipse(0, 0, 4, 2), vs.rect(0, 0, 4, 3, rx=1), vs.line(0, 0, 3, 4),
                    vs.polygon([(0, 0), (4, 0), (2, 3)]), vs.polyline([(0, 0), (1, 1), (2, 0)])]
        assert subpaths(p) == [str(element.outline()) for element in expected]

    @pytest.mark.parametrize("name", sorted(SCALAR_CALLS))
    def test_every_library_shape_is_a_method(self, name: str) -> None:
        args, kwargs = SCALAR_CALLS[name]
        drawn = getattr(vs.path(), name)(*args, **kwargs)
        assert str(drawn.d) == str(getattr(vs.paths, name)(*args, **kwargs).outline())

    def test_appends_after_drawn_commands(self) -> None:
        p = vs.path().move_to(0, 0).line_to(5, 0).rect(10, 0, 2, 2)
        assert str(p.d) == "M0 0 L5 0 M10 0 H12 V2 H10 Z"

    def test_styling_keywords_are_rejected(self) -> None:
        with pytest.raises(TypeError, match="fill"):
            vs.path().star(0, 0, 10, fill="red")  # type: ignore[call-arg]

    def test_registered_shapes_become_methods(self) -> None:
        @vs.registry.shape
        def kite(cx: float, cy: float, r: float, **kwargs: Any) -> vs.Polygon:
            return vs.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + 2 * r), (cx - r, cy)], **kwargs)

        try:
            assert str(vs.path().kite(0, 0, 1).d) == "M0 -1 L1 0 L0 2 L-1 0 Z"
            assert len(vs.path().kite([0, 5, 10], 0, 1).d.subpaths()) == 3
            with pytest.raises(TypeError, match="geometry only, not stroke="):
                vs.path().kite(0, 0, 1, stroke="red")
        finally:
            vs.registry.shape.unregister("kite")
        with pytest.raises(AttributeError):
            _ = vs.path().kite

    def test_attributes_still_read_before_registered_shapes(self) -> None:
        assert str(vs.path(fill="red").fill) == "red"
        with pytest.raises(AttributeError):
            _ = vs.path().no_such_shape

    def test_polygon_takes_several_point_sets(self) -> None:
        stacked = np.array([[(0, 0), (1, 0), (0, 1)], [(5, 5), (6, 5), (5, 6)]])
        assert subpaths(vs.path().polygon(stacked)) == ["M0 0 L1 0 L0 1 Z", "M5 5 L6 5 L5 6 Z"]
        ragged = [[(0, 0), (1, 0), (0, 1)], [(5, 5), (6, 5), (5, 6), (4, 4)]]
        assert subpaths(vs.path().polyline(ragged)) == ["M0 0 L1 0 L0 1", "M5 5 L6 5 L5 6 L4 4"]

    def test_document_path_chains(self) -> None:
        doc = vs.Document(100, 20)
        doc.path(fill="teal").circle([10, 30, 50], 10, 5)
        assert doc.to_string().count("<path") == 1


class TestBroadcast:
    @pytest.mark.parametrize("name", sorted(SCALAR_CALLS))
    def test_scalar_calls_are_unchanged(self, name: str) -> None:
        args, kwargs = SCALAR_CALLS[name]
        function = getattr(vs.paths, name)
        result = function(*args, **kwargs)
        assert str(result) == str(function.__wrapped__(*args, **kwargs))
        assert np.ndim(args[0]) == 0

    @pytest.mark.parametrize("name", sorted(SCALAR_CALLS))
    def test_an_array_gives_one_path_with_a_subpath_per_item(self, name: str) -> None:
        args, kwargs = SCALAR_CALLS[name]
        xs = [0, 100, 200]
        joined = getattr(vs.paths, name)(xs, *args[1:], **kwargs)
        assert joined.tag == "path"
        singles = [getattr(vs.paths, name)(x, *args[1:], **kwargs) for x in xs]
        assert str(joined.d) == " ".join(str(single.outline()) for single in singles)

    def test_arrays_broadcast_against_each_other(self) -> None:
        grid = vs.paths.dot(np.arange(3)[:, None] * 10, np.arange(4) * 10, 1)
        assert len(grid.d.subpaths()) == 12
        centers = [part.bbox.x + 1 for part in grid.d.subpaths()]
        assert centers[:4] == pytest.approx([0, 0, 0, 0]) and centers[4] == pytest.approx(10)

    def test_keyword_and_integer_arguments_broadcast(self) -> None:
        stars = vs.paths.star(0, 0, 10, tips=[4, 5, 6])
        assert [len(part) for part in stars.d.subpaths()] == [9, 11, 13]
        polygons = vs.path().regular_polygon(0, 0, 10, [3, 4, 5])
        assert [len(part) for part in polygons.d.subpaths()] == [4, 5, 6]

    def test_a_single_item_array_still_gives_a_path(self) -> None:
        assert vs.paths.cross([0], 0, 9).tag == "path"
        assert vs.paths.cross(np.float64(0), 0, 9).tag == "polygon"

    def test_attributes_and_role_come_from_the_shape(self) -> None:
        arrows = vs.paths.arrow(0, 0, [10, 20], 0, stroke="red")
        assert arrows.get("fill") == "none" and "role-arrow-line" in str(arrows)
        assert arrows.style["stroke"] == "red"
        dashed = vs.paths.dashed_line(0, [0, 5], 10, [0, 5])
        assert dashed.get("stroke-dasharray") == (4, 2) and dashed.tag == "path"

    def test_themed_presets_broadcast(self) -> None:
        assert len(vs.paths.dot([0, 5, 10], 0).d.subpaths()) == 3

    def test_point_arguments_do_not_broadcast(self) -> None:
        bubbles = vs.paths.callout([0, 200], 0, 100, 40, tail=(20, 70))
        assert len(bubbles.d.subpaths()) == 2

    def test_shapes_that_do_not_broadcast_raise(self) -> None:
        with pytest.raises(ValueError, match="do not broadcast"):
            vs.paths.star([0, 1, 2], [0, 1], 5)
        with pytest.raises(ValueError, match="parametric"):
            vs.paths.star([0, 10], 0, 5, parametric=True)

    def test_empty_arrays_give_an_empty_path(self) -> None:
        empty = vs.paths.star([], 0, 5)
        assert empty.tag == "path" and len(empty.d) == 0

    def test_builder_methods_broadcast(self) -> None:
        assert len(vs.path().circle([0, 10, 20], 0, 2).d.subpaths()) == 3
        rows = vs.path().rect(np.arange(3)[:, None] * 12, np.arange(2) * 12, 10, 10)
        assert len(rows.d.subpaths()) == 6
        assert len(vs.path().line(0, [0, 5], 10, [0, 5]).d.subpaths()) == 2


class TestJoin:
    def test_two_shapes_join_into_a_path(self) -> None:
        joined = vs.rect(0, 0, 4, 4, fill="red") + vs.circle(10, 2, 2)
        assert joined.tag == "path" and joined.get("fill") == "red"
        assert str(joined.d) == "M0 0 H4 V4 H0 Z M12 2 A2 2 0 0 1 8 2 A2 2 0 0 1 12 2 Z"

    @pytest.mark.parametrize("right", [
        vs.polygon([(0, 0), (1, 0), (0, 1)]), vs.line(0, 0, 1, 1), vs.ellipse(0, 0, 2, 1),
        vs.polyline([(0, 0), (1, 1)]), vs.path("M0 0 H1"), vs.rect(0, 0, 1, 1), vs.circle(0, 0, 1),
    ], ids=lambda element: element.tag)
    def test_any_pair_of_shapes_joins(self, right: vs.elements.Shape) -> None:
        for left in (vs.circle(5, 5, 1), vs.path("M9 9 H10"), vs.polygon([(0, 0), (2, 0), (0, 2)])):
            joined = left + right
            assert joined.tag == "path"
            assert str(joined.d) == f"{left.outline()} {right.outline()}"

    def test_transforms_are_kept_as_drawn(self) -> None:
        joined = vs.circle(0, 0, 1).translate(10, 0) + vs.rect(0, 0, 1, 1).translate(0, 5)
        assert joined.get("transform") is None
        assert str(joined.d) == "M11 0 A1 1 0 0 1 9 0 A1 1 0 0 1 11 0 Z M0 5 L1 5 L1 6 L0 6 Z"
        moved = vs.path("M0 0 H1").translate(5, 0) + vs.path("M0 0 H1")
        assert moved.bbox.x == pytest.approx(0) and moved.bbox.width == pytest.approx(6)

    def test_path_plus_path_without_transforms_is_unchanged(self) -> None:
        a = vs.Path("M0 0 H10", stroke="red")
        assert str(a + vs.Path("M0 5 H10")) == '<path d="M0 0 H10 M0 5 H10" stroke="red"/>'

    def test_offsets_still_move_and_other_elements_still_group(self) -> None:
        moved = vs.circle(0, 0, 1) + (3, 4)
        assert moved.tag == "circle" and moved.position == (3, 4)
        assert (vs.circle(0, 0, 1) + vs.text("a")).tag == "g"
        assert (vs.circle(0, 0, 1) + vs.group()).tag == "g"

    def test_in_place_join_replaces_the_shape_in_its_parent(self) -> None:
        doc = vs.Document(10, 10)
        c = doc.circle(0, 0, 1)
        c += vs.rect(0, 0, 1, 1)
        assert c.tag == "path" and [child.tag for child in doc] == ["path"]
        p = vs.path("M0 0 H1")
        same = p
        p += vs.circle(0, 0, 1)
        assert p is same and len(p.d.subpaths()) == 2
