import pytest

import svgwriter as svg
from svgwriter._internal._animation._timing import clock


def _ball():
    doc = svg.Document(100, 40)
    ball = doc.circle(10, 20, 5, fill="red")
    return doc, ball


def test_clock_values():
    assert clock("2s") == 2 and clock("150ms") == 0.15 and clock("1:30") == 90 and clock("0:01:30.5") == 90.5
    assert clock("click") is None


def test_animate_interpolates_and_freezes_or_removes():
    doc, ball = _ball()
    ball.append(svg.Animate(attribute_name="cx", from_=10, to=90, dur=2, begin=1))
    assert doc.snapshot(0.5)[0].get("cx") == 10
    assert float(doc.snapshot(2.0)[0].get("cx")) == pytest.approx(50)
    assert doc.snapshot(5.0)[0].get("cx") == 10
    ball.children[0].set("fill", "freeze")
    assert float(doc.snapshot(5.0)[0].get("cx")) == pytest.approx(90)
    assert doc[0].children[0].tag == "animate" and not doc.snapshot(1.5)[0].children


def test_values_keytimes_discrete_and_repeat():
    doc, ball = _ball()
    ball.append(svg.Animate(attribute_name="r", values="5;15;5", key_times="0;0.25;1", dur=4, repeat_count=2))
    assert float(doc.snapshot(1.0)[0].get("r")) == pytest.approx(15)
    assert float(doc.snapshot(5.0)[0].get("r")) == pytest.approx(15)
    doc2, ball2 = _ball()
    ball2.append(svg.Animate(attribute_name="r", values="1;2;3", calc_mode="discrete", dur=3))
    assert float(doc2.snapshot(1.5)[0].get("r")) == 2


def test_colors_set_transform_and_motion():
    doc, ball = _ball()
    ball.append(svg.Animate(attribute_name="fill", from_="red", to="blue", dur=2))
    ball.append(svg.elements.Set(attribute_name="stroke", to="black", begin=1))
    ball.append(svg.AnimateTransform(type="rotate", from_="0 50 20", to="90 50 20", dur=2))
    frame = doc.snapshot(1.0)[0]
    assert frame.get("fill") == "#800080" and frame.get("stroke") == "black"
    assert frame.matrix.decompose().angle == pytest.approx(45)
    doc2, ball2 = _ball()
    ball2.append(svg.AnimateMotion(path="M0 0 L80 0", dur=4))
    assert doc2.snapshot(2.0)[0].matrix.map(0, 0).x == pytest.approx(40)


def test_rendered_frames_play_smil_without_update():
    doc, ball = _ball()
    ball.append(svg.Animate(attribute_name="cx", from_=10, to=90, dur=2, fill="freeze"))
    from svgwriter.ops._render import render_frame

    first, last = render_frame(doc, 0.0), render_frame(doc, 2.0)
    assert first[20, 10, 1] < 128 and last[20, 90, 1] < 128 and last[20, 10, 1] > 200


SMIL_HEAD = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect id="r" x="0">'


@pytest.mark.parametrize(("begin", "at", "x"), [
    ("indefinite", 9, "0"), ("click", 9, "0"), ("click; 2s", 3, "5"), ("2s; 6s", 5, "0"), ("2s; 6s", 6.5, "5"),
    ("a.end + 1s", 3.5, "0"), ("a.end + 1s", 4.5, "5"), ("a.begin", 1.5, "5"),
])
def test_begin_lists_sync_bases_and_events(begin, at, x):
    doc = svg.Document.from_string(
        SMIL_HEAD + '<set id="a" attributeName="y" to="1" begin="1s" dur="2s"/>'
        f'<set attributeName="x" to="5" begin="{begin}" dur="2s"/></rect></svg>')
    assert doc.snapshot(at).get_element_by_id("r").get("x") == x


def test_animation_from_an_unset_property_starts_at_its_default():
    doc = svg.Document.from_string(
        SMIL_HEAD + '<animate attributeName="fill" to="rgb(255,0,0)" dur="2s"/></rect></svg>')
    assert str(doc.snapshot(1).get_element_by_id("r").get("fill")).replace(" ", "") in ("rgb(128,0,0)", "#800000")


def _shared(definition, name):
    """Use *definition* in a throwaway document first, so the tested one holds its own copy."""
    other = svg.Document(10, 10)
    other.rect(0, 0, 10, 10, **{name: definition})
    other.to_string()


def test_at_rasterize_animates_shared_gradient_and_light():
    import numpy as np

    gradient = svg.LinearGradient()
    stop = gradient.append(svg.Stop(offset=0, stop_color="red"))
    gradient.append(svg.Stop(offset=1, stop_color="green"))
    stop.animate.tween("stop-color", "red", "blue", duration=2)
    lit = svg.filters.point_light(0.1, 0.1)
    primitive = lit.children[0]
    assert isinstance(primitive, svg.Element)
    light = primitive.children[0]
    assert isinstance(light, svg.Element)
    light.animate.tween("x", 0.1, 0.9, duration=2)
    _shared(gradient, "fill")
    _shared(lit, "filter")
    doc = svg.Document(60, 60)
    doc.rect(0, 0, 60, 30, fill=gradient)
    doc.rect(0, 30, 60, 30, fill="gray", filter=lit)
    frame = doc.snapshot(2)
    text = frame.to_string()
    assert 'stop-color="blue"' in text and 'x="0.9"' in text and "<animate" not in text
    pixels = frame.rasterize()
    assert np.abs(pixels - svg.Document.from_string(text).rasterize()).max() < 1e-6
    assert pixels[10, 2, 2] > 0.9
    assert np.abs(pixels - doc.snapshot(0).rasterize()).max() > 0.1
