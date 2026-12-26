"""Tests for ``vs.Callout``: a bubble that fits its content, with a tail at a point of its box."""

from __future__ import annotations

import math
import warnings

import pytest

import vecscript as vs


def test_string_becomes_text_and_bubble_wraps_it() -> None:
    say = vs.Callout("Hello", padding=6)
    assert isinstance(say.parts.content, vs.TextBlock)
    bubble, text = say.parts.bubble.bbox, say.parts.content.bbox
    assert bubble.x <= text.x - 6 + 1e-6 and bubble.y <= text.y - 6 + 1e-6


def test_bubble_redraws_when_content_grows() -> None:
    say = vs.Callout("Hi")
    before = say.parts.bubble.bbox.width
    say.parts.content.text_content = "A much longer remark"
    assert say.parts.bubble.bbox.width > before


def test_width_wraps_text() -> None:
    assert len(vs.Callout("one two three four five six", width=80).parts.content.lines) > 1


@pytest.mark.parametrize(("tail", "offset", "side", "reach"), [
    ("bottom-left", (16, 14), "below", 14), ("top", (0, -20), "above", 20),
    ("right", (20, 0), "right", 20), ("left", (-20, 0), "left", 20)])
def test_tail_leaves_the_named_side(tail: str, offset: tuple[float, float], side: str, reach: float) -> None:
    say = vs.Callout("Hi", tail=tail, tail_offset=offset)
    box, bubble = say.bbox, say.parts.bubble.bbox
    found = {"below": bubble.y + bubble.height - (box.y + box.height), "above": box.y - bubble.y,
             "right": bubble.x + bubble.width - (box.x + box.width), "left": box.x - bubble.x}[side]
    assert found == pytest.approx(reach, abs=0.5)


def test_bad_tail_values_raise() -> None:
    with pytest.raises(ValueError):
        vs.Callout("Hi", tail_offset=(1, 2, 3))
    with pytest.raises((ValueError, KeyError)):
        vs.Callout("Hi", tail="nowhere")


def test_elements_as_content() -> None:
    say = vs.Callout(vs.circle(0, 0, 10, fill="gold"), padding=4)
    assert say.parts.content.tag == "circle"
    assert say.bbox.width == pytest.approx(28)


def test_saves_and_reopens_with_bubble_edits() -> None:
    say = vs.Callout("Saved", tail="right", tail_offset=(18, 0), stroke="#334155")
    say.parts.bubble.opacity = 0.8
    doc = vs.Document(200, 80)
    doc.add(say).translate(10, 10)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        opened = vs.Document.from_string(doc.to_string())[0]
    assert type(opened) is vs.Callout and opened.tail == "right"
    assert str(opened.parts.bubble.opacity) == "0.8"
    assert opened.parts.bubble.d == say.parts.bubble.d


def test_plain_is_one_path_and_text() -> None:
    flat = vs.Callout("Flat").plain()
    assert type(flat) is vs.Group and flat[0].tag == "path" and "Flat" in flat.to_string()


SHAPES = ["speech", "rect", "round", "thought", "shout", "oval", "pointer", "tag", "wavy"]


def test_every_preset_is_listed() -> None:
    assert vs.registry.callout.list()[:len(SHAPES)] == SHAPES


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("tail", [(-20, 70), (150, 15), (40, -30), (-40, 10)])
def test_every_preset_reaches_its_tail(shape: str, tail: tuple[float, float]) -> None:
    bubble = vs.paths.callout(0, 0, 110, 45, tail=tail, shape=shape)
    box = bubble.bbox
    assert not box.empty
    assert box.x <= tail[0] + 1 and box.y <= tail[1] + 1
    assert box.x + box.width >= tail[0] - 1 and box.y + box.height >= tail[1] - 1


@pytest.mark.parametrize("shape", SHAPES)
def test_every_preset_encloses_its_content(shape: str) -> None:
    say = vs.Callout("A remark", shape=shape)
    bubble, content = say.parts.bubble.bbox, say.parts.content.bbox
    assert bubble.x <= content.x and bubble.y <= content.y
    assert bubble.x + bubble.width >= content.x + content.width
    assert bubble.y + bubble.height >= content.y + content.height


@pytest.mark.parametrize("shape", SHAPES)
def test_every_preset_redraws_on_tail_and_content(shape: str) -> None:
    say = vs.Callout("Hi", shape=shape)
    first = say.parts.bubble.d
    say.tail_offset = (40, 30)
    moved = say.parts.bubble.d
    say.parts.content.text_content = "A much longer remark"
    assert len({str(first), str(moved), str(say.parts.bubble.d)}) == 3


@pytest.mark.parametrize("shape", SHAPES)
def test_every_preset_saves_and_reopens(shape: str) -> None:
    doc = vs.Document(240, 120)
    doc.add(vs.Callout("Saved", shape=shape, stroke="#334155"))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        opened = vs.Document.from_string(doc.to_string())[0]
    assert type(opened) is vs.Callout and opened.shape == shape


