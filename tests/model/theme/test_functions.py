from __future__ import annotations

import pytest

import svgwriter as svg
from svgwriter.errors import ThemeError
from svgwriter.model.theme._expression import evaluate
from svgwriter.model.theme._lexer import tokenize

pytestmark = pytest.mark.pure

VALUES = {"dimensions.gap": 8, "dimensions.x": 128, "fonts.sizes.text": 14.0, "fonts.sizes.title": 24.0}


def value(expression: str) -> object:
    result = evaluate("=" + expression, VALUES.__getitem__, "test")
    return result.hex if isinstance(result, svg.Color) else result


@pytest.mark.parametrize(("expression", "expected"), [
    ("abs(-3)", 3),
    ("abs({dimensions.gap} - 12)", 4),
    ("abs(-2mm)", "2mm"),
    ("floor(2.7)", 2),
    ("ceil(2.1)", 3),
    ("floor(-0.5)", -1),
    ("floor({fonts.sizes.text} * 1.3)", 18),
    ("ceil(2.2mm)", "3mm"),
    ("lerp(8, 16, 0.25)", 10.0),
    ("lerp({fonts.sizes.text}, {fonts.sizes.title}, 0.5)", 19.0),
    ("lerp(1mm, 3mm, 0.5)", "2mm"),
    ("pow(1.25, 2)", 1.5625),
    ("pow(2, -1)", 0.5),
    ("opacity(#ff000080, 0.5)", "#ff000040"),
    ("opacity(red, 1)", "#ff0000"),
    ("lightness(#0f766e, 0.7)", "#58b0a7"),
    ("lightness(#3b82f6, 0.4)", "#003baa"),
    ("lightness(red, 1)", "#ffffff"),
    ("rgb(255, 0, {dimensions.x})", "#ff0080"),
    ("hsl(120, 1, 0.5)", "#00ff00"),
    ("oklch(0.7, 0.12, 250)", "#61a3e6"),
    ("rgb(255, 0, 0, 0.5)", "#ff000080"),
])
def test_examples(expression: str, expected: object) -> None:
    assert value(expression) == expected


def test_pow_type_scale() -> None:
    assert value("{fonts.sizes.text} * pow(1.2, 3)") == pytest.approx(24.192)


def test_floor_gives_a_whole_number() -> None:
    assert isinstance(value("floor(2.7)"), int)


@pytest.mark.parametrize(("expression", "message"), [
    ("abs(#fff)", "abs(): argument 1 must be a number, got color"),
    ("floor(#fff)", "floor(): argument 1 must be a number, got color"),
    ("lerp(0, 1, 1.5)", "lerp(): argument 3 must be between 0 and 1, got 1.5"),
    ("lerp(red, 1, 0.5)", "argument 1 must be a number, got color"),
    ("pow(0, -1)", "pow(): 0 cannot be raised to a negative power"),
    ("pow(-8, 0.5)", "pow(): a negative number needs a whole exponent"),
    ("pow(10, 7)", "number too large; the limit is 1e+06"),
    ("pow(2mm, 2)", "pow() takes plain numbers, not 'mm'"),
    ("2 ** 3", "the power operator ** is not supported; use pow(a, b)"),
    ("opacity(red, 2)", "argument 2 must be between 0 and 1, got 2"),
    ("opacity(3, 0.5)", "argument 1 must be a color, got number"),
    ("lightness(red, 1.2)", "argument 2 must be between 0 and 1, got 1.2"),
    ("lightness(3, 0.5)", "argument 1 must be a color"),
    ("rgb(300, 0, 0)", "rgb(): argument 1 must be between 0 and 255, got 300"),
    ("hsl({dimensions.x}, 50%, 50%)", "hsl(): takes plain numbers; write 0.5, not 50%"),
    ("rgb(1, {dimensions.x})", "rgb() takes 3 to 4 arguments, got 2"),
    ("rgb(1, 2, 3, 0.5, 1)", "rgb() takes 3 to 4 arguments, got 5"),
    ("oklch(0.5, -1, 0)", "oklch(): argument 2 must be at least 0, got -1"),
])
def test_errors(expression: str, message: str) -> None:
    with pytest.raises(ThemeError, match=message.replace("(", r"\(").replace(")", r"\)").replace("*", r"\*")
                       .replace("+", r"\+")):
        value(expression)


@pytest.mark.parametrize("text", ["rgb(255 0 0)", "oklch(0.7 0.1 30 / 50%)", "hsl(200, 40%, 50%)",
                                  "color(display-p3 1 0 0)", "oklch(0.7 0.1 30deg)"])
def test_css_color_text_stays_one_token(text: str) -> None:
    assert [token.kind for token in tokenize(text)] == ["color", "end"]


@pytest.mark.parametrize("text", ["rgb(255, 0, {palette.x})", "oklch(0.7, 0.1, 250)", "hsl(abs(-120), 1, 0.5)"])
def test_computed_colors_are_calls(text: str) -> None:
    assert [token.kind for token in tokenize(text)][:2] == ["name", "("]


def test_computed_color_in_a_theme() -> None:
    theme = svg.themes.get("default").replace(palette={"primary": "=hsl(200, 0.5, 0.4)"})
    assert theme.palette.primary.hex == svg.Color.from_hsl(200, 0.5, 0.4).hex


def test_with_lightness_range() -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        svg.Color.from_string("red").with_lightness(2)
