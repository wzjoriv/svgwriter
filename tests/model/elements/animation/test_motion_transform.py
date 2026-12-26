import re

import pytest
from PIL import Image

import vecscript as vs


def _bounds(doc, seconds=5.0):
    box = doc.snapshot(seconds).root.get_element_by_id("a").bbox
    return tuple(round(v, 3) for v in box)


def _animated(preset, base=lambda e: e):
    doc = vs.Document(width=200, height=200)
    preset(doc.add(base(vs.rect(40, 50, 40, 20, id="a"))).animate)
    return doc


BASES = [lambda e: e, lambda e: e.rotate(20).translate(5, 7), lambda e: e.scale(2).translate(-10, 0)]


@pytest.mark.parametrize("base", BASES)
@pytest.mark.parametrize(("preset", "static"), [
    (lambda m: m.rotate(30), lambda e: e.rotate(30)),
    (lambda m: m.rotate(-45, about=(0, 0)), lambda e: e.rotate(-45, about=(0, 0))),
    (lambda m: m.rotate(30).rotate(30, begin=1), lambda e: e.rotate(60)),
    (lambda m: m.scale(2), lambda e: e.scale(2)),
    (lambda m: m.translate(10, -5), lambda e: e.translate(10, -5)),
    (lambda m: m.place(100, 120), lambda e: e.place(100, 120)),
    (lambda m: m.spin(turns=0.25), lambda e: e.rotate(90)),
])
def test_end_state_matches_the_static_transform(base, preset, static):
    expected = static(base(vs.rect(40, 50, 40, 20))).bbox
    assert _bounds(_animated(preset, base)) == tuple(round(v, 3) for v in expected)


def test_skew_and_uneven_scale_match_the_static_ones_and_skew_needs_an_angle():
    for preset, static in [(lambda m: m.skew(20, 10), lambda e: e.skew(20, 10)),
                           (lambda m: m.scale((1.5, 0.5), about=(10, 10)), lambda e: e.scale(1.5, 0.5, about=(10, 10)))]:
        expected = static(vs.rect(40, 50, 40, 20)).bbox
        assert _bounds(_animated(preset)) == tuple(round(v, 3) for v in expected)
    with pytest.raises(ValueError, match="skew needs an angle"):
        vs.rect(0, 0, 1, 1).animate.skew()


def test_presets_pivot_on_a_set_anchor_and_local_points():
    rect = vs.rect(0, 0, 40, 20)
    rect.anchor = (0, 0)
    assert rect.animate.rotate(90).element.children[0].get("to") == "90 0 0"
    moved = vs.rect(0, 0, 10, 10).translate(100, 0)
    assert moved.animate.rotate(90, about=(100, 0)).element.children[0].get("to") == "90 0 0"
    assert vs.rect(0, 0, 10, 10).animate.rotate(90, about=(3, 4), local=True).element.children[0].get("to") == "90 3 4"
    assert vs.rect(0, 0, 10, 10).rotate(90).animate.translate(10, 0, local=True).element.children[0].get("to") == "10 0"


def test_halfway_and_timing_keywords():
    doc = _animated(lambda m: m.translate(100, 0, duration=2, begin=1, ease="linear"))
    assert _bounds(doc, 0.5)[0] == 40 and _bounds(doc, 2.0)[0] == 90 and _bounds(doc, 9)[0] == 140
    loose = _animated(lambda m: m.scale(3, duration=1, freeze=False))
    assert _bounds(loose, 5)[2] == 40
    looping = vs.rect(0, 0, 1, 1).animate.rotate(10, repeat="indefinite").element.children[0]
    assert looping.get("repeatCount") == "indefinite" and looping.get("additive") == "sum"


def test_transform_presets_play_in_gif_frames(tmp_path):
    doc = vs.Document(width=60, height=60)
    doc.add(vs.rect(20, 25, 20, 10, fill="teal")).animate.rotate(90).scale(1.5, begin=1).skew(x_degrees=20, begin=2)
    target = tmp_path / "presets.gif"
    doc.save(target)
    with Image.open(target) as image:
        frames = []
        for index in range(image.n_frames):
            image.seek(index)
            frames.append(image.convert("RGB").tobytes())
    assert len(frames) > 1 and len(set(frames)) > 1


@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("preset", [
    lambda a, u: a.slide_in("top", distance=5 * u),
    lambda a, u: a.shake(distance=2 * u),
    lambda a, u: a.bounce(height=3 * u),
    lambda a, u: a.press(depth=2 * u),
    lambda a, u: a.translate(4 * u, 1 * u),
    lambda a, u: a.place(10 * u, 5 * u),
    lambda a, u: a.rotate(30, about=(2 * u, 1 * u)),
    lambda a, u: a.scale(2, about=(2 * u, 1 * u)),
])
def test_lengths_in_motion_count_in_page_units(preset, before):
    def drawn(unit, page):
        doc = vs.Document(100 * page, 50 * page)
        element = vs.rect(0, 0, 4, 2).translate(3 * unit)
        if not before:
            doc.add(element)
        preset(element.animate, unit)
        doc.add(element)
        return re.sub(r"(?<![\d.])-0(?![\d.])", "0", doc.to_string())  # "-0" and "0" read alike

    assert drawn(vs.mm, vs.mm) == drawn(1.0, vs.mm)


def test_press_dips_down_and_back_in_a_quarter_of_the_default_duration():
    key = vs.rect(0, 0, 20, 20)
    key.animate.press(depth=2, begin=1)
    dip, = key.children
    assert dip.get("values") == "0 0;0 2;0 0"
    assert (dip.get("dur"), dip.get("begin")) == ("0.25s", "1s")
    assert dip.get("fill") is None


def test_a_duration_given_as_the_side_names_the_order() -> None:
    card = vs.rect(0, 0, 40, 20)
    with pytest.raises(ValueError, match=r"the side comes first, as in drift_in\('left', 0.6\)"):
        card.animate.drift_in(0.6)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="side must be one of 'left', 'right', 'top', 'bottom', got 'up'"):
        card.animate.slide_out("up")
