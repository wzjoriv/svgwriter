"""vs.ops.smooth: curves through vertices, tension, kept corners, closed shapes, the method and the path effect."""

from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

import vecscript as vs
from vecscript.model.pathdata.commands import ClosePath, CurveTo, MoveTo


def _points(data: vs.types.Any) -> list[tuple[float, float]]:
    return [(round(c.x, 4), round(c.y, 4)) for c in data if isinstance(c, (MoveTo, CurveTo))]


def test_the_curve_runs_through_every_vertex() -> None:
    vertices = [(0, 10), (10, 0), (20, 12), (30, 3), (40, 8)]
    data = vs.ops.smooth(vs.polyline(vertices))
    assert _points(data) == [(float(x), float(y)) for x, y in vertices]
    assert all(isinstance(c, (MoveTo, CurveTo)) for c in data)


def test_the_curve_is_smooth_at_inner_vertices() -> None:
    assert vs.ops.corners(vs.ops.smooth(vs.polyline([(0, 0), (10, 10), (20, 0), (30, 10)]))) == []


def test_tension_one_draws_straight_lines() -> None:
    data = vs.ops.smooth("M0 0 L10 10 L20 0", tension=1)
    for command in data:
        if isinstance(command, CurveTo):
            assert {(command.x1, command.y1), (command.x2, command.y2)} <= {(0, 0), (10, 10), (20, 0)}


def test_tension_outside_zero_to_one_raises() -> None:
    with pytest.raises(ValueError, match="tension"):
        vs.ops.smooth("M0 0 L10 10 L20 0", tension=1.5)


def test_a_closed_shape_closes_smoothly() -> None:
    data = vs.ops.smooth(vs.rect(0, 0, 10, 10))
    assert isinstance(data[-1], ClosePath)
    assert sum(isinstance(c, CurveTo) for c in data) == 4
    assert vs.ops.corners(data) == []


def test_kept_corners_stay_sharp() -> None:
    square = vs.rect(0, 0, 10, 10)
    assert [c.index for c in vs.ops.corners(vs.ops.smooth(square, keep=[0, 2]))] == [0, 2]
    kept = vs.ops.smooth(square, keep=lambda corner: corner.point.y == 0)
    assert [c.index for c in vs.ops.corners(kept)] == [0, 1]
    with pytest.raises(ValueError, match="not corners"):
        vs.ops.smooth("M0 0 L10 0 L20 0", keep=1)


def test_each_subpath_is_smoothed_on_its_own() -> None:
    data = vs.ops.smooth("M0 0 L10 10 L20 0 M30 0 L40 10 L50 0")
    assert sum(isinstance(c, MoveTo) for c in data) == 2


def test_the_method_and_the_path_effect_match_the_op() -> None:
    wave = vs.polyline([(0, 10), (10, 0), (20, 10)], stroke="black", fill="none")
    expected = str(vs.ops.smooth(wave, 0.3))
    assert str(wave.smooth(0.3).d) == str(wave.path_effect("smooth", 0.3).d) == expected
    assert wave.smooth().get("stroke") == "black"
    assert "smooth" in vs.path_effects.list()


def test_a_smooth_line_chart_curves_through_its_points() -> None:
    values = [3, 5, 4, 6]
    straight = vs.charts.Line(values).find_all("path")[0]
    curved = vs.charts.Line(values, curve="smooth").find_all("path")[0]
    assert _points(curved.d) == [(round(c.x, 4), round(c.y, 4)) for c in straight.d]
    with pytest.raises(ValueError, match="curve"):
        vs.charts.Line(values, curve="wavy").draw()  # type: ignore[arg-type]


def test_a_smooth_area_keeps_its_floor_and_square_ends() -> None:
    chart = vs.charts.Area({"a": [3, 5, 4, 6], "b": [1, 2, 3, 1]}, stacked=True, curve="smooth")
    fills = [path for path in chart.find_all("path") if path.get("fill-opacity") is not None]
    assert len(fills) == 2
    corners = vs.ops.corners(fills[0].d)
    assert len(corners) == 4 and np.isclose(min(abs(c.angle.degrees) for c in corners), 90, atol=45)


def test_the_method_works_in_a_fresh_process() -> None:
    code = "import vecscript as vs; print(vs.polyline([(0, 0), (10, 10), (20, 0)]).smooth().tag)"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "path"
