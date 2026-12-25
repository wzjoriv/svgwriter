import math

import pytest

import vecscript as vs
from vecscript.errors import RelativeLengthError
from vecscript.model.units import Quantity

pytestmark = pytest.mark.pure


class TestDimensions:
    def test_products_carry_exponents(self):
        area = vs.mm(3) * vs.mm(2)
        assert isinstance(area, Quantity) and (area.length, area.angle) == (2, 0) and str(area) == "6mm²"
        assert (vs.mm(3) * vs.deg(2)).dimension == "length·angle"
        assert (vs.deg(90) / vs.mm(5)).dimension == "length⁻¹·angle"
        assert (2 / vs.mm(4)).dimension == "length⁻¹" and (vs.inch(2) ** 3).dimension == "length³"

    def test_cancelling_dimensions_give_lengths_angles_and_numbers(self):
        assert vs.mm(3) * vs.mm(2) / vs.mm(4) == vs.mm(1.5)
        assert vs.mm(6) / vs.mm(3) == 2.0 and vs.inch(1) / vs.mm(25.4) == pytest.approx(1)
        assert (vs.deg(30) * vs.mm(2) / vs.mm(1)).degrees == pytest.approx(60)
        speed = vs.deg(90) / vs.mm(5)
        assert (speed * vs.mm(10)).degrees == pytest.approx(180)
        assert vs.mm(2) * vs.mm(3) / (vs.mm(1) * vs.mm(1)) == pytest.approx(6)

    def test_sums_need_matching_dimensions(self):
        total = vs.mm(1) * vs.mm(1) + vs.cm(1) * vs.cm(1)
        assert str(total) == "101mm²" and vs.mm(2) * vs.mm(2) > vs.mm(1) * vs.mm(3)
        with pytest.raises(TypeError, match="cannot add length² and length"):
            vs.mm(1) * vs.mm(1) + vs.mm(1)

    def test_relative_lengths_do_not_multiply(self):
        with pytest.raises(RelativeLengthError, match="2em needs an element"):
            vs.em(2) * vs.mm(1)
        assert vs.em(4) / vs.em(2) == 2 and vs.em(2) * 3 == vs.em(6)

    def test_polar_point(self):
        point = vs.px(2) @ vs.deg(90)
        assert point.x == pytest.approx(0) and point.y == pytest.approx(2)
        assert (vs.inch(1) @ 0) == (96, 0) and (vs.mm(1) @ vs.rad(math.pi)).x == pytest.approx(-96 / 25.4)


class TestAssignmentChecks:
    def test_attribute_errors_name_the_attribute_and_dimension(self):
        rect = vs.rect(0, 0, 1, 1)
        with pytest.raises(TypeError, match="width needs a length, got length²"):
            rect.width = vs.mm(3) * vs.mm(2)
        with pytest.raises(TypeError, match="x needs a length, got angle"):
            rect.set("x", vs.deg(4))
        with pytest.raises(TypeError, match="rotate needs an angle, got length"):
            vs.text("a", rotate=vs.mm(2))  # type: ignore[arg-type]
        rect.width = vs.mm(6) * vs.mm(2) / vs.mm(4)
        assert rect.get("width") == vs.mm(3)

    def test_parsing_refuses_the_wrong_dimension(self):
        with pytest.raises(TypeError, match="needs a length, got angle"):
            vs.Length.from_string(vs.deg(3))
        with pytest.raises(TypeError, match="needs an angle, got length"):
            vs.Angle.from_string(vs.mm(3))  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="needs an angle, got length·angle"):
            vs.rect(0, 0, 1, 1).rotate(vs.mm(1) * vs.deg(1))


class TestEquality:
    def test_user_unit_lengths_equal_numbers(self):
        assert vs.Length(320) == 320 and 320 == vs.Length(320)

    def test_lengths_and_angles_are_unhashable(self):
        for value in (vs.Length(5), vs.mm(1), vs.deg(90)):
            with pytest.raises(TypeError, match="unhashable"):
                hash(value)
        assert {vs.inch(1).to("px").value: "a"}[96] == "a" and {vs.turn(0.25).degrees: "b"}[90] == "b"

    def test_absolute_lengths_compare_physically(self):
        assert vs.inch(1) == 96 and vs.inch(1) == vs.mm(25.4)
        assert vs.mm(1) != 1

    def test_relative_lengths_only_equal_themselves(self):
        assert vs.Length(1, "em") == vs.Length(1, "em") and vs.Length(1, "em") != 16

    def test_angles_and_quantities_follow_numbers(self):
        assert vs.deg(180) == vs.rad(math.pi) and vs.deg(90) == 90 and vs.rad(math.pi) == 180
        assert vs.mm(2) * vs.mm(3) == vs.mm(3) * vs.mm(2) and vs.mm(2) * vs.mm(3) != 6
