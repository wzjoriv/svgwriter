"""The ``[motion]`` table: animation defaults read by ``element.animate`` presets."""

from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError

CALM = svg.themes.get("default").replace(motion={"duration": 0.4, "easing": "ease-out", "stagger": 0.5})


def test_defaults_are_unchanged_without_motion() -> None:
    dot = svg.circle(0, 0, 1)
    dot.animate.fade_in()
    animation = dot.children[0]
    assert animation.get("dur") == "1s" and animation.get("calcMode") is None


def test_document_theme_motion_applies() -> None:
    doc = svg.Document(10, 10, theme=CALM)
    dot = doc.circle(5, 5, 2)
    dot.animate.fade_in().rotate(90)
    assert [a.get("dur") for a in dot.children] == ["0.4s"] * len(dot.children)
    assert dot.children[0].get("keySplines") == "0 0 0.58 1"


def test_with_block_motion_applies_outside_documents() -> None:
    with CALM:
        dot = svg.circle(0, 0, 1)
        dot.animate.draw()
    assert dot.children[0].get("dur") == "0.4s"


def test_caller_values_win() -> None:
    doc = svg.Document(10, 10, theme=CALM)
    dot = doc.circle(5, 5, 2)
    dot.animate.fade_in(2, ease="linear")
    assert dot.children[0].get("dur") == "2s" and dot.children[0].get("calcMode") is None


def test_shake_takes_half_the_duration() -> None:
    doc = svg.Document(10, 10, theme=CALM)
    dot = doc.circle(5, 5, 2)
    dot.animate.shake()
    assert dot.children[0].get("dur") == "0.2s"


def test_stagger_defaults_to_the_theme_step() -> None:
    doc = svg.Document(10, 10, theme=CALM)
    group = doc.group(svg.circle(1, 1, 1), svg.circle(2, 2, 1), svg.circle(3, 3, 1))
    group.animate.stagger("fade_in")
    assert [child.children[0].get("begin") for child in group.children] == ["0s", "0.5s", "1s"]


def test_replace_merges_motion() -> None:
    assert dict(CALM.replace(motion={"stagger": 0.1}).motion) == {"duration": 0.4, "easing": "ease-out",
                                                                   "stagger": 0.1}


@pytest.mark.parametrize(("motion", "message"), [
    ({"duration": 0}, "greater than 0"),
    ({"stagger": -1}, "0 or more"),
    ({"duration": "fast"}, "expected a number of seconds"),
    ({"easing": "ease-ot"}, "did you mean 'ease-out'"),
    ({"easing": 3}, "motion.easing: expected a name, one of 'linear'"),
    ({"durations": 1}, "did you mean 'duration'"),
])
def test_bad_motion_is_reported(motion: dict, message: str) -> None:
    with pytest.raises(ThemeError, match=message):
        svg.themes.get("default").replace(motion=motion)


def test_motion_round_trips_through_toml() -> None:
    text = CALM.replace(name="calm").to_toml()
    assert "[motion]" in text and 'easing = "ease-out"' in text
    assert svg.Theme.from_toml(text).motion == CALM.motion
    assert "[motion]" not in svg.themes.get("default").dark.replace(name="night").to_toml()
