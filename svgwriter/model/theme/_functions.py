"""
The functions theme expressions may call: a fixed table of names mapped to explicit callables.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, TypeAlias

from ..color.color import Color, parse_color
from ._constants import CHANNEL_MAX, CONDITIONAL, DEGREES, MAX_ARGUMENTS, MAX_MAGNITUDE, MAX_ROUND_DIGITS, PLAIN_FUNCTIONS
from ._lexer import ExpressionError

__all__ = ["FUNCTIONS", "PLAIN_FUNCTIONS", "RENAMED", "Function", "Value", "arity", "current", "kind"]

Value: TypeAlias = "bool | int | float | str | Color"
"""What an expression produces: a condition, a number, text or a color."""


def kind(value: Value) -> str:
    """The name of a value's type in messages: condition, number, text or color."""
    if isinstance(value, bool):
        return "condition"
    if isinstance(value, (int, float)):
        return "number"
    return "color" if isinstance(value, Color) else "text"


def _color(args: Sequence[Value], index: int) -> Color:
    value = args[index]
    if isinstance(value, Color):
        return value
    if isinstance(value, str):
        try:
            return parse_color(value)
        except ValueError:
            pass
    raise ExpressionError(f"argument {index + 1} must be a color, got {kind(value)}")


def _number(args: Sequence[Value], index: int) -> float:
    value = args[index]
    if kind(value) != "number":
        raise ExpressionError(f"argument {index + 1} must be a number, got {kind(value)}")
    return value  # type: ignore[return-value]


def _fraction(args: Sequence[Value], index: int) -> float:
    value = _number(args, index)
    if not 0 <= value <= 1:
        raise ExpressionError(f"argument {index + 1} must be between 0 and 1, got {value:g}")
    return value


def _text(args: Sequence[Value], index: int) -> str:
    value = args[index]
    if kind(value) != "text":
        raise ExpressionError(f"argument {index + 1} must be text, got {kind(value)}")
    return value  # type: ignore[return-value]


def _numbers(args: Sequence[Value]) -> list[float]:
    return [_number(args, i) for i in range(len(args))]


def _mix(args: Sequence[Value]) -> Color:
    options: dict[str, object] = {}
    if len(args) > 2:
        options["weight"] = _fraction(args, 2)
    if len(args) > 3:
        options["space"] = _text(args, 3)
    if len(args) > 4:
        options["hue"] = _text(args, 4)
    return _color(args, 0).mix(_color(args, 1), **options)  # type: ignore[arg-type]


def _readable(args: Sequence[Value]) -> Color:
    return _color(args, 0).readable(*(_color(args, i) for i in range(1, len(args))))


def _clamp(args: Sequence[Value]) -> float:
    value, low, high = _numbers(args)
    if low > high:
        raise ExpressionError(f"the lower bound {low:g} is above the upper bound {high:g}")
    return min(max(value, low), high)


def _whole(rounding: Callable[[float], int]) -> Callable[[Sequence[Value]], Value]:
    def whole(args: Sequence[Value]) -> Value:
        return rounding(_number(args, 0))

    return whole


def _lerp(args: Sequence[Value]) -> float:
    start, end = _number(args, 0), _number(args, 1)
    return start + (end - start) * _fraction(args, 2)


def _pow(args: Sequence[Value]) -> float:
    base, exponent = _number(args, 0), _number(args, 1)
    if base == 0 and exponent < 0:
        raise ExpressionError("0 cannot be raised to a negative power")
    if base < 0 and exponent != int(exponent):
        raise ExpressionError("a negative number needs a whole exponent")
    try:
        result = float(base) ** exponent
    except OverflowError:
        raise ExpressionError(f"number too large; the limit is {MAX_MAGNITUDE:g}") from None
    if not abs(result) <= MAX_MAGNITUDE:
        raise ExpressionError(f"number too large; the limit is {MAX_MAGNITUDE:g}")
    return result


def _opacity(args: Sequence[Value]) -> Color:
    color = _color(args, 0)
    return color.with_alpha(color.a * _fraction(args, 1))


def _channel(args: Sequence[Value], index: int, low: float, high: float | None) -> float:
    value = _number(args, index)
    if value < low or (high is not None and value > high):
        bound = f"between {low:g} and {high:g}" if high is not None else f"at least {low:g}"
        raise ExpressionError(f"argument {index + 1} must be {bound}, got {value:g}")
    return value


def _alpha_of(args: Sequence[Value]) -> float:
    return _fraction(args, 3) if len(args) > 3 else 1.0


