import pytest

import svgwriter as svg
from svgwriter.errors import RelativeLengthError


class TestLengthText:
    def test_text_parses_like_attribute_strings(self):
        assert svg.Length("10mm") == svg.mm(10) and svg.Length("10mm").unit is svg.units.Unit.MM
        assert str(svg.Length("2.5in")) == "2.5in" and str(svg.Length("50%")) == "50%"
        assert svg.Length("7") == 7 and svg.Length(" 3 cm ") == svg.cm(3)

    def test_text_with_a_unit_takes_no_second_unit(self):
        assert svg.Length("5", "mm") == svg.mm(5)
        with pytest.raises(ValueError, match="already has a unit"):
            svg.Length("5mm", "cm")
        with pytest.raises(ValueError, match="invalid length"):
            svg.Length("ten")


class TestQuantityUnits:
    def test_power_is_in_the_labelled_unit(self):
        area = svg.mm(2) ** 2
        assert area.value == pytest.approx(4) and str(area) == "4mm²"
        assert (svg.inch(2) ** 3).value == pytest.approx(8)

    def test_products_and_quotients_keep_the_first_unit(self):
        area = svg.mm(3) * svg.cm(2)
        assert area.value == pytest.approx(60) and str(area) == "60mm²"
        assert area / svg.cm(2) == svg.mm(3)
        assert (area / svg.mm(4)).value == pytest.approx(15)

    def test_angles_keep_their_unit(self):
        rate = svg.deg(90) / svg.mm(10)
        assert rate.value == pytest.approx(9) and str(rate) == "9mm⁻¹·deg"
        assert rate * svg.mm(5) == svg.deg(45)
        turn = svg.turn(0.5) * svg.mm(2)
        assert turn.value == pytest.approx(1) and str(turn) == "1mm·turn"

    def test_sums_convert_into_the_first_unit(self):
        total = svg.mm(1) ** 2 + svg.cm(1) ** 2
        assert total.value == pytest.approx(101) and str(total) == "101mm²"
        assert svg.mm(1) ** 2 < svg.cm(1) ** 2

    def test_bare_quantity_is_in_user_units(self):
        assert (svg.px(3) * svg.px(2)).value == 6 and (2 / svg.mm(4)).value == pytest.approx(0.5)


