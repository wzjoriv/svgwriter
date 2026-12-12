from __future__ import annotations

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._animation._parameters import Timeline, Track, blend, same, timeline_of, whole_number


def _track(name: str = "value", end: object = 10.0, begin: float = 0.0, dur: float = 1.0, **options: object
           ) -> Track:
    return Track(name, end, begin, dur, svg.Ease(), **options)  # type: ignore[arg-type]


@pytest.mark.parametrize(("start", "end", "progress", "expected"), [
    (0.0, 10.0, 0.25, 2.5),
    ((0, 0), (10, 20), 0.5, (5.0, 10.0)),
])
def test_blend_numbers(start: object, end: object, progress: float, expected: object) -> None:
    assert blend(start, end, progress) == pytest.approx(expected)


@pytest.mark.parametrize(("start", "end", "progress", "expected"), [
    ("left", "right", 0.49, "left"),
    ("left", "right", 0.5, "right"),
    (True, False, 0.2, True),
    ([1, 2], [1, 2, 3], 0.7, [1, 2, 3]),
])
def test_blend_switches_what_does_not_blend_halfway(start: object, end: object, progress: float,
                                                    expected: object) -> None:
    assert blend(start, end, progress) == expected


def test_blend_rounds_whole_numbers_only_when_asked() -> None:
    assert blend(0, 10, 0.26) == pytest.approx(2.6)
    assert blend(0, 10, 0.26, whole=True) == 3


def test_blend_colors() -> None:
    assert svg.Color(blend(svg.Color("#000000"), svg.Color("#ffffff"), 0.5)).hex in ("#808080", "#7f7f7f")


def test_same_compares_arrays() -> None:
    assert same(np.array([1, 2]), np.array([1, 2]))
    assert not same(np.array([1, 2]), np.array([1, 3]))
    assert not same(np.array([1, 2]), np.array([1, 2, 3]))


def test_whole_number_reads_the_annotation() -> None:
    @svg.component("test.params.whole")
    class Counter(svg.Group):
        count: int = 3
        size: float = 1.0

        def draw(self) -> list[svg.Element]:
            return [svg.circle(i * 10, 0, self.size) for i in range(self.count)]

    try:
        assert whole_number(Counter, "count")
        assert not whole_number(Counter, "size")
        assert not whole_number(Counter, "missing")
    finally:
        svg.registry.component.unregister("test.params.whole")


def test_latest_begun_track_wins_and_starts_where_the_last_left_off() -> None:
    timeline = Timeline(base={"value": 0.0})
    timeline.tracks += [_track(end=10.0), _track(end=0.0, begin=2)]
    assert [timeline.values(t)["value"] for t in (0, 0.5, 1, 1.5, 2.5, 9)] == [0, 5, 10, 10, 5, 0]


def test_explicit_start_and_release() -> None:
    timeline = Timeline(base={"value": 0.0})
    timeline.tracks.append(_track(end=10.0, start=4.0, begin=1, freeze=False))
    assert [timeline.values(t)["value"] for t in (0.5, 1, 1.5, 2.5)] == [0, 4, 7, 0]


def test_zero_duration_jumps() -> None:
    timeline = Timeline(base={"value": 0.0})
    timeline.tracks.append(_track(end=8.0, begin=1, dur=0))
    assert timeline.values(0.9)["value"] == 0 and timeline.values(1)["value"] == 8


def test_times_cover_each_track_and_release() -> None:
    timeline = Timeline(base={"value": 0.0})
    timeline.tracks += [_track(begin=1, dur=1), _track(begin=3, dur=0.5, freeze=False)]
    times = timeline.times(4, 0.001)
    assert times[0] == 0 and 1 in times and 2 in times and 3.5 in times and 3.501 in times
    assert len([t for t in times if 1 <= t <= 2]) == 5
    assert timeline.duration == 3.5


def test_timeline_restarts_after_the_parameters_were_set() -> None:
    meter = svg.charts.Bar([1, 2])
    first = timeline_of(meter)
    first.shown = {"data": [1, 2]}
    assert timeline_of(meter) is first
    meter.data = [3, 4]
    assert timeline_of(meter) is not first
