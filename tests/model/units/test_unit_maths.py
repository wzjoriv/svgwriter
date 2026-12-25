import math
import threading

import pytest

import vecscript as vs
from vecscript.errors import RelativeLengthError


class TestLengthText:
    def test_text_parses_like_attribute_strings(self):
        assert vs.Length("10mm") == vs.mm(10) and vs.Length("10mm").unit is vs.units.Unit.MM
        assert str(vs.Length("2.5in")) == "2.5in" and str(vs.Length("50%")) == "50%"
        assert vs.Length("7") == 7 and vs.Length(" 3 cm ") == vs.cm(3)

    def test_text_with_a_unit_takes_no_second_unit(self):
        assert vs.Length("5", "mm") == vs.mm(5)
        with pytest.raises(ValueError, match="already has a unit"):
            vs.Length("5mm", "cm")
        with pytest.raises(ValueError, match="invalid length"):
            vs.Length("ten")


class TestQuantityUnits:
    def test_power_is_in_the_labeled_unit(self):
        area = vs.mm(2) ** 2
        assert area.value == pytest.approx(4) and str(area) == "4mm²"
        assert (vs.inch(2) ** 3).value == pytest.approx(8)

    def test_products_and_quotients_keep_the_first_unit(self):
        area = vs.mm(3) * vs.cm(2)
        assert area.value == pytest.approx(60) and str(area) == "60mm²"
        assert area / vs.cm(2) == vs.mm(3)
        assert (area / vs.mm(4)).value == pytest.approx(15)

    def test_angles_keep_their_unit(self):
        rate = vs.deg(90) / vs.mm(10)
        assert rate.value == pytest.approx(9) and str(rate) == "9mm⁻¹·deg"
        assert rate * vs.mm(5) == vs.deg(45)
        turn = vs.turn(0.5) * vs.mm(2)
        assert turn.value == pytest.approx(1) and str(turn) == "1mm·turn"

    def test_sums_convert_into_the_first_unit(self):
        total = vs.mm(1) ** 2 + vs.cm(1) ** 2
        assert total.value == pytest.approx(101) and str(total) == "101mm²"
        assert vs.mm(1) ** 2 < vs.cm(1) ** 2

    def test_bare_quantity_is_in_user_units(self):
        assert (vs.px(3) * vs.px(2)).value == 6 and (2 / vs.mm(4)).value == pytest.approx(0.5)


