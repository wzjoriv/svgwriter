from __future__ import annotations

import re
import subprocess
import sys
import warnings
from collections.abc import Iterator

import pytest

import svgwriter as svg


@pytest.fixture
def meter_class() -> Iterator[type[svg.Group]]:
    @svg.component("test.anim.meter")
    class Meter(svg.Group):
        value: float = 0.5
        width: float = 80
        label: str = "load"
        steps: int = 1

        def draw(self) -> dict[str, svg.Element]:
            return {"track": svg.rect(0, 0, self.width, 8, fill="#e2e8f0"),
                    "bar": svg.rect(0, 0, self.width * self.value, 8, fill="teal"),
                    "caption": svg.text(self.label, x=0, y=20)}

    yield Meter
    svg.registry.component.unregister("test.anim.meter")


def _bar_width(doc: svg.Document, seconds: float, index: int = 0) -> float:
    return float(doc.snapshot(seconds)[index][1].get("width"))


def _animations(element: svg.Element) -> list[svg.Element]:
    return [node for node in element.iter() if isinstance(node, svg.elements.AnimationElement)]


def test_parameter_method_writes_smil_on_the_changed_part(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    meter = doc.add(meter_class(0.2))
    assert meter.animate.value(0.9, 1).element is meter
    bar = meter.parts.bar
    assert [node.get("attributeName") for node in _animations(meter)] == ["width"]
    assert _animations(bar)[0].get("values") == "16;72"
    assert _bar_width(doc, 0) == pytest.approx(16) and _bar_width(doc, 0.5) == pytest.approx(44)
    assert _bar_width(doc, 2) == pytest.approx(72)
    assert meter.value == 0.2


def test_tweens_chain_from_where_the_last_ended(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    meter = doc.add(meter_class(0.0))
    meter.animate.value(1.0, 1).value(0.5, 1, begin=1)
    assert [_bar_width(doc, t) for t in (0, 1, 1.5, 3)] == pytest.approx([0, 80, 60, 40])


def test_tween_of_a_parameter_name(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    meter = doc.add(meter_class())
    meter.animate.tween("value", 0, 1, duration=2, ease="ease-in")
    assert _bar_width(doc, 1) < 40
    with pytest.raises(ValueError, match="tweens once"):
        meter.animate.tween("value", 0, 1, duration=1, repeat=2)


def test_text_and_whole_number_parameters_switch(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    meter = doc.add(meter_class())
    meter.animate.label("busy", 1)
    texts = [node for node in meter.iter() if node.tag == "text"]
    assert ["".join(map(str, node.children[-1:])) for node in texts] == ["load", "busy"]
    assert str(doc.snapshot(0.75)[0][2].get("visibility")) == "hidden"


def test_freeze_false_returns(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    meter = doc.add(meter_class(0.0))
    meter.animate.value(1.0, 1, freeze=False)
    assert _bar_width(doc, 0.5) == pytest.approx(40) and _bar_width(doc, 2) == pytest.approx(0)


def test_part_edits_and_own_animations_survive(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    meter = doc.add(meter_class(0.2))
    meter.parts.bar.fill = "crimson"
    meter.animate.fade_in(0.5)
    meter.animate.value(0.9, 1).value(0.1, 1, begin=1)
    assert str(meter.parts.bar.fill) == "crimson"
    assert [node.get("attributeName") for node in meter.children if isinstance(node, svg.elements.AnimationElement)] == \
        ["opacity"]
    assert len(_animations(meter.parts.bar)) == 1


def test_setting_a_parameter_starts_a_new_timeline(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    meter = doc.add(meter_class(0.0))
    meter.animate.value(1.0, 1)
    meter.value = 0.5
    assert not _animations(meter)
    meter.animate.value(0.0, 1, begin=1)
    assert [_bar_width(doc, t) for t in (0.5, 1.5, 2)] == pytest.approx([40, 20, 0])


def test_hover_starts_and_plays_back(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    meter = doc.add(meter_class(0.2))
    meter.animate.on("hover").value(0.9, 0.5)
    begins = re.findall(r'begin="([^"]+)"', doc.to_string())
    assert begins == [f"{meter.id}.mouseover", f"{meter.id}.mouseout"]
    assert _bar_width(doc, 1) == pytest.approx(16)


def test_event_tween_of_a_parameter_and_of_an_attribute(meter_class: type[svg.Group]) -> None:
    doc = svg.Document(100, 30)
    button = doc.rect(0, 0, 5, 5, id="go")
    meter = doc.add(meter_class(0.2))
    meter.animate.on("click", button).tween("value", 0.2, 0.6, duration=1, begin=0.5)
    meter.animate.on("click", button).tween("opacity", 1, 0.5, duration=1)
    begins = re.findall(r'begin="([^"]+)"', doc.to_string())
    assert begins == ["go.click", "go.click"]
    assert meter.parts.bar.children[0].get("keyTimes").startswith("0;0.33")


def test_one_trigger_per_component(meter_class: type[svg.Group]) -> None:
    meter = meter_class()
    meter.animate.value(1.0, 1)
    with pytest.raises(ValueError, match="on the clock"):
        meter.animate.on("click").value(0.0, 1)


def test_negative_timing_is_refused(meter_class: type[svg.Group]) -> None:
    with pytest.raises(ValueError, match="0 or more"):
        meter_class().animate.value(1.0, -1)


def test_presets_win_and_parameters_are_listed(meter_class: type[svg.Group]) -> None:
    meter = meter_class()
    assert {"value", "label", "fade_in"} <= set(dir(meter.animate))
    assert meter.animate.value.__name__ == "value"
    with pytest.raises(svg.errors.UnknownNameError):
        svg.rect(0, 0, 1, 1).animate.value(1)


def test_whole_number_parameter_stays_whole() -> None:
    @svg.component("test.anim.dots")
    class Dots(svg.Group):
        count: int = 1

        def draw(self) -> list[svg.Element]:
            return [svg.circle(10 * i, 0, 2) for i in range(self.count)]

    try:
        seen: list[object] = []
        dots = Dots()
        original = type(dots).draw

        def spy(self: Dots) -> list[svg.Element]:
            seen.append(self.count)
            return original(self)

        type.__setattr__(Dots, "draw", spy)
        dots.animate.count(4, 1)
        assert all(isinstance(count, int) for count in seen) and max(seen) == 4  # type: ignore[type-var]
        assert len([node for node in dots.iter() if node.tag == "circle"]) == 4
    finally:
        svg.registry.component.unregister("test.anim.dots")


def test_chart_data_animates_quietly() -> None:
    chart = svg.charts.Bar([3, 1, 2])
    doc = svg.Document(300, 200)
    doc.add(chart)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        chart.animate.data([1, 2, 3], 1)
    assert _animations(chart)
    assert repr(chart.parts) == "<parts of Bar: x_axis, y_axis, series>"


def test_in_a_scene_the_scene_redraws_each_frame(meter_class: type[svg.Group]) -> None:
    class Fill(svg.video.Scene):
        width, height, fps, duration = 100, 30, 4, 1.0

        def build(self, doc: svg.Document) -> None:
            self.meter = doc.add(meter_class(0.0))
            self.meter.animate.value(1.0, 1)

    scene = Fill()
    assert not _animations(scene.meter)
    assert float(scene.snapshot(0.5)[0][1].get("width")) == pytest.approx(40)
    assert scene.meter.value == pytest.approx(0.5)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        baked = scene.bake()
    assert [node.get("values") for node in _animations(baked[0])] == ["0;80"]


def test_a_parameter_tween_in_a_fresh_process_loads_its_player():
    code = ("import sys, svgwriter as svg\n"
            "bars = svg.charts.Bar([1, 4, 2])\n"
            "bars.animate.data([3, 2, 4], 0.6)\n"
            "print('animate' in svg.Document(bars).to_string())")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.split() == ["True"]