def test_outline_function_and_registered_outline() -> None:
    def boxy(box, tail):
        return vs.rect(box.x, box.y, box.width, box.height)

    custom = vs.Callout("Mine", shape=boxy)
    assert custom.parts.bubble.bbox.width == pytest.approx(custom.bbox.width)
    vs.registry.callout.register(boxy, name="test_boxy")
    assert vs.Callout("Mine", shape="test_boxy").parts.bubble.d == custom.parts.bubble.d


def test_bad_shapes_raise() -> None:
    with pytest.raises(vs.errors.UnknownNameError):
        vs.Callout("x", shape="nope")
    with pytest.raises(TypeError):
        vs.Callout("x", shape=3)  # type: ignore[arg-type]


@pytest.mark.parametrize("display", ["_repr_svg_", "_repr_html_"])
def test_a_shape_unregistered_before_drawing_raises_on_display(display: str) -> None:
    def boxy(box, tail):
        return vs.rect(box.x, box.y, box.width, box.height)

    vs.registry.callout.register(boxy, name="test_gone")
    say = vs.Callout("Mine", shape="test_gone")
    vs.registry.callout.unregister("test_gone")
    with pytest.raises(vs.errors.UnknownNameError, match="unknown callout 'test_gone'"):
        getattr(say, display)()


@pytest.mark.parametrize("shape", SHAPES)
def test_bubble_is_the_paths_callout(shape: str) -> None:
    say = vs.Callout("Same shape", shape=shape, tail="right", tail_offset=(20, 6), corner_radius=5)
    say.settle()
    width, height = say._size
    tip = (width + 20, height / 2 + 6)
    expected = vs.paths.callout(0, 0, width, height, tail=tip, shape=shape, corner_radius=5)
    assert say.parts.bubble.d == expected.d


@pytest.mark.parametrize("size", [(80, 40), (30, 20), (200, 60)])
@pytest.mark.parametrize("tail", [(-20, 70), (40, 90), (150, -40), (-60, 20), (270, 130)])
def test_thought_trail_sits_clear_of_the_cloud(size, tail) -> None:
    from vecscript.library.paths._callouts import thought
    from vecscript.model.pathdata.data import BBox

    pieces = ["M" + piece for piece in str(thought(BBox(0, 0, *size), tail, 8).d).split("M") if piece]
    cloud = vs.Path(pieces[0])
    outline = [cloud.at(i / 600) for i in range(600)]
    for piece in pieces[1:]:
        box = vs.Path(piece).bbox
        cx, cy, r = box.x + box.width / 2, box.y + box.height / 2, box.width / 2
        assert min(math.hypot(x - cx, y - cy) for x, y in outline) > r


class TestCalloutTarget:
    def test_tail_points_at_the_target_and_follows(self) -> None:
        doc = vs.Document(400, 300)
        star = doc.circle(300, 200, 10)
        say = doc.add(vs.Callout("Look", target=star))
        tip = say.parts.bubble.bbox
        assert 285 < tip.right < 290 and 185 < tip.bottom < 200
        star.translate(-250, 0)
        doc.to_string()
        assert say.parts.bubble.bbox.bottom > 150 and say.parts.bubble.bbox.right < 100

    def test_explicit_tail_and_clearing_the_target(self) -> None:
        doc = vs.Document(400, 300)
        dot = doc.circle(300, 20, 5)
        say = doc.add(vs.Callout("Hi", tail="right", target=dot))
        assert say.tail == "right" and say.target is dot
        say.target = None
        assert say.target is None


def test_tail_takes_a_point_like_the_paths_callout() -> None:
    say = vs.Callout("Point", tail=(-30, 60), stroke="#334155")
    bubble = say.parts.bubble.bbox
    assert not bubble.empty
    assert (bubble.x, bubble.y + bubble.height) == (-30, 60)
    width, height = say._size
    assert say.parts.bubble.d == vs.paths.callout(0, 0, width, height, tail=(-30, 60)).d
    doc = vs.Document(240, 160)
    doc.add(say)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        opened = vs.Document.from_string(doc.to_string())[0]
    assert type(opened) is vs.Callout and isinstance(opened.tail, tuple) and tuple(opened.tail) == (-30, 60)
    with pytest.raises(ValueError, match="pair"):
        vs.Callout("x", tail=(1, 2, 3))  # type: ignore[arg-type]


def test_tip_reads_where_the_tail_points() -> None:
    say = vs.Callout("Hi", tail="bottom", tail_offset=(0, 20))
    assert (say.tip.x, say.tip.y) == pytest.approx((say.bbox.center.x, say.bbox.bottom + 20))
    say.translate(10, 5)
    assert (say.tip.x, say.tip.y) == pytest.approx((say.bbox.center.x, say.bbox.bottom + 20))


def test_tip_follows_the_target() -> None:
    doc = vs.Document(300, 200)
    dot = doc.circle(250, 30, 5)
    say = doc.add(vs.Callout("Here", target=dot))
    before = say.tip
    dot.translate(0, 100)
    assert say.tip.y > before.y + 50
    assert math.hypot(say.tip.x - 250, say.tip.y - 130) == pytest.approx(9, abs=0.5)
