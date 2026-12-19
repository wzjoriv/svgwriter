from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.tools.widgets import (
    ColorPicker,
    Dropdown,
    MultiSelect,
    NumberInput,
    RangeSlider,
    Segmented,
    Slider,
    SwatchPicker,
    TextInput,
    Toggle,
    control,
    controls,
)
from svgwriter.tools.widgets._infer import controls_of


class TestInference:
    @pytest.mark.parametrize("spec, kind", [
        ((0, 10), Slider), ((0.0, 1.0), Slider), ((0, 10, 2), Slider), ((0, 1, 0.1), Slider),
        (True, Toggle), (False, Toggle), ("#ff0000", ColorPicker), ("hello", TextInput), ("red", TextInput),
        (["a", "b"], Segmented), (list("abcd"), Segmented), (list("abcde"), Dropdown),
        ({"light": 300, "bold": 700}, Segmented), (["#f00", "#0f0"], SwatchPicker), (40, Slider), (0.5, Slider), (svg.mm(5), Slider),
        ((svg.mm(0), svg.mm(20)), Slider),
    ])
    def test_kinds(self, spec, kind) -> None:
        assert type(control(spec)) is kind

    def test_details(self) -> None:
        assert control((0, 10, 2)).step == 2
        sliders = [control(spec) for spec in [(0, 10), 40, (0.0, 1.0)]]
        assert [isinstance(s, Slider) and s.integer for s in sliders] == [True, True, False]
        assert control(80).max == 160 and control(-4).min == -100 and control(0).max == 100 and control(0.0).max == 1
        length = control(svg.mm(5))
        assert (length.min, length.max, length.units, length.initial) == (0, 100, "mm", 5)
        assert control(svg.Color(1, 0, 0)).initial == "#ff0000"
        assert control({"light": 300, "bold": 700}).initial == 300
        same = Slider(0, 1)
        assert control(same) is same and control(same, label="x").label == "x"

    def test_errors(self) -> None:
        with pytest.raises(TypeError, match="no control"):
            control(object())
        with pytest.raises(ValueError, match="min < max"):
            control((5, 1))
        with pytest.raises(ValueError, match="one unit"):
            control((svg.mm(0), svg.pt(4)))
        with pytest.raises(ValueError, match="empty"):
            control([])


