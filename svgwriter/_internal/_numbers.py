"""
Number formatting for attribute values.
"""

from __future__ import annotations

import math
from numbers import Real

from ._constants import DEFAULT_PRECISION, INDEFINITE, PERCENT

__all__ = ["clamp01", "format_number", "is_real", "number_values", "unit_fraction", "user_units"]


def format_number(value: float, precision: int = DEFAULT_PRECISION) -> str:
    """Format *value* with at most *precision* decimals and no trailing zeros."""
    if math.isinf(value):
        if value > 0:
            return INDEFINITE
        raise ValueError("negative infinity has no SVG representation")
    if math.isnan(value):
        raise ValueError("NaN has no SVG representation")
    if float(value).is_integer():
        return str(int(value))
    text = f"{value:.{precision}f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def clamp01(value: float) -> float:
    """*value* kept within 0 and 1.

    Examples
    --------
    >>> from svgwriter._internal._numbers import clamp01
    >>> clamp01(-0.5), clamp01(0.25), clamp01(3)
    (0.0, 0.25, 1.0)
    """
    return min(max(value, 0.0), 1.0)


def unit_fraction(text: object) -> float:
    """A number or percentage (``"0.5"``, ``"50%"``) as a fraction clamped to 0..1; ValueError when it is neither.

    Examples
    --------
    >>> from svgwriter._internal._numbers import unit_fraction
    >>> unit_fraction("50%"), unit_fraction(" 0.25 "), unit_fraction(7)
    (0.5, 0.25, 1.0)
    """
    token = str(text).strip()
    return clamp01(float(token[:-1]) / PERCENT if token.endswith("%") else float(token))


def number_values(value: object) -> list[float]:
    """Floats from an SVG number list: ``"1 2,3"``, a list or tuple of numbers, or None (empty).

    Examples
    --------
    >>> number_values("1 2,3.5"), number_values((1, 2)), number_values(None)
    ([1.0, 2.0, 3.5], [1.0, 2.0], [])
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [float(item) for item in value]
    return [float(item) for item in str(value).replace(",", " ").split()]


def is_real(value: object) -> bool:
    """Whether *value* is a real number and not a bool.

    Examples
    --------
    >>> from svgwriter._internal._numbers import is_real
    >>> is_real(2), is_real(0.5), is_real(True), is_real("2")
    (True, True, False, False)
    """
    return isinstance(value, Real) and not isinstance(value, bool)


def user_units(value: object, default: float = 0.0) -> float:
    """A length attribute value (``"2mm"``, ``"10"``, a number) in user units; *default* when it is None.

    Examples
    --------
    >>> from svgwriter._internal._numbers import user_units
    >>> user_units("10"), user_units(None, 3.0)
    (10.0, 3.0)
    """
    from ..model.units.lengths import Length

    return default if value is None else float(Length.from_string(value).to_user_units())
