"""The shared wording of error messages: did-you-mean hints, lists of choices and counted nouns."""

import pytest

import vecscript as vs
from vecscript._internal._messages import UnknownValueError, count, one_of, suggest


@pytest.mark.parametrize(("number", "expected"), [(0, "0 sheets"), (1, "1 sheet"), (2, "2 sheets")])
def test_count_agrees_with_its_number(number: int, expected: str) -> None:
    assert count(number, "sheet") == expected


def test_one_of_and_suggest() -> None:
    assert one_of(["a"]) == "'a'" and one_of(["a", "b"]) == "'a' or 'b'" and one_of("abc") == "'a', 'b' or 'c'"
    assert suggest("cener", ["center", "end"]) == "; did you mean 'center'?" and suggest("zzz", ["center"]) == ""


ROLES = ["chart.axis", "chart.band", "chart.value", "chart.edge", "chart.grid", "card", "label", "map.label",
         "map.contour.label", "line", "ui.line", "frame", "frame.size"]


@pytest.mark.parametrize(("typed", "offered"), [
    ("chart.axs", ["chart.axis"]),
    ("chart.edg", ["chart.edge"]),
    ("chart.grid.lne", ["chart.grid"]),
    ("frame.sise", ["frame.size", "frame"]),
    ("map.labl", ["map.label", "label", "map.contour.label"]),
    ("labl", ["label", "map.label"]),
    ("crad", ["card"]),
])
def test_dotted_names_suggest_by_what_follows_their_shared_group(typed: str, offered: list[str]) -> None:
    assert suggest(typed, ROLES) == f"; did you mean {' or '.join(map(repr, offered))}?"


def test_a_suggestion_never_offers_the_name_itself_or_a_name_twice() -> None:
    assert suggest("chart.axs", ["chart.axis", "chart.axis", "chart.axs"]) == "; did you mean 'chart.axis'?"


def test_unknown_value_error_works_out_its_hint_when_shown() -> None:
    error = UnknownValueError("unknown color 'tomatoe'", "tomatoe", ["tomato"], "; use a name")
    assert isinstance(error, ValueError) and error.args == ("unknown color 'tomatoe'",)
    assert str(error) == "unknown color 'tomatoe'; did you mean 'tomato'?"
    assert str(UnknownValueError("unknown color 'q'", "q", ["tomato"], "; use a name")) == "unknown color 'q'; use a name"


@pytest.mark.parametrize(("make", "message"), [
    (lambda: vs.charts.Bar([1, 2], labels=["a"]), r"has 2 values per series but 1 label$"),
    (lambda: vs.charts.Scatter([1], [1, 2]), r"has 1 x value but 2 y values$"),
    (lambda: vs.VStack(padding=(1, 2, 3)).bbox, r"not 3 values$"),
], ids=["bar", "scatter", "padding"])
def test_counted_nouns_in_messages(make, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()