class TestValidation:
    def test_slider(self) -> None:
        slider = Slider(0, 10)
        assert slider.step == pytest.approx(0.1) and slider.initial == 5.0
        assert slider.check(3) == 3.0 and isinstance(slider.check(3), float)
        for bad, error in ((11, ValueError), (-1, ValueError), ("3", TypeError), (True, TypeError),
                           (float("nan"), ValueError)):
            with pytest.raises(error):
                slider.check(bad)
        with pytest.raises(ValueError, match="step"):
            Slider(0, 1, step=0)
        with pytest.raises(ValueError, match="outside"):
            Slider(0, 1, value=2)

    def test_int_slider_and_units(self) -> None:
        ints = Slider(1, 12, integer=True)
        assert ints.initial == 6 and ints.check(4.0) == 4
        with pytest.raises(ValueError, match="whole"):
            ints.check(4.5)
        mm = Slider(0, 10, units="mm")
        assert mm.check(svg.mm(4)) == 4.0 and str(mm.argument(4.0)) == "4mm" and mm.text(4) == "4mm"
        assert mm.code(4.0) == "svg.length(4.0, 'mm')"
        with pytest.raises(ValueError, match="in mm"):
            mm.check(svg.pt(4))
        degrees = Slider(0, 360, format="{:.0f}°")
        assert degrees.text(12.4) == "12°" and degrees.argument(5.0) == 5.0
        assert Slider(0, 9, units="items").text(3) == "3 items"

    def test_range_and_number(self) -> None:
        band = RangeSlider(0, 100)
        assert band.initial == (0.0, 100.0) and band.check([10, 20]) == (10.0, 20.0)
        assert band.text((10, 20)) == "10 – 20"
        with pytest.raises(ValueError, match="above"):
            band.check((30, 20))
        with pytest.raises(TypeError):
            band.check(5)
        assert RangeSlider(0, 10, integer=True).check((1, 2)) == (1, 2)
        count = NumberInput(5, min=1, max=9)
        assert count.check(8) == 8 and count.initial == 5
        with pytest.raises(ValueError):
            count.check(10)
        with pytest.raises(ValueError, match="whole"):
            count.check(2.5)
        assert NumberInput(0.5).check(2) == 2.0

    def test_choices(self) -> None:
        sizes = Dropdown({"S": 1, "M": 2})
        assert sizes.labels == ("S", "M") and sizes.values == (1, 2) and sizes.text(2) == "M"
        assert sizes.from_form(1) == 2
        for bad in (2, -1, True, "1"):
            with pytest.raises(ValueError):
                sizes.from_form(bad)
        with pytest.raises(ValueError, match="not one of"):
            sizes.check(3)
        assert Dropdown([1, True]).check(True) is True and Dropdown([1, True]).check(1) == 1
        assert Segmented(["a", "b"], value="b").starting_at("a").initial == "a"
        layers = MultiSelect(["grid", "guides"], value=["guides"])
        assert layers.initial == ("guides",) and layers.from_form([1, 0]) == ("grid", "guides")
        assert layers.text(()) == "none"
        with pytest.raises(TypeError):
            layers.check("grid")
        with pytest.raises(ValueError):
            layers.from_form(0)
        chips = SwatchPicker(["tomato", "#0ea5e9"])
        assert chips.chips == ("#ff6347", "#0ea5e9") and chips.initial == "tomato"
        with pytest.raises(ValueError, match="colour"):
            SwatchPicker(["tomato", "not a colour"])

    def test_toggles_colours_text(self) -> None:
        assert Toggle().initial is False and Toggle().text(True) == "on"
        with pytest.raises(TypeError):
            Toggle().check(1)
        picker = ColorPicker("tomato")
        assert picker.initial == "#ff6347" and picker.check(svg.Color(0, 0, 1, 0.5)) == "#0000ff80"
        with pytest.raises(ValueError, match="colour"):
            picker.check("nope")
        assert TextInput("a").check("b") == "b" and TextInput().code("x") == "'x'"
        with pytest.raises(TypeError):
            TextInput().check(3)


class TestDeclaration:
    def test_decorator_and_defaults(self) -> None:
        @controls(hue=(0, 360), glow=Toggle())
        def card(doc, hue=200, glow=True, other=1):
            return doc

        found = controls_of(card)
        assert list(found) == ["hue", "glow", "other"]
        assert found["hue"].initial == 200 and found["glow"].initial is True and found["hue"].max == 360
        assert found["hue"].label == "hue"
        assert list(controls_of(card, infer=False)) == ["hue", "glow"]
        assert controls_of(card, other=(0, 5))["other"].max == 5

    def test_required_numbers_start_midway(self) -> None:
        def box(x: float, width: svg.Length | None = None, name=None, *, depth: float = None):
            return svg.rect(x, 0, width, width)

        found = controls_of(box)
        assert {name: c.initial for name, c in found.items()} == {"x": 50, "width": 50}
        assert found["x"].min == 0 and found["x"].max == 100
        assert {n: c.initial for n, c in controls_of(svg.rect).items()} == {"x": 0, "y": 0, "width": 50, "height": 50}
        assert controls_of(svg.rect)["x"].max == 100

    def test_inferred_from_defaults(self) -> None:
        def ring(doc, size=40, color="#ff0000", note=None, weird=print):
            return doc

        assert {name: type(c) for name, c in controls_of(ring).items()} == {"size": Slider, "color": ColorPicker}
        assert controls_of(ring, infer=False) == {}

    def test_unknown_names(self) -> None:
        with pytest.raises(TypeError, match="no parameter radius"):
            controls(radius=(0, 1))(lambda doc: doc)
        with pytest.raises(TypeError, match="no parameter radius"):
            controls_of(lambda doc: doc, radius=(0, 1))
        assert "radius" in controls_of(lambda doc, **kw: doc, radius=(0, 1))


