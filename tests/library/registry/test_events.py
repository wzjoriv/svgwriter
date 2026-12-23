"""``svg.registry.event``: built-in and custom events for ``el.animate.on``, plugins, and how formats map them."""

from __future__ import annotations

import re
import warnings
import zipfile

import pytest

import svgwriter as svg

Event = svg.types.Event

EVENTS = svg.registry.event


@pytest.fixture
def longpress():
    yield EVENTS("longpress", svg_event="mousedown")
    EVENTS.unregister("longpress")


@pytest.fixture
def swipe():
    yield EVENTS("swipe")
    EVENTS.unregister("swipe")


def _keyed(event: str) -> tuple[svg.Document, svg.Element]:
    doc = svg.Document(100, 60)
    key = doc.rect(10, 10, 40, 40, id="key", fill="teal")
    key.animate.on(event).fade_out(0.5, begin=0.25)
    return doc, key


def _losses(caught) -> list[str]:
    return [str(w.message) for w in caught if w.category is svg.errors.ExportLossWarning]


def test_built_in_events_and_their_svg_tokens():
    names = EVENTS.list()
    assert names[:8] == ["click", "hover", "enter", "leave", "press", "release", "focus", "blur"]
    assert {"mousemove", "activate", "DOMActivate", "load", "SVGLoad"} <= set(names)
    assert EVENTS.get("hover") == Event("hover", "mouseover", "mouseout")
    assert EVENTS.get("enter") == Event("enter", "mouseover")
    assert EVENTS.get("blur").svg_event == "focusout" and EVENTS.get("mousemove").svg_event == "mousemove"
    assert EVENTS.kind == "event" and EVENTS.group == "svgwriter.event"
    assert svg.registry.event is EVENTS


@pytest.mark.parametrize(("name", "token"), [("double_click", "dblclick"), ("dblclick", "dblclick"),
                                           ("mouseenter", "mouseenter"), ("mouseleave", "mouseleave")])
def test_dom_events_write_their_token_and_play_when_fired(name, token):
    doc, key = _keyed(name)
    assert EVENTS.get(name).svg_event == token and f'begin="key.{token}+0.25s"' in str(doc)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        doc.export("svg")
    assert not _losses(caught)

    def opacity(events):
        frame = doc.snapshot(1.5, events=events)
        return float(next(node for node in frame.root.iter() if node.get("id") == "key").get("opacity", 1))

    assert opacity([]) == 1 and opacity([((30, 30), token, 0.5)]) == 0


def test_the_begin_keeps_the_event_name_and_writes_the_token():
    doc, key = _keyed("enter")
    begin = key.children[-1].get("begin")
    assert isinstance(begin, svg.elements.EventStart) and begin.event == "enter" and begin.svg_event == "mouseover"
    assert 'begin="key.mouseover+0.25s"' in str(doc)


def test_custom_event_with_an_svg_token(longpress):
    assert longpress == Event("longpress", "mousedown") and "longpress" in EVENTS
    doc, key = _keyed("longpress")
    assert key.children[-1].get("begin").event == "longpress"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        text = doc.export("svg")
    assert 'begin="key.mousedown+0.25s"' in text and not _losses(caught)


def test_unknown_events_suggest_the_closest_names(longpress):
    with pytest.raises(svg.errors.UnknownNameError, match=r"did you mean 'longpress'.*svg\.registry\.event adds one"):
        svg.rect(0, 0, 1, 1).animate.on("longpres")


def test_taken_names_and_bad_names_are_refused():
    with pytest.raises(ValueError, match="already registered"):
        EVENTS("click", svg_event="mouseup")
    with pytest.raises(ValueError, match="single words"):
        EVENTS("long press")
    with pytest.raises(ValueError, match="svg_event= takes an SVG event name"):
        EVENTS("tap", svg_event="mouse down")
    with pytest.raises(TypeError, match="svg.types.Event"):
        EVENTS.register("mousedown", name="tap")  # type: ignore[arg-type]


def test_replacing_a_built_in_changes_what_svg_writes():
    EVENTS("hover", svg_event="mousemove", replace=True)
    try:
        doc, _ = _keyed("hover")
        assert 'begin="key.mousemove+0.25s"' in str(doc)
    finally:
        EVENTS.unregister("hover")
    assert EVENTS.get("hover").svg_event == "mouseover"


def test_register_takes_an_event_under_another_name():
    entry = EVENTS.register(Event("x", "click"), name="tap")
    try:
        assert entry == Event("tap", "click") and EVENTS.get("tap").name == "tap"
    finally:
        EVENTS.unregister("tap")


@pytest.mark.parametrize("format", ["svg", "html"])
def test_events_svg_cannot_express_rest_and_are_reported_once(swipe, format):
    doc, _ = _keyed("swipe")
    doc.rect(60, 10, 20, 20).animate.on("swipe").pulse(0.3)
    with pytest.warns(svg.errors.ExportLossWarning) as caught:
        text = doc.export(format)
    messages = _losses(caught)
    assert len(messages) == 1
    assert "4 animations started by an event SVG can't express (resting state): swipe" in messages[0]
    assert 'begin="indefinite"' in text and "swipe" not in text


def test_raster_formats_show_the_resting_state_without_an_event_report(swipe):
    doc, _ = _keyed("swipe")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        doc.export("png")
    assert not any("event" in line for line in _losses(caught))


def test_powerpoint_maps_click_tokens_to_triggers(tmp_path, longpress):
    pytest.importorskip("pptx")
    doc, _ = _keyed("longpress")
    path = tmp_path / "deck.pptx"
    doc.save(path)
    xml = zipfile.ZipFile(path).read("ppt/slides/slide1.xml").decode()
    assert xml.count('nodeType="interactiveSeq"') == 1
    back = svg.Document.open(path)
    begins = [node.get("begin") for node in back.root.iter() if node.get("begin") is not None]
    assert begins and all(isinstance(begin, svg.elements.EventStart) and begin.event == "click" for begin in begins)
    assert re.search(r'begin="[^"]+\.click\+0\.25s"', back.to_string())


def test_powerpoint_drops_events_it_cannot_express(tmp_path, swipe):
    pytest.importorskip("pptx")
    doc, _ = _keyed("swipe")
    with pytest.warns(svg.errors.ExportLossWarning) as caught:
        doc.save(tmp_path / "deck.pptx")
    messages = _losses(caught)
    assert len(messages) == 1 and "animation dropped (PowerPoint can't play it)" in messages[0]


def test_a_custom_format_reads_the_event_name(swipe):
    class Events(svg.formats.Format, name="zz-events", extensions=(".zzev",), binary=False):
        def write(self, document, **options):
            return ",".join(node.get("begin").event for node in document.root.iter()
                            if isinstance(node.get("begin"), svg.elements.EventStart))

    try:
        doc, _ = _keyed("swipe")
        assert doc.export("zz-events") == "swipe"
    finally:
        svg.registry.format.unregister("zz-events")


def test_plugins_load_from_entry_points(entry_point):
    entry_point(EVENTS, "tap", Event("tap", "click"))
    try:
        assert EVENTS.get("tap") == Event("tap", "click")
        assert 'begin="key.click+0.25s"' in str(_keyed("tap")[0])
    finally:
        EVENTS.unregister("tap")
