"""``knob.interact.scrub(track)``: a page script in HTML and notebooks, a SMIL stand-in in SVG, the rest in stills."""

from __future__ import annotations

import re

import numpy as np
import pytest

import svgwriter as svg


def _player(**options) -> tuple[svg.Document, svg.Element, svg.Element]:
    """A ball crossing in 2 s, a track under it and a knob on the track."""
    doc = svg.Document(width=200, height=60)
    ball = doc.circle(20, 20, 8, fill="tomato", id="ball")
    ball.animate.tween("cx", 20, 180, duration=2)
    track = doc.rect(20, 44, 160, 4, fill="lightgray", id="track")
    knob = doc.circle(20, 46, 6, fill="teal", id="knob").interact.scrub(track, **options)
    return doc, ball, knob


def _knob_x(doc: svg.Document, seconds: float, events=()) -> float:
    return doc.snapshot(seconds, events=events)["knob"].bbox.center.x


def test_the_knob_holds_its_settings_and_travels_with_the_clock():
    doc, _, knob = _player(steps=5)
    assert knob.get("data-scrub-track") == "#track"
    assert (knob.get("data-scrub-axis"), knob.get("data-scrub-begin"), knob.get("data-scrub-duration")) == ("x", "0", "2")
    assert knob.get("data-scrub-steps") == "5" and knob.get("data-scrub-rest") is None
    assert [_knob_x(doc, t) for t in (0, 1, 2)] == pytest.approx([20, 100, 180])


def test_html_pages_get_the_scrub_script_once():
    doc, _, _ = _player(steps=5)
    page = str(doc.export("html"))
    assert page.count("<script>") == 1 and "setCurrentTime" in page and "pauseAnimations" in page
    assert 'data-scrub-track="#track"' in page and 'data-scrub-steps="5"' in page
    handled = str(doc.export("html", handlers={"ball": {"click": "this.style.opacity = 0.5"}}))
    assert handled.count("<script>") == 2
    plain = svg.Document(20, 20)
    plain.circle(10, 10, 5)
    assert "<script>" not in str(plain.export("html"))


def test_notebook_output_gets_the_script_and_renamed_ids():
    doc, _, _ = _player()
    markup = doc._repr_html_()
    assert "<script>" in markup
    found = re.search(r'data-scrub-track="#(s[0-9a-f]{6}_)track"', markup)
    assert found is not None
    prefix = found[1]
    assert f'id="{prefix}track"' in markup and f'begin="{prefix}knob_stop1.click+0.001s; {prefix}knob_next0.click+0.001s"' in markup
    assert "<script>" not in str(svg.circle(0, 0, 5)._repr_html_())


def test_the_svg_stand_in_jumps_to_a_clicked_stop_and_holds_it():
    doc, _, _ = _player(steps=5)
    text = doc.to_string()
    assert "<script" not in text
    assert 'begin="knob_stop2.click+0.001s; knob_next1.click+0.001s"' in text and 'end="knob_stops.mousedown"' in text
    clicked = [((100, 46), "mousedown", 0.4), ((100, 46), "click", 0.5)]
    frame = doc.snapshot(1.8, events=clicked)
    assert frame["ball"].get("cx") == "100" and frame["knob"].bbox.center.x == pytest.approx(100)


def test_clicking_the_knob_steps_to_the_next_stop_and_wraps():
    doc, _, _ = _player(steps=3)
    events = [((180, 46), "click", 0.2), ("knob_next2", "click", 0.4), ("knob_next0", "click", 0.6)]
    assert doc.snapshot(0.3, events=events[:1])["ball"].get("cx") == "180"
    assert doc.snapshot(0.5, events=events[:2])["ball"].get("cx") == "20"
    assert doc.snapshot(0.7, events=events)["ball"].get("cx") == "100"


def test_a_press_lets_the_file_play():
    doc, _, _ = _player(steps=5)
    events = [((100, 46), "click", 0.2), ((100, 46), "mousedown", 1.0)]
    assert doc.snapshot(0.9, events=events)["ball"].get("cx") == "100"
    assert float(str(doc.snapshot(1.5, events=events)["ball"].get("cx"))) == pytest.approx(140)


def test_rest_places_the_knob_for_stills_and_opens_pages_there():
    doc, _, knob = _player(steps=5, rest=1.5)
    assert knob.get("data-scrub-rest") == "1.5"
    assert knob.bbox.center.x == pytest.approx(140)
    assert [_knob_x(doc, t) for t in (0, 2)] == pytest.approx([20, 180])
    with pytest.warns(svg.errors.ExportLossWarning, match="png: 2 animations dropped"):
        doc.export("png")
    pixels = doc.rasterize()
    column = np.flatnonzero((pixels[46, :, 1] > 0.4) & (pixels[46, :, 0] < 0.2))
    assert column.size and column.mean() == pytest.approx(140, abs=1)


def test_stills_show_the_start_by_default():
    doc, _, knob = _player()
    assert knob.bbox.center.x == pytest.approx(20)
    assert doc.snapshot(0)["ball"].get("cx") == "20"