class TestOptionEdgeCases:
    @pytest.mark.parametrize("options", [["a", "b", "a"], {"x": 1, "y": 1}, [True, 1, True]])
    def test_repeated_option(self, options) -> None:
        with pytest.raises(ValueError, match="twice"):
            Dropdown(options)

    @pytest.mark.parametrize("colors", [["red", "#f00"], ["#ff0000", "rgb(255, 0, 0)"], ["red", "blue", "RED"]])
    def test_same_colour_spelled_differently(self, colors) -> None:
        with pytest.raises(ValueError, match="same colour"):
            SwatchPicker(colors)

    def test_spellings(self) -> None:
        chips = SwatchPicker(["tomato", "#0af", "#00aaff80", "rgb(1, 2, 3)"], value="#0af")
        assert chips.chips == ("#ff6347", "#00aaff", "#00aaff80", "#010203") and chips.initial == "#0af"
        with pytest.raises(ValueError, match="not one of"):
            SwatchPicker(["red", "blue"], value="green")

    def test_equal_labels_keep_distinct_values(self) -> None:
        control = Segmented([1, "1"])
        assert control.labels == ("1", "1") and control.index("1") == 1 and control.from_form(1) == "1"

    def test_many(self) -> None:
        assert len(SwatchPicker([f"#{n:06x}" for n in range(200)]).chips) == 200
        assert not Segmented([str(n) for n in range(20)]).compact
        assert MultiSelect([str(n) for n in range(300)]).check(["299", "0"]) == ("0", "299")


class TestDefaultsAreTheSource:
    def test_controls_without_value_take_the_function_default(self) -> None:
        @controls(on=Toggle(), note=TextInput(), tone=ColorPicker(), size=(0, 10))
        def card(doc, on=True, note="hi", tone="#ff0000", size=4):
            return doc

        found = controls_of(card)
        assert [found[name].initial for name in ("on", "note", "tone", "size")] == [True, "hi", "#ff0000", 4]

    def test_agreeing_value_is_allowed_and_conflict_raises(self) -> None:
        @controls(size=svg.widgets.Slider(0, 10, value=4))
        def same(doc, size=4.0):
            return doc

        assert controls_of(same)["size"].initial == 4
        with pytest.raises(ValueError, match=r"control 'size' starts at 3.0 but the parameter defaults to 4"):
            @controls(size=svg.widgets.Slider(0, 10, value=3))
            def other(doc, size=4):
                return doc
        with pytest.raises(ValueError, match="does not fit its control"):
            @controls(pick=svg.widgets.Dropdown(["a", "b"], value="a"))
            def bad(doc, pick="z"):
                return doc

    def test_unset_controls_keep_natural_defaults(self) -> None:
        assert (Toggle().initial, TextInput().initial, ColorPicker().initial) == (False, "", "#000000")

    def test_color_picker_passes_a_color(self) -> None:
        picker = ColorPicker("tomato")
        assert picker.initial == "#ff6347"
        assert isinstance(picker.argument(picker.initial), svg.Color)
        assert picker.code(picker.initial) == "'#ff6347'"


def test_swatches_match_by_colour_and_pass_options_as_given() -> None:
    chips = SwatchPicker({"coral": svg.Color.from_string("#f0603c"), "teal": "#0f9b8e"})
    assert chips.index("#F0603C") == 0 and chips.check("#0f9b8e") == "#0f9b8e"
    assert isinstance(chips.argument(chips.check("#f0603c")), svg.Color)
    with pytest.raises(ValueError, match="is not one of"):
        chips.index("#000000")


@pytest.mark.parametrize(("value", "low", "high"), [
    (0, 0, 100), (7, 0, 100), (40, 0, 100), (80, 0, 160), (-7, -100, 0), (-80, -160, 0),
    (0.5, 0.0, 1.0), (0.0, 0.0, 1.0), (-0.25, -1.0, 0.0), (2.5, 0.0, 100.0), (150.0, 0.0, 300.0),
])
def test_inferred_slider_reaches_twice_the_value_at_least_100(value, low, high) -> None:
    slider = control(value)
    assert (slider.min, slider.max) == (low, high)
    assert slider.min <= value <= slider.max


def test_inferred_length_slider_reaches_at_least_100() -> None:
    slider = control(svg.mm(5))
    assert (slider.min, slider.max, slider.units) == (0, 100, "mm")
    assert control(svg.mm(80)).max == 160
