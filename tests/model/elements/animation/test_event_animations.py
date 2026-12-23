import re

import numpy as np
import pytest

import svgwriter as svg


def _begins(doc: svg.Document) -> list[str]:
    return re.findall(r'begin="([^"]+)"', doc.to_string())


def test_click_starts_the_preset_on_the_element_itself():
    doc = svg.Document(width=60, height=30)
    key = doc.rect(0, 0, 20, 20, id="key")
    key.animate.on("click").pulse(0.3)
    assert _begins(doc) and set(_begins(doc)) == {"key.click"}


def test_another_element_and_a_delay():
    doc = svg.Document(width=80, height=30)
    button = doc.rect(0, 0, 20, 20)
    ball = doc.circle(50, 10, 5)
    ball.animate.on("hover", button).fade_out(0.5, begin=0.25)
    text = doc.to_string()
    assert 'id="rect1"' in text and "rect1.mouseover+0.25s" in _begins(doc)


def test_presets_chain_and_multi_part_presets_follow():
    doc = svg.Document(width=80, height=30)
    word = doc.text("Hi", x=5, y=20)
    word.animate.on("click").create(1).fade_in(0.2)
    assert all(begin.startswith(f"{word.id}.click") for begin in _begins(doc))


def test_still_output_shows_the_resting_state():
    doc = svg.Document(width=40, height=40)
    dot = doc.circle(20, 20, 10, fill="black")
    dot.animate.on("click").fade_out(0.5)
    assert np.asarray(doc.snapshot(2).rasterize())[20, 20, 3] == 1


def test_unknown_events_are_refused():
    with pytest.raises(ValueError, match="unknown event"):
        svg.circle(0, 0, 1).animate.on("doubletap")


def test_hover_plays_back_from_where_it_got_to_on_mouseout():
    doc = svg.Document(width=60, height=30)
    key = doc.rect(0, 0, 20, 20, id="key", opacity=0.6)
    key.animate.on("hover").fade_out(0.4, ease="ease-in")
    forward, back = key.children
    assert str(forward.get("begin")) == "key.mouseover" and forward.get("from") == 0.6
    assert str(back.get("begin")) == "key.mouseout" and back.get("from") is None and back.get("to") == 0.6
    assert back.get("keySplines") == "0 0 0.58 1" and back.get("fill") == "freeze"


def test_enter_plays_once_without_playing_back():
    doc = svg.Document(width=60, height=30)
    key = doc.rect(0, 0, 20, 20, id="key")
    key.animate.on("enter").fade_out(0.4)
    assert _begins(doc) == ["key.mouseover"]


def test_hover_on_additive_and_repeating_animations():
    doc = svg.Document(width=60, height=30)
    key = doc.rect(0, 0, 20, 20, id="key")
    key.animate.on("hover").translate(10, 0).appear()
    move, back, shown = key.children
    assert str(move.get("end")) == "key.mouseout" and move.get("fill") == "remove"
    assert back.get("values") == "10 0;0 0" and back.get("additive") == "sum"
    assert str(shown.get("end")) == "key.mouseout"
    key.animate.on("hover").pulse(0.3)
    assert all(str(node.get("end")) == "key.mouseout" for node in key.children[3:])


@pytest.mark.parametrize("where", ["key", (10, 10)])
@pytest.mark.parametrize("move", [
    lambda a: a.translate(0, -4, duration=0.2),
    lambda a: a.scale(1.5, duration=0.2, ease="ease-out"),
    lambda a: a.rotate(30, duration=0.2),
])
def test_hover_holds_an_additive_move_until_the_pointer_leaves_then_plays_it_back(where, move):
    doc = svg.Document(width=40, height=40)
    key = doc.rect(0, 0, 20, 20, id="key")
    move(key.animate.on("hover"))
    events = [(where, "mouseover", 1), (where, "mouseout", 5), (where, "mouseover", 8)]

    def shown(t):
        return str(doc.snapshot(t, events=events)[0].get("transform") or "")

    held = shown(1.5)
    assert held not in ("", "matrix(1 0 0 1 0 0)")
    assert shown(4.9) == held and shown(9) == held
    assert shown(5.1) != held and shown(6) in ("", "matrix(1 0 0 1 0 0)")


def test_hover_keeps_the_resting_state_in_still_output():
    doc = svg.Document(width=40, height=40)
    dot = doc.circle(20, 20, 10, fill="black")
    dot.animate.on("hover").fade_out(0.5)
    assert np.asarray(doc.snapshot(2).rasterize())[20, 20, 3] == 1


@pytest.mark.parametrize(("opacity", "start", "stop"), [(None, 1.0, 0), (0.6, 0.6, 0), ("40%", 0.4, 0)])
def test_fade_out_starts_from_the_own_opacity(opacity, start, stop):
    dot = svg.circle(0, 0, 1, opacity=opacity)
    dot.animate.fade_out()
    assert (dot.children[-1].get("from"), dot.children[-1].get("to")) == (start, stop)


@pytest.mark.parametrize(("opacity", "stop"), [(None, 1.0), (0.6, 0.6), (0, 1.0)])
def test_fade_in_ends_at_the_own_opacity(opacity, stop):
    dot = svg.circle(0, 0, 1, opacity=opacity)
    dot.animate.fade_in(begin=1)
    assert dot.children[-1].get("to") == stop and dot.get("opacity") == 0