def _rgb(args: Sequence[Value]) -> Color:
    red, green, blue = (_channel(args, i, 0, CHANNEL_MAX) / CHANNEL_MAX for i in range(3))
    return Color(red, green, blue, _alpha_of(args))


def _hsl(args: Sequence[Value]) -> Color:
    return Color.from_hsl(_number(args, 0) % DEGREES, _fraction(args, 1), _fraction(args, 2), _alpha_of(args))


def _oklch(args: Sequence[Value]) -> Color:
    from ..color._space import css_space

    lightness, chroma = _fraction(args, 0), _channel(args, 1, 0, None)
    made = Color._single((lightness, chroma, _number(args, 2) % DEGREES), _alpha_of(args), css_space("oklch"))
    return made.to_gamut("srgb").to("srgb")  # type: ignore[no-any-return]


def _lightness(args: Sequence[Value]) -> Color:
    return _color(args, 0).with_lightness(_fraction(args, 1))


def _round(args: Sequence[Value]) -> float:
    if len(args) == 1:
        return round(_number(args, 0))
    digits = _number(args, 1)
    if digits != int(digits) or not 0 <= digits <= MAX_ROUND_DIGITS:
        raise ExpressionError(f"argument 2 must be a whole number from 0 to {MAX_ROUND_DIGITS}")
    return round(_number(args, 0), int(digits))


@dataclass(frozen=True)
class Function:
    """A callable of the expression language: how many arguments it takes and what it does."""

    minimum: int
    maximum: int
    call: Callable[[Sequence[Value]], Value]


FUNCTIONS: Final[Mapping[str, Function]] = MappingProxyType({
    "lighten": Function(2, 2, lambda a: _color(a, 0).lighten(_fraction(a, 1))),
    "darken": Function(2, 2, lambda a: _color(a, 0).darken(_fraction(a, 1))),
    "tint": Function(2, 2, lambda a: _color(a, 0).tint(_fraction(a, 1))),
    "shade": Function(2, 2, lambda a: _color(a, 0).shade(_fraction(a, 1))),
    "mix": Function(2, 4, _mix),
    "alpha": Function(2, 2, lambda a: _color(a, 0).with_alpha(_fraction(a, 1))),
    "saturate": Function(2, 2, lambda a: _color(a, 0).saturate(_fraction(a, 1))),
    "desaturate": Function(2, 2, lambda a: _color(a, 0).desaturate(_fraction(a, 1))),
    "hue_rotate": Function(2, 2, lambda a: _color(a, 0).hue_rotate(_number(a, 1))),
    "complement": Function(1, 1, lambda a: _color(a, 0).complement()),
    "grayscale": Function(1, 1, lambda a: _color(a, 0).grayscale()),
    "invert": Function(1, 1, lambda a: _color(a, 0).invert()),
    "luminance": Function(1, 1, lambda a: _color(a, 0).luminance),
    "contrast": Function(2, 2, lambda a: _color(a, 0).contrast(_color(a, 1))),
    "is_dark": Function(1, 1, lambda a: _color(a, 0).is_dark),
    "is_light": Function(1, 1, lambda a: _color(a, 0).is_light),
    "readable": Function(1, 3, _readable),
    "min": Function(1, MAX_ARGUMENTS, lambda a: min(_numbers(a))),
    "max": Function(1, MAX_ARGUMENTS, lambda a: max(_numbers(a))),
    "clamp": Function(3, 3, _clamp),
    "round": Function(1, 2, _round),
    "abs": Function(1, 1, lambda a: abs(_number(a, 0))),
    "floor": Function(1, 1, _whole(math.floor)),
    "ceil": Function(1, 1, _whole(math.ceil)),
    "lerp": Function(3, 3, _lerp),
    "pow": Function(2, 2, _pow),
    "opacity": Function(2, 2, _opacity),
    "lightness": Function(2, 2, _lightness),
    "rgb": Function(3, 4, _rgb),
    "hsl": Function(3, 4, _hsl),
    "oklch": Function(3, 4, _oklch),
})


RENAMED: Final[Mapping[str, str]] = MappingProxyType({"hue_shift": "hue_rotate"})
"""Function names of theme files written for earlier versions, read as their current names."""


def current(name: str) -> str:
    """*name*, or the current name of a function an earlier version called *name*."""
    return RENAMED.get(name, name)


def arity(name: str) -> tuple[int, int] | None:
    """The fewest and most arguments of function *name*, or None if there is no such function."""
    if name == CONDITIONAL:
        return (3, 3)
    function = FUNCTIONS.get(current(name))
    return None if function is None else (function.minimum, function.maximum)
