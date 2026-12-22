"""path[i], path[a:b] and len(path): live node handles, handles in and out, slices, and the errors."""

from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter.model.elements.shapes import PathNode


class TestReading:
    def test_nodes_are_command_ends_without_close(self) -> None:
        p = svg.path("M0 0 h10 v10 Z M20 0 L30 0")
        assert len(p) == 5
        assert [tuple(node.point) for node in p] == [(0, 0), (10, 0), (10, 10), (20, 0), (30, 0)]
        assert isinstance(p[0], PathNode) and p[-1].point == (30, 0) and p[-5].index == 0

    def test_handles_of_curves_lines_and_arcs(self) -> None:
        p = svg.path("M0 0 C0 10 20 10 20 0 S40 -10 40 0 Q50 10 60 0 T80 0 A5 5 0 0 1 90 0 L100 0")
        assert p[0].handle_in is None and p[0].handle_out == (0, 10)
        assert p[1].handle_in == (20, 10) and p[1].handle_out == (20, -10)
        assert p[2].handle_in == (40, -10) and p[2].handle_out == (50, 10)
        assert p[3].handle_in == (50, 10) and p[3].handle_out == (70, -10)
        assert p[4].handle_in == (70, -10) and p[4].handle_out is None
        assert p[5].handle_in is None and str(p[5].command) == "A5 5 0 0 1 90 0"
        assert p[6].handle_in is None and p[6].handle_out is None

    def test_relative_commands_read_absolute(self) -> None:
        p = svg.path("m5 5 l10 0 c5 0 5 5 5 5")
        assert p[2].point == (20, 10) and p[2].handle_in == (20, 10) and p[1].handle_out == (20, 5)

    def test_nodes_are_live(self) -> None:
        p = svg.path("M0 0 L10 0")
        last = p[-1]
        p.d = "M0 0 L10 0 L99 1"
        assert last.point == (10, 0)
        p.d = "M0 0"
        with pytest.raises(IndexError, match="gone"):
            _ = last.point

    def test_numpy_integers_index(self) -> None:
        assert svg.path("M0 0 L10 0")[np.int64(1)].point == (10, 0)


class TestWriting:
    def test_point_x_and_y_rewrite_d(self) -> None:
        p = svg.path("M0 0 H10 V10")
        p[2].point = (12, 8)
        p[-1].x += 5
        p[0].y = -1
        assert str(p.d) == "M0 -1 L10 0 L17 8"

    def test_moving_an_anchor_leaves_its_handles(self) -> None:
        p = svg.path("M0 0 C10 0 20 10 30 10 C40 10 50 0 60 0")
        p[1].point = (31, 12)
        assert p[1].handle_in == (20, 10) and p[1].handle_out == (40, 10)

    def test_handles_set_cubic_and_quadratic_controls(self) -> None:
        p = svg.path("M0 0 C10 0 20 10 30 10")
        p[1].handle_in = (25, 15)
        p[0].handle_out = (5, -5)
        assert str(p.d) == "M0 0 C5 -5 25 15 30 10"
        q = svg.path("M0 0 Q10 10 20 0")
        q[0].handle_out = (10, 20)
        assert q[1].handle_in == (10, 20)

    def test_smooth_commands_are_written_out_when_their_implied_control_changes(self) -> None:
        p = svg.path("M0 0 C0 10 20 10 20 0 S40 -10 40 0")
        p[2].handle_in = (35, -15)
        assert str(p.d) == "M0 0 C0 10 20 10 20 0 S35 -15 40 0"
        p[1].handle_out = (25, -10)
        assert str(p.d) == "M0 0 C0 10 20 10 20 0 C25 -10 35 -15 40 0"
        q = svg.path("M0 0 Q10 10 20 0 T40 0")
        q[2].handle_in = (30, -20)
        assert str(q.d) == "M0 0 Q10 10 20 0 Q30 -20 40 0"

    def test_geometry_is_kept_when_a_smooth_command_is_written_out(self) -> None:
        p = svg.path("M0 0 C0 10 20 10 20 0 S40 -10 40 0 S60 10 60 0")
        before = p.sample(50)
        node = p[1]
        handle = node.handle_out
        assert handle is not None
        node.handle_out = handle
        assert "S" in str(p.d) and np.allclose(p.sample(50), before)

    def test_lines_arcs_and_ends_have_no_handles_to_set(self) -> None:
        p = svg.path("M0 0 L10 0 A5 5 0 0 1 20 0")
        with pytest.raises(ValueError, match="ends a line, which has no handle"):
            p[1].handle_in = (5, 5)
        with pytest.raises(ValueError, match="followed by an arc"):
            p[1].handle_out = (5, 5)
        with pytest.raises(ValueError, match="followed by nothing"):
            p[2].handle_out = (5, 5)
        with pytest.raises(ValueError, match="ends a move"):
            p[0].handle_in = (5, 5)

    def test_arcs_move_their_end_and_keep_their_radii(self) -> None:
        p = svg.path("M0 0 A5 5 0 0 1 10 0")
        p[1].x = 8
        assert str(p.d) == "M0 0 A5 5 0 0 1 8 0"


class TestSlices:
    def test_a_slice_draws_that_stretch_with_the_style(self) -> None:
        p = svg.path("M0 0 L10 0 C20 0 20 10 30 10 L40 10", stroke="red").translate(5, 0)
        piece = p[1:3]
        assert str(piece.d) == "M10 0 C20 0 20 10 30 10" and piece.get("stroke") == "red"
        assert piece.matrix == p.matrix and piece is not p and str(p.d).startswith("M0 0 L10 0")

    def test_smooth_commands_keep_their_shape_in_a_slice(self) -> None:
        p = svg.path("M0 0 C0 10 20 10 20 0 S40 -10 40 0")
        assert str(p[1:].d) == "M20 0 C20 -10 40 -10 40 0"

    def test_closed_only_when_the_whole_subpath_is_taken(self) -> None:
        p = svg.path("M0 0 H10 V10 Z M20 0 L30 0")
        assert str(p[:].d) == "M0 0 L10 0 L10 10 Z M20 0 L30 0"
        assert str(p[1:].d) == "M10 0 L10 10 M20 0 L30 0"
        assert str(p[:2].d) == "M0 0 L10 0" and len(p[5:]) == 0

    def test_steps_raise(self) -> None:
        with pytest.raises(ValueError, match="without a step"):
            svg.path("M0 0 L1 0 L2 0")[::2]


class TestErrors:
    def test_float_index_points_to_positions_along_the_path(self) -> None:
        with pytest.raises(TypeError, match=r"at_length\(d\) or frame_at\(t\)"):
            svg.path("M0 0 L10 0")[1.0]  # type: ignore[index]

    def test_out_of_range_and_other_types(self) -> None:
        with pytest.raises(IndexError, match="2 nodes"):
            svg.path("M0 0 L10 0")[2]
        with pytest.raises(TypeError, match="integers"):
            svg.path("M0 0 L10 0")["1"]  # type: ignore[index]

    def test_an_empty_path_is_still_true_and_d_indexing_is_unchanged(self) -> None:
        empty = svg.path()
        assert len(empty) == 0 and bool(empty)
        p = svg.path("M0 0 h10 Z")
        assert str(p.d[1]) == "h10" and len(p.d) == 3
        assert p.nodes.tolist() == [[0, 0], [10, 0]]