class TestRemainders:
    def test_round_keeps_the_unit(self):
        assert str(round(svg.mm(2.3456), 2)) == "2.35mm" and str(round(svg.cm(2.6))) == "3cm"
        assert str(round(svg.deg(12.34), 1)) == "12.3deg"

    def test_mod_and_floordiv_between_lengths(self):
        assert svg.mm(10) % svg.mm(3) == svg.mm(1)
        assert svg.mm(10) % svg.cm(0.3) == svg.mm(1)
        assert svg.mm(10) // svg.cm(0.3) == 3 and isinstance(svg.mm(10) // svg.mm(3), float)
        assert divmod(svg.mm(10), svg.mm(3)) == (3, svg.mm(1))
        assert svg.inch(1) % svg.mm(10) == svg.inch(1) - svg.inch(1) // svg.mm(10) * svg.mm(10)

    def test_numbers_divide_the_length(self):
        assert svg.mm(10) // 3 == svg.mm(3) and svg.mm(10) % 4 == svg.mm(2)
        assert divmod(svg.mm(10), 4) == (svg.mm(2), svg.mm(2))
        assert isinstance(svg.mm(10) // 3, svg.Length)

    def test_other_types_are_refused(self):
        with pytest.raises(TypeError):
            svg.mm(10) % svg.deg(3)
        with pytest.raises(TypeError):
            svg.mm(10) // None

    def test_angles(self):
        assert svg.deg(370) % svg.deg(360) == svg.deg(10) and svg.deg(370) // svg.deg(360) == 1
        assert svg.turn(1.25) % svg.deg(180) == svg.turn(0.25)
        assert divmod(svg.deg(370), 360) == (svg.deg(1), svg.deg(10))
        assert svg.deg(-10) % svg.deg(360) == svg.deg(350)


class TestRelativeMixing:
    @pytest.mark.parametrize("make", [
        lambda: svg.mm(1) + svg.em(2),
        lambda: svg.Length("2em") + svg.mm(1),
        lambda: svg.mm(1) - "50%",
        lambda: svg.mm(1) * svg.Length("2em"),
        lambda: svg.mm(1) / svg.Length("2em"),
        lambda: svg.mm(1) % svg.em(2),
        lambda: svg.mm(1) < svg.percent(5),
    ])
    def test_clear_error(self, make):
        with pytest.raises(RelativeLengthError, match="needs an element to resolve against"):
            make()

    def test_same_relative_unit_still_combines(self):
        assert svg.em(2) + svg.em(1) == svg.em(3)


class TestPointLengths:
    def test_millimetre_page_adds_millimetres(self):
        rect = svg.Document(size="a4").rect(10, 10, 20, 20)
        assert rect.center + (svg.mm(1), svg.mm(2)) == (21, 22)
        assert rect.center - (svg.mm(1), 0) == (19, 20)
        assert (svg.mm(1), svg.mm(1)) + rect.center == (21, 21)

    def test_plain_numbers_and_unpaged_points_stay_user_units(self):
        rect = svg.Document(size="a4").rect(10, 10, 20, 20)
        assert rect.center + (1, 2) == (21, 22)
        assert svg.Point(0, 0) + (svg.inch(1), 0) == (96, 0)
        assert svg.Document(100, 100).rect(0, 0, 10, 10).center + (svg.inch(1), 0) == (101, 5)


class TestBareNumbers:
    @pytest.mark.parametrize("make", [
        lambda: svg.mm(10) + 5, lambda: 5 + svg.mm(10), lambda: svg.mm(10) - 5, lambda: 5 - svg.mm(10),
        lambda: svg.mm(10) > 5, lambda: 5 > svg.mm(10), lambda: svg.mm(10) <= 5, lambda: 5 <= svg.mm(10),
        lambda: svg.mm(10) + "5", lambda: svg.deg(10) + 5, lambda: 5 + svg.deg(10), lambda: svg.deg(10) - 5,
        lambda: 5 - svg.deg(10), lambda: svg.deg(10) < 5, lambda: 5 < svg.deg(10), lambda: svg.deg(10) + "5",
    ])
    def test_nonzero_number_is_ambiguous(self, make):
        with pytest.raises(TypeError, match="ambiguous unit"):
            make()

    def test_message_says_how_to_write_it(self):
        with pytest.raises(TypeError, match=r"5 has an ambiguous unit: write svg.mm\(5\), 5 \* svg.px, or '5mm'"):
            svg.mm(10) + 5
        with pytest.raises(TypeError, match=r"svg.deg\(5\)"):
            svg.deg(10) + 5

    def test_zero_is_allowed(self):
        assert svg.mm(10) + 0 == svg.mm(10) and 0 + svg.mm(10) == svg.mm(10) and svg.mm(10) - 0 == svg.mm(10)
        assert 0 - svg.mm(10) == svg.mm(-10) and svg.mm(10) > 0 and 0 < svg.mm(10) and svg.mm(-1) < 0
        assert sum([svg.mm(1), svg.mm(2), svg.cm(1)]) == svg.mm(13)
        assert svg.deg(10) + 0 == svg.deg(10) and sum([svg.deg(10), svg.deg(20)]) == svg.deg(30)
        assert svg.deg(10) > 0 and 0 < svg.deg(10) and 0 - svg.deg(10) == svg.deg(-10)

    def test_scaling_by_numbers_stays(self):
        assert svg.mm(10) * 3 == svg.mm(30) and 3 * svg.mm(10) == svg.mm(30) and svg.mm(10) / 4 == svg.mm(2.5)
        assert svg.deg(10) * 3 == svg.deg(30) and svg.deg(30) / 3 == svg.deg(10)

    def test_numbers_where_a_unit_is_implied_still_work(self):
        assert svg.rect(0, 0, 4, 2).rotate(30).matrix == svg.rect(0, 0, 4, 2).rotate(svg.deg(30)).matrix
        assert svg.Length(5) + svg.px(1) == 6 and svg.mm(10) == svg.Length(10, "mm")
