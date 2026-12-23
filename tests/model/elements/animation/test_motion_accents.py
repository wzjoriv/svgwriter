import re

import pytest

import svgwriter as svg
from svgwriter.model.elements._motion_accents import AccentPresets
from svgwriter.model.elements.animation import AnimationElement

REST = (40.0, 50.0, 40.0, 20.0)

ENTRANCES = {
    "zoom_in": {},
    "pop_in": {},
    "drift_in": {},
    "flip_in": {},
}
EXITS = {
    "zoom_out": {},
    "pop_out": {},
    "drift_out": {},
    "slide_out": {},
    "flip_out": {},
}
EMPHASIS = {
    "heartbeat": {"repeat": 1},
    "wobble": {},
    "swing": {},
    "jello": {},
    "rubber_band": {},
    "levitate": {"repeat": 1},
    "nod": {},
}


def _doc(name: str, **options: object) -> svg.Document:
    doc = svg.Document(width=200, height=200)
    getattr(doc.rect(*REST, id="a", fill="teal").animate, name)(duration=1, **options)
    return doc


def _state(doc: svg.Document, seconds: float) -> tuple[tuple[float, ...], float]:
    shown = doc.snapshot(seconds)["a"]
    box = shown.bbox
    return tuple(round(v, 3) for v in box), float(shown.get("opacity", 1))


def test_every_accent_preset_is_registered_and_tested():
    own = {name for name in vars(AccentPresets) if not name.startswith("_")}
    assert own == set(ENTRANCES) | set(EXITS) | set(EMPHASIS)
    assert own <= set(svg.registry.animation.list()) and own <= set(dir(svg.rect(0, 0, 1, 1).animate))


@pytest.mark.parametrize("name", sorted(ENTRANCES))
def test_entrances_start_away_and_end_at_rest(name):
    doc = _doc(name, **ENTRANCES[name])
    start, end = _state(doc, 0.02), _state(doc, 2)
    assert end == (REST, 1.0) and start != end


@pytest.mark.parametrize("name", sorted(EXITS))
def test_exits_leave_and_stay_gone_unless_not_frozen(name):
    box, opacity = _state(_doc(name, **EXITS[name]), 2)
    assert opacity == 0 or box[2] * box[3] < 1 or box[0] >= REST[0] + REST[2] or box[0] + box[2] <= REST[0]
    assert _state(_doc(name, freeze=False, **EXITS[name]), 2) == (REST, 1.0)


@pytest.mark.parametrize("name", sorted(EMPHASIS))
def test_emphasis_moves_and_comes_back_to_rest(name):
    doc = _doc(name, **EMPHASIS[name])
    assert _state(doc, 0.3)[0] != REST and _state(doc, 2) == (REST, 1.0)


@pytest.mark.parametrize("name", sorted({**ENTRANCES, **EXITS, **EMPHASIS}))
def test_every_preset_starts_on_an_event(name):
    doc = svg.Document(width=200, height=200)
    target = doc.rect(*REST, id="a")
    getattr(target.animate.on("click"), name)(duration=0.5)
    begins = {str(node.get("begin")) for node in target.find_all(AnimationElement)}
    assert begins == {"a.click"}
    assert _state(doc, 2) == (REST, 1.0)


@pytest.mark.parametrize(("name", "default"), [("pop_in", 0.5), ("flip_out", 0.5), ("nod", 0.5), ("levitate", 3.0),
                                               ("zoom_in", 1.0), ("heartbeat", 1.0)])
def test_default_durations_follow_the_theme(name, default):
    target = svg.rect(0, 0, 10, 10)
    getattr(target.animate, name)()
    assert {child.get("dur") for child in target.find_all(AnimationElement)} == {f"{default:g}s"}


def test_swing_hangs_from_the_top_and_takes_another_hook():
    sign = svg.rect(0, 0, 40, 20)
    assert sign.animate.swing().element.find_all(AnimationElement)[0].get("values") == "20 0;20 0"
    corner = svg.rect(0, 0, 40, 20)
    assert corner.animate.swing(about="top_left").element.find_all(AnimationElement)[0].get("values") == "0 0;0 0"


def test_flips_take_an_axis():
    with pytest.raises(ValueError, match="flip axis is 'y'"):
        svg.rect(0, 0, 1, 1).animate.flip_in(axis="z")


def test_drift_and_zoom_hide_the_element_until_they_begin():
    for name in ("drift_in", "zoom_in"):
        doc = svg.Document(width=200, height=200)
        getattr(doc.rect(*REST, id="a").animate, name)(duration=1, begin=1)
        assert _state(doc, 0.5)[1] == 0 and _state(doc, 3) == (REST, 1.0)


@pytest.mark.parametrize("before", [True, False])
@pytest.mark.parametrize("preset", [
    lambda a, u: a.slide_out("top", distance=5 * u),
    lambda a, u: a.drift_in("left", distance=3 * u),
    lambda a, u: a.nod(distance=2 * u),
    lambda a, u: a.levitate(height=3 * u),
    lambda a, u: a.swing(about=(2 * u, 1 * u)),
])
def test_lengths_in_accent_presets_count_in_page_units(preset, before):
    def drawn(unit, page):
        doc = svg.Document(100 * page, 50 * page)
        element = svg.rect(0, 0, 4, 2).translate(3 * unit)
        if not before:
            doc.add(element)
        preset(element.animate, unit)
        doc.add(element)
        return re.sub(r"(?<![\d.])-0(?![\d.])", "0", doc.to_string())

    assert drawn(svg.mm, svg.mm) == drawn(1.0, svg.mm)
