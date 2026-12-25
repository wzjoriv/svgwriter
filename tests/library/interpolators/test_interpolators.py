import subprocess
import sys

import numpy as np
import pytest

import vecscript as vs
from vecscript._internal._presets import INTERPOLATORS

PLUGIN = '''
import vecscript as vs


@vs.registry.interpolator(attribute="opacity")
def halfway(a, b, t):
    return a if t < 0.5 else b
'''


def test_builtins_are_registered_in_order():
    assert vs.registry.interpolator.list()[:10] == [
        "number", "matrix", "path", "array", "batch", "element", "sequence", "color", "length", "mapping"]
    assert vs.registry.interpolator is INTERPOLATORS


def test_importing_the_library_first_keeps_builtins_built_in():
    code = ("import vecscript.library.interpolators\nfrom vecscript._internal._presets import INTERPOLATORS\n"
            "print(len(INTERPOLATORS.builtins), len(INTERPOLATORS.user))")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert result.stdout.split() == ["10", "0"]


def test_a_kind_interpolator_wins_over_the_builtins():
    class Weight(int):
        pass

    @vs.registry.interpolator(kind=Weight)
    def weight(a, b, t):
        return Weight(round(a + (b - a) * t, -2))

    try:
        assert vs.ops.interpolate(Weight(400), Weight(700), 0.5) == 600
    finally:
        vs.registry.interpolator.unregister("weight")
    assert vs.ops.interpolate(Weight(400), Weight(700), 0.5) == 550


def test_predicate_kinds():
    @vs.registry.interpolator(kind=lambda value: isinstance(value, str) and value.isalpha(), name="word")
    def word(a, b, t):
        return a if t < 0.5 else b

    try:
        assert vs.ops.interpolate("thin", "bold", 0.7) == "bold"
    finally:
        vs.registry.interpolator.unregister("word")


def test_an_attribute_interpolator_changes_a_tween():
    a, b = vs.circle(0, 0, 2, stroke_width=1), vs.circle(10, 0, 4, stroke_width=4)
    assert vs.ops.interpolate(a, b, 0.4).get("stroke-width") == pytest.approx(2.2)

    @vs.registry.interpolator(attribute="stroke_width")
    def stepped(first, second, t):
        return round(first + (second - first) * t)

    try:
        mixed = vs.ops.interpolate(a, b, 0.4)
        assert mixed.get("stroke-width") == 2 and mixed.r == pytest.approx(2.8)
        morph = vs.ops.interpolate(a, vs.rect(0, 0, 5, 5, stroke_width=4), 0.4)
        assert morph.tag == "path" and morph.get("stroke-width") == 2
    finally:
        vs.registry.interpolator.unregister("stepped")


def test_an_attribute_interpolator_reaches_batch_columns():
    xs = np.arange(3.0)
    a = vs.batch.circles(xs, xs, xs + 1, stroke_width=[1.0, 1.0, 1.0])
    b = vs.batch.circles(xs, xs, xs + 2, stroke_width=[4.0, 4.0, 4.0])

    @vs.registry.interpolator(attribute="stroke-width")
    def stepped(first, second, t):
        return round(first + (second - first) * t)

    try:
        items = vs.ops.interpolate(a, b, 0.4).items
        assert [item.get("stroke-width") for item in items] == [2, 2, 2]
        assert items[0].r == pytest.approx(1.4)
    finally:
        vs.registry.interpolator.unregister("stepped")


def test_replacing_a_builtin_and_restoring_it():
    @vs.registry.interpolator(kind=vs.Color, name="color", replace=True)
    def first(a, b, t):
        return a

    try:
        assert vs.ops.interpolate(vs.Color.from_string("red"), vs.Color.from_string("blue"), 0.9).hex == "#ff0000"
    finally:
        vs.registry.interpolator.unregister("color")
    assert vs.ops.interpolate("red", "blue", 0.5).hex == "#800080"


def test_registering_needs_a_kind_or_attribute():
    with pytest.raises(TypeError, match="kind="):
        vs.registry.interpolator(lambda a, b, t: a)
    with pytest.raises(ValueError, match="already registered"):
        vs.registry.interpolator(lambda a, b, t: a, kind=int, name="number")


def test_plugins_load_from_entry_points(monkeypatch, entry_point):
    entry_point(INTERPOLATORS, "halfway", source=PLUGIN, attr="halfway")
    monkeypatch.setattr(INTERPOLATORS, "_rules", None)
    state = INTERPOLATORS.state()
    try:
        a, b = vs.rect(0, 0, 4, 4, opacity=0.2), vs.rect(0, 0, 4, 4, opacity=0.8)
        assert vs.ops.interpolate(a, b, 0.4).get("opacity") == 0.2
        assert INTERPOLATORS.group == "vecscript.interpolator" and "halfway" in INTERPOLATORS.list()
    finally:
        INTERPOLATORS.restore(state)
    assert vs.ops.interpolate(a, b, 0.5).get("opacity") == pytest.approx(0.5)


def test_color_overshoot_is_clamped() -> None:
    assert vs.ops.interpolate("red", "blue", -0.3).hex == "#ff0000"
    assert vs.ops.interpolate("red", "blue", 1.3).hex == "#0000ff"


@pytest.mark.parametrize(("a", "b", "half"), [
    ("10px", "30px", "20px"), ("0%", "50%", "25%"), ("1in", "0in", "0.5in"), ("72pt", "0px", "48px"),
    (vs.Length(2, "em"), vs.Length(4, "em"), vs.Length(3, "em")), ("2em", "50%", "50%"), ("1", "3", "2"),
])
def test_lengths_blend_in_their_unit(a, b, half) -> None:
    mixed = vs.ops.interpolate(a, b, 0.5)
    assert (mixed.svg_value() if isinstance(mixed, vs.Length) else mixed) == (
        half.svg_value() if isinstance(half, vs.Length) else half)


def test_keywords_still_do_not_blend_directly() -> None:
    with pytest.raises(TypeError, match="cannot interpolate"):
        vs.ops.interpolate("auto", "10px", 0.5)


def test_mappings_blend_key_by_key() -> None:
    start, end = {"opacity": 0, "font-size": "10px", "x": "a"}, {"opacity": 1, "font-size": "20px", "y": 2}
    assert vs.ops.interpolate(start, end, 0.25) == {"opacity": 0.25, "font-size": "12.5px", "x": "a"}
    assert vs.ops.interpolate(start, end, 0.75) == {"opacity": 0.75, "font-size": "17.5px", "y": 2}


def test_named_tuples_keep_their_type() -> None:
    box = vs.ops.interpolate(vs.BBox(0, 0, 10, 10), vs.BBox(10, 10, 30, 10), 0.5)
    assert box == vs.BBox(5, 5, 20, 10) and type(box) is vs.BBox
    view = vs.ops.interpolate(vs.ViewBox(0, 0, 100, 50), vs.ViewBox(50, 0, 50, 25), 0.5)
    assert type(view) is vs.ViewBox and tuple(view) == (25, 0, 75, 37.5)


def test_length_attributes_tween_inside_elements() -> None:
    start, end = vs.rect(0, 0, 10, 10, stroke_width="1px"), vs.rect(0, 0, 10, 10, stroke_width="5px")
    assert vs.ops.interpolate(start, end, 0.5).get("stroke-width") == vs.Length(3, "px")
