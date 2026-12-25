import math

import pytest

import vecscript as vs
from vecscript.model.elements.structure import Pixels


class TestLengths:
    def test_mixed_absolute_units_keep_the_left_unit(self):
        a, b = vs.inch(5), 7 * vs.mm
        assert str(a + b) == "5.2756in" and str(a - b) == "4.7244in"
        assert (a - b).to("mm").value == pytest.approx(120)
        assert str(vs.inch(8) - vs.px(96)) == "7in"

    def test_unit_less_lengths_are_user_units(self):
        assert (vs.px(8) - vs.inch(1)).to("px").value == pytest.approx(-88)
        assert (vs.mm(10) + 0).value == 10

    def test_ratios_comparisons_and_errors(self):
        assert vs.inch(1) / vs.mm(25.4) == pytest.approx(1)
        assert vs.inch(1) > 90 * vs.px and vs.cm(1) < vs.inch(1)
        with pytest.raises(ValueError, match="resolve against"):
            vs.em(2) + vs.inch(1)

    def test_unit_factories_call_or_multiply(self):
        assert vs.mm(5) == 5 * vs.mm

    @pytest.mark.parametrize(("text", "expected"), [
        ("2 metres", "2000mm"), ("1ft", "12in"), ("3Q", "3Q"), ("3q", "3Q"), ("2 Inches", "2in"),
        ("4 pixels", "4px"), ("5 points", "5pt"), ("1 centimetre", "1cm"), ("7 millimeters", "7mm"), ("10%", "10%"),
    ])
    def test_spelled_units_parse_and_write_canonical_suffixes(self, text, expected):
        assert str(vs.Length.from_string(text)) == expected

    def test_lowercase_factories_and_input_only_units(self):
        assert vs.length(1.5, "meters") == vs.mm(1500) == vs.units.m(1.5)
        assert vs.length(2, "ft") == vs.units.ft(2) == vs.inch(24)
        assert vs.units.q(4).to("mm").value == pytest.approx(1) and vs.length(3) == vs.Length(3)
        with pytest.raises(ValueError, match="unknown length unit"):
            vs.length(1, "cubit")
        with pytest.raises(ValueError, match="unknown length unit"):
            vs.Length.from_string("3 parsecs")


    def test_a_unit_is_one_of_itself(self):
        assert vs.inch == vs.Length(1, "in") and vs.turn == vs.deg(360)
        doc = vs.Document(width=400, height=300)
        assert str(doc.rect(width=2 * vs.inch, height=vs.inch).attributes["height"]) == "1in"

    @pytest.mark.parametrize(("unit", "text"), [
        (vs.units.km, "1000000mm"), (vs.units.um, "0.001mm"), (vs.units.nmi, "1852000mm"), (vs.units.yd, "36in"),
        (vs.units.mi, "63360in"), (vs.units.furlong, "7920in"), (vs.units.mil, "0.001in"),
    ])
    def test_units_svg_has_no_name_for_are_written_in_svg_units(self, unit, text):
        assert str(unit(1)) == str(1 * unit) == text

    def test_spelled_out_units(self):
        assert vs.length(2, "miles") == vs.units.mi(2) and vs.length(1, "µm") == vs.units.um(1)
        assert vs.length(1, "nautical mile") == vs.units.nmi(1) and vs.length(3, "thou") == vs.units.mil(3)


class TestAngles:
    def test_conversions_and_mixing(self):
        assert float(vs.turn(0.25)) == 90 and vs.Angle.from_string("100grad").degrees == pytest.approx(90)
        assert (vs.rad(math.pi) + vs.deg(30)).to("deg").value == pytest.approx(210)
        assert vs.deg(30) < vs.rad(1) and vs.turn(1) / vs.deg(90) == pytest.approx(4)

    @pytest.mark.parametrize(("unit", "expected"), [
        ("degree", "deg"), ("degrees", "deg"), ("radian", "rad"), ("radians", "rad"), ("gon", "grad"),
        ("gradian", "grad"), ("gradians", "grad"), ("turns", "turn"), ("TURN", "turn"),
    ])
    def test_spelled_units_construct_canonical_angles(self, unit, expected):
        assert vs.angle(1, unit).unit == expected and vs.Angle.from_string(f"1 {unit}").unit == expected

    def test_wrap_difference_and_interpolate(self):
        assert vs.deg(-90).wrap() == vs.deg(270) and vs.turn(2.5).wrap().value == pytest.approx(0.5)
        assert vs.deg(350).difference(10).degrees == pytest.approx(20)
        assert vs.deg(350).difference(10, direction="counterclockwise").degrees == pytest.approx(-340)
        assert vs.deg(10).difference(350, direction="clockwise").degrees == pytest.approx(340)
        assert vs.deg(350).interpolate(10, 0.5).wrap().degrees == pytest.approx(0)
        assert vs.deg(0).interpolate(90, 0.5, direction="counterclockwise").degrees == pytest.approx(-135)

    def test_trigonometry_clamp_and_arc_length(self):
        assert vs.deg(30).sin() == pytest.approx(0.5) and vs.turn(0.5).cos() == pytest.approx(-1)
        assert vs.deg(45).tan() == pytest.approx(1)
        assert vs.deg(100).clamp(0, 90) == vs.deg(90) and vs.deg(-5).clamp(0, 90) == vs.deg(0)
        assert vs.deg(5).clamp(350, 20, circular=True) == vs.deg(5)
        assert vs.deg(100).clamp(350, 20, circular=True).degrees == pytest.approx(20)
        assert vs.deg(300).clamp(350, 20, circular=True).degrees == pytest.approx(350)
        assert vs.rad(2).arc_length(vs.mm(3)) == vs.mm(6) and vs.deg(-180).arc_length(1).value == pytest.approx(math.pi)

    def test_rotations_accept_angles(self):
        assert str(vs.rect(0, 0, 4, 2).rotate(vs.rad(math.pi / 2)).matrix) == "rotate(90 2 1)"
        assert str((vs.rect(0, 0, 4, 2) @ vs.turn(0.25)).matrix) == "rotate(90 2 1)"


def test_physical_documents_and_dpi():
    page = vs.Document(1 * vs.inch, 0.5 * vs.inch)
    assert page.root.view_box.width == 1 and page.root.get("width") == vs.inch(1)
    assert Pixels.decode(page.export("png", dpi=300)).shape == (150, 300)
    assert Pixels.decode(vs.Document(210 * vs.mm, 297 * vs.mm).export("png")).shape == (1123, 794)
