from __future__ import annotations

import pytest

import svgwriter as svg


def _hop(ease):
    return svg.Animate(attribute_name="y", values=[0, 40, 0], dur=1, ease=ease)


def test_one_spline_per_interval():
    hop = _hop(["ease-out", (0.2, 0, 0.4, 1)])
    assert hop.get("calcMode") == "spline"
    assert hop.get("keySplines") == "0 0 0.58 1;0.2 0 0.4 1"
    assert hop.get("keyTimes") == "0;0.5;1"


def test_given_key_times_are_kept():
    hop = svg.Animate(attribute_name="y", values=[0, 40, 0], key_times=[0, 0.3, 1], dur=1, ease=["ease-out", "ease-in"])
    assert hop.get("keyTimes") == "0;0.3;1"


def test_linear_intervals_write_straight_splines():
    assert _hop(["linear", "ease-in"]).get("keySplines") == "0 0 1 1;0.42 0 1 1"


def test_all_linear_leaves_the_animation_linear():
    assert _hop(["linear", "linear"]).get("calcMode") is None


def test_from_to_is_one_interval():
    slide = svg.Animate(attribute_name="x", from_=0, to=9, dur=1, ease=["ease-in"])
    assert slide.get("keySplines") == "0.42 0 1 1"


@pytest.mark.parametrize(("ease", "message"), [
    (["ease-in"], "one curve per interval: 2 here, got 1"),
    (["ease-in", ("steps", 2)], "per interval"),
    (["ease-in", lambda t: t], "per interval"),
])
def test_bad_lists_say_why(ease, message):
    with pytest.raises(ValueError, match=message.replace("(", r"\(")):
        _hop(ease)


def test_plays_each_interval_along_its_curve():
    doc = svg.Document(50, 50)
    dot = doc.circle(25, 0, 4, id="dot")
    dot.append(svg.Animate(attribute_name="cy", values=[0, 40, 0], dur=2, ease=["ease-in", "ease-out"]))
    early = float(doc.snapshot(0.5).root.get_element_by_id("dot").get("cy"))
    late = float(doc.snapshot(1.5).root.get_element_by_id("dot").get("cy"))
    assert 0 < early < 20 and 0 < late < 20