class TestRemainders:
    def test_round_keeps_the_unit(self):
        assert str(round(vs.mm(2.3456), 2)) == "2.35mm" and str(round(vs.cm(2.6))) == "3cm"
        assert str(round(vs.deg(12.34), 1)) == "12.3deg"

    def test_mod_and_floordiv_between_lengths(self):
        assert vs.mm(10) % vs.mm(3) == vs.mm(1)
        assert vs.mm(10) % vs.cm(0.3) == vs.mm(1)
        assert vs.mm(10) // vs.cm(0.3) == 3 and isinstance(vs.mm(10) // vs.mm(3), float)
        assert divmod(vs.mm(10), vs.mm(3)) == (3, vs.mm(1))
        assert vs.inch(1) % vs.mm(10) == vs.inch(1) - vs.inch(1) // vs.mm(10) * vs.mm(10)

    def test_numbers_divide_the_length(self):
        assert vs.mm(10) // 3 == vs.mm(3) and vs.mm(10) % 4 == vs.mm(2)
        assert divmod(vs.mm(10), 4) == (vs.mm(2), vs.mm(2))
        assert isinstance(vs.mm(10) // 3, vs.Length)

    def test_other_types_are_refused(self):
        with pytest.raises(TypeError):
            vs.mm(10) % vs.deg(3)
        with pytest.raises(TypeError):
            vs.mm(10) // None

    def test_angles(self):
        assert vs.deg(370) % vs.deg(360) == vs.deg(10) and vs.deg(370) // vs.deg(360) == 1
        assert vs.turn(1.25) % vs.deg(180) == vs.turn(0.25)
        assert divmod(vs.deg(370), 360) == (vs.deg(1), vs.deg(10))
        assert vs.deg(-10) % vs.deg(360) == vs.deg(350)


class TestRelativeMixing:
    @pytest.mark.parametrize("make", [
        lambda: vs.mm(1) + vs.em(2),
        lambda: vs.Length("2em") + vs.mm(1),
        lambda: vs.mm(1) - "50%",
        lambda: vs.mm(1) * vs.Length("2em"),
        lambda: vs.mm(1) / vs.Length("2em"),
        lambda: vs.mm(1) % vs.em(2),
        lambda: vs.mm(1) < vs.percent(5),
    ])
    def test_clear_error(self, make):
        with pytest.raises(RelativeLengthError, match="needs an element to resolve against"):
            make()

    def test_same_relative_unit_still_combines(self):
        assert vs.em(2) + vs.em(1) == vs.em(3)


class TestPointLengths:
    def test_millimeter_page_adds_millimeters(self):
        rect = vs.Document(size="a4").rect(10, 10, 20, 20)
        assert rect.center + (vs.mm(1), vs.mm(2)) == (21, 22)
        assert rect.center - (vs.mm(1), 0) == (19, 20)
        assert (vs.mm(1), vs.mm(1)) + rect.center == (21, 21)

    def test_plain_numbers_and_unpaged_points_stay_user_units(self):
        rect = vs.Document(size="a4").rect(10, 10, 20, 20)
        assert rect.center + (1, 2) == (21, 22)
        assert vs.Point(0, 0) + (vs.inch(1), 0) == (96, 0)
        assert vs.Document(100, 100).rect(0, 0, 10, 10).center + (vs.inch(1), 0) == (101, 5)


class TestBareNumbers:
    def test_angle_numbers_are_degrees(self):
        assert str(vs.deg(10) + 5) == "15deg" and str(5 + vs.deg(10)) == "15deg"
        assert str(vs.deg(10) - 5) == "5deg" and str(15 - vs.deg(10)) == "5deg" and str(vs.deg(10) + "5") == "15deg"
        assert vs.deg(10) > 5 and 5 < vs.deg(10) and vs.deg(10) <= 10 and vs.turn(0.5) == 180

    def test_lengths_and_angles_do_not_mix(self):
        with pytest.raises(TypeError):
            vs.mm(1) + vs.deg(1)
        with pytest.raises(TypeError):
            vs.deg(1) + vs.mm(1)

    def test_zero_is_allowed(self):
        assert vs.mm(10) + 0 == vs.mm(10) and 0 + vs.mm(10) == vs.mm(10) and vs.mm(10) - 0 == vs.mm(10)
        assert 0 - vs.mm(10) == vs.mm(-10) and vs.mm(10) > 0 and 0 < vs.mm(10) and vs.mm(-1) < 0
        assert sum([vs.mm(1), vs.mm(2), vs.cm(1)]) == vs.mm(13)
        assert vs.deg(10) + 0 == vs.deg(10) and sum([vs.deg(10), vs.deg(20)]) == vs.deg(30)
        assert vs.deg(10) > 0 and 0 < vs.deg(10) and 0 - vs.deg(10) == vs.deg(-10)

    def test_scaling_by_numbers_stays(self):
        assert vs.mm(10) * 3 == vs.mm(30) and 3 * vs.mm(10) == vs.mm(30) and vs.mm(10) / 4 == vs.mm(2.5)
        assert vs.deg(10) * 3 == vs.deg(30) and vs.deg(30) / 3 == vs.deg(10)

    def test_numbers_where_a_unit_is_implied_still_work(self):
        assert vs.rect(0, 0, 4, 2).rotate(30).matrix == vs.rect(0, 0, 4, 2).rotate(vs.deg(30)).matrix
        assert vs.Length(5) + vs.px(1) == 6 and vs.mm(10) == vs.Length(10, "mm")


class TestDefaultUnit:
    def test_plain_numbers_are_user_units(self):
        assert str(vs.inch(1) + 96) == "2in" and str(96 + vs.inch(1)) == "2in"
        assert str(vs.inch(2) - 96) == "1in" and str(192 - vs.inch(1)) == "1in"
        assert str(vs.inch(1) + "96") == "2in"
        assert vs.inch(1) > 95 and 97 > vs.inch(1) and vs.inch(1) <= 96 and 96 >= vs.inch(1)
        assert vs.inch(1) == 96 and 96 == vs.inch(1)

    def test_default_changes_arithmetic_both_orders(self):
        with vs.units.default("mm"):
            assert vs.mm(10) + 5 == vs.mm(15) and str(5 + vs.cm(1)) == "1.5cm"
            assert str(vs.cm(1) - 5) == "0.5cm" and str(15 - vs.cm(1)) == "0.5cm"
            assert vs.inch(1) > 25 and 26 > vs.inch(1) and vs.mm(5) + "5" == vs.mm(10)
            assert vs.mm(5) == 5 and 5 == vs.mm(5) and vs.px(5) != 5
        assert vs.mm(5) != 5 and vs.px(5) == 5

    def test_nested_blocks_restore(self):
        with vs.units.default("mm"):
            with vs.units.default("in"):
                assert vs.mm(0) + 1 == vs.inch(1)
            assert vs.mm(0) + 1 == vs.mm(1)
        assert vs.px(0) + 1 == vs.px(1)

    def test_restores_after_error(self):
        with pytest.raises(RuntimeError), vs.units.default("cm"):
            raise RuntimeError
        assert vs.px(0) + 1 == vs.px(1)

    def test_process_wide_call(self):
        try:
            vs.units.default("mm")
            assert vs.mm(1) + 1 == vs.mm(2)
            with vs.units.default("cm"):
                assert vs.mm(1) + 1 == vs.mm(11)
            assert vs.mm(1) + 1 == vs.mm(2)
            seen = []
            thread = threading.Thread(target=lambda: seen.append(vs.mm(1) + 1))
            thread.start()
            thread.join()
            assert seen == [vs.mm(2)]
        finally:
            vs.units.default("")
        assert vs.px(1) + 1 == vs.px(2)

    def test_blocks_are_per_thread(self):
        seen = {}
        inside = threading.Event()
        done = threading.Event()

        def scoped():
            with vs.units.default("in"):
                inside.set()
                done.wait(5)
                seen["scoped"] = vs.px(0) + 1

        thread = threading.Thread(target=scoped)
        thread.start()
        inside.wait(5)
        seen["main"] = vs.px(0) + 1
        done.set()
        thread.join()
        assert seen == {"scoped": vs.px(96), "main": vs.px(1)}

    def test_relative_lengths_need_matching_default(self):
        with pytest.raises(Exception, match="em"):
            vs.em(1) + 5
        with vs.units.default("em"):
            assert vs.em(1) + 1 == vs.em(2)

    def test_bad_unit_raises(self):
        for units in [("furlongs per fortnight",), ("mm", "cm"), ("deg", "rad"), ()]:
            with pytest.raises(ValueError):
                vs.units.default(*units)

    def test_angle_default_and_both_at_once(self):
        with vs.units.default("rad"):
            assert vs.deg(0) + math.pi == vs.deg(180) and vs.deg(180) == math.pi and str(1 + vs.rad(1)) == "2rad"
            assert vs.mm(0) + 1 == vs.px(1)
        with vs.units.default("mm", "turn"):
            assert vs.cm(1) + 5 == vs.mm(15) and vs.deg(0) + 0.5 == vs.deg(180) and vs.deg(90) == 0.25
            with vs.units.default("in"):
                assert vs.mm(0) + 1 == vs.inch(1) and vs.deg(0) + 1 == vs.deg(360)
        assert vs.deg(10) + 5 == vs.deg(15)
        try:
            vs.units.default("cm", "rad")
            assert vs.mm(0) + 1 == vs.cm(1) and vs.deg(0) + 1 == vs.rad(1)
        finally:
            vs.units.default("", "deg")
        assert repr(vs.units.default("", "deg")) == "vs.units.default('', 'deg')"