def test_a_vertical_track_and_a_target_scope():
    doc = svg.Document(width=100, height=200)
    spinner = doc.group(id="spinner")
    dot = spinner.circle(50, 50, 10, id="dot")
    dot.animate.tween("r", 10, 30, duration=4)
    other = doc.circle(10, 10, 4, id="other")
    other.animate.tween("r", 4, 8, duration=10)
    track = doc.rect(90, 20, 4, 160, id="rail")
    knob = doc.circle(92, 20, 5, id="knob").interact.scrub(track, axis="y", target=spinner, steps=3)
    assert knob.get("data-scrub-duration") == "4"
    assert doc.snapshot(2)["knob"].bbox.center.y == pytest.approx(100)
    reopened = svg.Document.from_string(doc.to_string()).root
    knob_copy, dot_copy, other_copy = (reopened.get_element_by_id(name) for name in ("knob", "dot", "other"))
    assert knob_copy is not None and dot_copy is not None and other_copy is not None
    assert knob_copy.get("data-scrub-axis") == "y"
    assert 'data-scrub-stop="2"' in str(dot_copy) and "data-scrub-stop" not in str(other_copy)


def test_a_looping_timeline_loops_the_knob_and_samples_before_the_seam():
    doc = svg.Document(width=200, height=60)
    ball = doc.circle(20, 20, 8, id="ball")
    ball.animate.tween("cx", 20, 180, duration=2, repeat="indefinite")
    track = doc.rect(20, 44, 160, 4, id="track")
    knob = doc.circle(20, 46, 6, id="knob").interact.scrub(track, steps=3)
    assert knob.get("data-scrub-loop") == ""
    assert _knob_x(doc, 3) == pytest.approx(100)
    last = doc.snapshot(0.5, events=[((180, 46), "click", 0.2)])["ball"].get("cx")
    assert float(str(last)) == pytest.approx(180, abs=1)


def test_moved_and_transformed_targets_hold_their_whole_transform():
    doc = svg.Document(width=200, height=100)
    box = doc.rect(0, 0, 10, 10, id="box").translate(10, 10)
    box.animate.translate(100, 0, duration=2)
    track = doc.rect(20, 80, 160, 4, id="track")
    doc.circle(20, 82, 6, id="knob").interact.scrub(track, steps=3)
    held = doc.snapshot(5, events=[((100, 82), "click", 3)])["box"].bbox
    assert (held.x, held.y) == pytest.approx((60, 10))


def test_registered_and_typed_like_the_other_interactions():
    assert "scrub" in svg.registry.interaction.list()
    assert svg.interactions.get("scrub") is svg.interactions.scrub
    doc, _, knob = _player()
    assert knob.tag == "circle"


@pytest.mark.parametrize(("options", "error", "message"), [
    ({"axis": "z"}, ValueError, "axis is 'x' or 'y'"),
    ({"steps": 1}, ValueError, "2 or more"),
    ({"steps": 2.5}, ValueError, "whole number"),
    ({"steps": True}, ValueError, "whole number"),
    ({"rest": 5}, ValueError, "outside the track"),
    ({"duration": 0}, ValueError, "positive number of seconds"),
])
def test_bad_options_are_refused(options, error, message):
    with pytest.raises(error, match=message):
        _player(**options)


def test_bad_tracks_are_refused():
    doc = svg.Document(width=100, height=100)
    doc.circle(5, 5, 2).animate.fade_in(duration=1)
    knob = doc.circle(10, 10, 5)
    with pytest.raises(TypeError, match="track is the element"):
        knob.interact.scrub("track")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="not the knob itself"):
        knob.interact.scrub(knob)
    with pytest.raises(ValueError, match="one drawing"):
        knob.interact.scrub(svg.rect(0, 0, 10, 2))
    with pytest.raises(ValueError, match="no length along y"):
        knob.interact.scrub(doc.line(0, 50, 100, 50, stroke="black"), axis="y")
    knob.interact.scrub(doc.rect(0, 50, 100, 2))
    with pytest.raises(ValueError, match="a scrub already"):
        knob.interact.scrub(doc.rect(0, 60, 100, 2))


def test_nothing_animated_needs_a_duration():
    doc = svg.Document(width=100, height=40)
    track = doc.rect(0, 30, 100, 2)
    with pytest.raises(ValueError, match="pass duration="):
        doc.circle(0, 31, 4).interact.scrub(track)
    assert doc.circle(0, 31, 4).interact.scrub(track, duration=3).get("data-scrub-duration") == "3"


def test_a_knob_placed_by_a_layout_must_already_rest_on_the_track():
    doc = svg.Document(width=300, height=100)
    doc.circle(20, 20, 8).animate.tween("cx", 20, 180, duration=2)
    track, knob = svg.rect(0, 0, 160, 4), svg.circle(0, 0, 6)
    doc.add(svg.VStack(track, knob, gap=10, padding=20))
    with pytest.raises(ValueError, match="placed by its VStack"):
        knob.interact.scrub(track, rest=1)
