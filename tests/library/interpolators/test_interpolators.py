import subprocess
import sys

import numpy as np
import pytest

import svgwriter as svg
from svgwriter._internal._presets import INTERPOLATORS

PLUGIN = '''
import svgwriter as svg


@svg.registry.interpolator(attribute="opacity")
def halfway(a, b, t):
    return a if t < 0.5 else b
'''


def test_builtins_are_registered_in_order():
    assert svg.registry.interpolator.list()[:10] == [
        "number", "matrix", "path", "array", "batch", "element", "sequence", "color", "length", "mapping"]
    assert svg.registry.interpolator is INTERPOLATORS


def test_importing_the_library_first_keeps_builtins_built_in():
    code = ("import svgwriter.library.interpolators\nfrom svgwriter._internal._presets import INTERPOLATORS\n"
            "print(len(INTERPOLATORS.builtins), len(INTERPOLATORS.user))")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.split() == ["10", "0"]


def test_a_kind_interpolator_wins_over_the_builtins():
    class Weight(int):
        pass

    @svg.registry.interpolator(kind=Weight)
    def weight(a, b, t):
        return Weight(round(a + (b - a) * t, -2))

    try:
        assert svg.ops.interpolate(Weight(400), Weight(700), 0.5) == 600
    finally:
        svg.registry.interpolator.unregister("weight")
    assert svg.ops.interpolate(Weight(400), Weight(700), 0.5) == 550


def test_predicate_kinds():
    @svg.registry.interpolator(kind=lambda value: isinstance(value, str) and value.isalpha(), name="word")
    def word(a, b, t):
        return a if t < 0.5 else b

    try:
        assert svg.ops.interpolate("thin", "bold", 0.7) == "bold"
    finally:
        svg.registry.interpolator.unregister("word")


def test_an_attribute_interpolator_changes_a_tween():
    a, b = svg.circle(0, 0, 2, stroke_width=1), svg.circle(10, 0, 4, stroke_width=4)
    assert svg.ops.interpolate(a, b, 0.4).get("stroke-width") == pytest.approx(2.2)

    @svg.registry.interpolator(attribute="stroke_width")
    def stepped(first, second, t):
        return round(first + (second - first) * t)

    try:
        mixed = svg.ops.interpolate(a, b, 0.4)
        assert mixed.get("stroke-width") == 2 and mixed.r == pytest.approx(2.8)
        morph = svg.ops.interpolate(a, svg.rect(0, 0, 5, 5, stroke_width=4), 0.4)
        assert morph.tag == "path" and morph.get("stroke-width") == 2
    finally:
        svg.registry.interpolator.unregister("stepped")


def test_an_attribute_interpolator_reaches_batch_columns():
    xs = np.arange(3.0)
    a = svg.batch.circles(xs, xs, xs + 1, stroke_width=[1.0, 1.0, 1.0])
    b = svg.batch.circles(xs, xs, xs + 2, stroke_width=[4.0, 4.0, 4.0])

    @svg.registry.interpolator(attribute="stroke-width")
    def stepped(first, second, t):
        return round(first + (second - first) * t)

    try:
        items = svg.ops.interpolate(a, b, 0.4).items
        assert [item.get("stroke-width") for item in items] == [2, 2, 2]
        assert items[0].r == pytest.approx(1.4)
    finally:
        svg.registry.interpolator.unregister("stepped")


def test_replacing_a_builtin_and_restoring_it():
    @svg.registry.interpolator(kind=svg.Color, name="color", replace=True)
    def first(a, b, t):
        return a

    try:
        assert svg.ops.interpolate(svg.Color.from_string("red"), svg.Color.from_string("blue"), 0.9).hex == "#ff0000"
    finally:
        svg.registry.interpolator.unregister("color")
    assert svg.ops.interpolate("red", "blue", 0.5).hex == "#800080"


def test_registering_needs_a_kind_or_attribute():
    with pytest.raises(TypeError, match="kind="):
        svg.registry.interpolator(lambda a, b, t: a)
    with pytest.raises(ValueError, match="already registered"):
        svg.registry.interpolator(lambda a, b, t: a, kind=int, name="number")


def test_plugins_load_from_entry_points(monkeypatch, entry_point):
    entry_point(INTERPOLATORS, "halfway", source=PLUGIN, attr="halfway")
    monkeypatch.setattr(INTERPOLATORS, "_rules", None)
    state = INTERPOLATORS.state()
    try:
        a, b = svg.rect(0, 0, 4, 4, opacity=0.2), svg.rect(0, 0, 4, 4, opacity=0.8)
        assert svg.ops.interpolate(a, b, 0.4).get("opacity") == 0.2
        assert INTERPOLATORS.group == "svgwriter.interpolator" and "halfway" in INTERPOLATORS.list()
    finally:
        INTERPOLATORS.restore(state)
    assert svg.ops.interpolate(a, b, 0.5).get("opacity") == pytest.approx(0.5)


def test_color_overshoot_is_clamped() -> None:
    assert svg.ops.interpolate("red", "blue", -0.3).hex == "#ff0000"
    assert svg.ops.interpolate("red", "blue", 1.3).hex == "#0000ff"


@pytest.mark.parametrize(("a", "b", "half"), [
    ("10px", "30px", "20px"), ("0%", "50%", "25%"), ("1in", "0in", "0.5in"), ("72pt", "0px", "48px"),
    (svg.Length(2, "em"), svg.Length(4, "em"), svg.Length(3, "em")), ("2em", "50%", "50%"), ("1", "3", "2"),
])
def test_lengths_blend_in_their_unit(a, b, half) -> None:
    mixed = svg.ops.interpolate(a, b, 0.5)
    assert (mixed.svg_value() if isinstance(mixed, svg.Length) else mixed) == (
        half.svg_value() if isinstance(half, svg.Length) else half)


def test_keywords_still_do_not_blend_directly() -> None:
    with pytest.raises(TypeError, match="cannot interpolate"):
        svg.ops.interpolate("auto", "10px", 0.5)


def test_mappings_blend_key_by_key() -> None:
    start, end = {"opacity": 0, "font-size": "10px", "x": "a"}, {"opacity": 1, "font-size": "20px", "y": 2}
    assert svg.ops.interpolate(start, end, 0.25) == {"opacity": 0.25, "font-size": "12.5px", "x": "a"}
    assert svg.ops.interpolate(start, end, 0.75) == {"opacity": 0.75, "font-size": "17.5px", "y": 2}


def test_named_tuples_keep_their_type() -> None:
    box = svg.ops.interpolate(svg.BBox(0, 0, 10, 10), svg.BBox(10, 10, 30, 10), 0.5)
    assert box == svg.BBox(5, 5, 20, 10) and type(box) is svg.BBox
    view = svg.ops.interpolate(svg.ViewBox(0, 0, 100, 50), svg.ViewBox(50, 0, 50, 25), 0.5)
    assert type(view) is svg.ViewBox and tuple(view) == (25, 0, 75, 37.5)


def test_length_attributes_tween_inside_elements() -> None:
    start, end = svg.rect(0, 0, 10, 10, stroke_width="1px"), svg.rect(0, 0, 10, 10, stroke_width="5px")
    assert svg.ops.interpolate(start, end, 0.5).get("stroke-width") == svg.Length(3, "px")
