"""
Angles with units: degrees, radians, gradians and turns, converted and combined freely.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ..._internal._constants import DEFAULT_PRECISION
from ..._internal._numbers import format_number
from ..._internal._pictured import Pictured
from ._constants import (
    ANGLE_RE,
    ANGLE_SPELLINGS,
    ANGLE_UNITS,
    DEGREES_PER,
    EQUAL_DIGITS,
    FULL_TURN_DEGREES,
    HALF_TURN_DEGREES,
)
from ._default import default_angle_unit
from .quantities import Quantity

if TYPE_CHECKING:
    from ...types import AngleLike, TurnDirection
    from .lengths import Length

__all__ = ["Angle"]


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


@dataclass(frozen=True, slots=True, eq=False)
class Angle(Pictured):
    """An angle with a unit; ``float(angle)`` is degrees, as every svgwriter rotation expects.

    Any two angles add, subtract and compare whatever their units; a plain number there is in the
    default angle unit, degrees unless `svg.units.default` changes it (rotations given a bare number
    always read degrees, as in SVG). Angles are unhashable. Positive angles turn from +x towards
    +y, which is clockwise on screen. Multiplying or dividing by lengths and
    angles gives a `~svgwriter.model.units.quantities.Quantity`.

    Parameters
    ----------
    value : float
        The magnitude.
    unit : str, optional
        ``"deg"``, ``"rad"``, ``"grad"`` or ``"turn"``, or a spelled-out name
        (``"degrees"``, ``"radians"``, ``"gon"``, ``"turns"``, ...). Units an angle doesn't keep
        (``"arcmin"``, ``"arcsec"``, ``"mrad"``, ``"right"``, ...) become degrees or radians. Defaults to "deg".

    Examples
    --------
    >>> import svgwriter as svg
    >>> float(svg.turn(0.25)), str(svg.rad(1) + svg.deg(30))
    (90.0, '1.5236rad')
    >>> svg.rect(0, 0, 4, 2).rotate(svg.rad(math.pi / 2)).matrix.decompose().angle
    90.0
    >>> str(Angle(2, "radians")), str(Angle.from_string("30'"))
    ('2rad', '0.5deg')
    """

    value: float
    unit: str = "deg"

    def __svgwriter__(self) -> Any:
        """An arc through the angle (``doc.add(angle)``, notebook display)."""
        from ..._internal._previews import angle_picture

        return angle_picture(self)

    def __post_init__(self) -> None:
        spelling = ANGLE_SPELLINGS.get(str(self.unit).lower())
        if spelling is None:
            raise ValueError(f"unknown angle unit {self.unit!r}; use one of {', '.join(ANGLE_UNITS)} or a "
                             "spelled-out name (\"degrees\", \"radians\", ...)")
        unit, scale, _ = ANGLE_UNITS[spelling]
        if scale != 1.0:
            object.__setattr__(self, "value", self.value * scale)
        object.__setattr__(self, "unit", unit)

    @classmethod
    def from_string(cls, text: str | float | Angle) -> Angle:
        """An angle from ``"45deg"``, ``"1.2rad"``, ``"0.5turn"``, a number (degrees) or an angle.

        Parameters
        ----------
        text : str, float or Angle
            The value.

        Returns
        -------
        Angle
            The parsed angle.

        Raises
        ------
        ValueError
            If the text is not an angle.
        TypeError
            If the value is a length or another non-angle quantity.

        Examples
        --------
        >>> Angle.from_string("0.5turn").degrees
        180.0
        """
        if isinstance(text, Angle):
            return text
        if _number(text):
            return cls(float(text))  # type: ignore[arg-type]
        if not isinstance(text, str):
            dimension = text.dimension if isinstance(text, Quantity) else "length"
            raise TypeError(f"needs an angle, got {dimension}")
        match = ANGLE_RE.match(text)
        if match is None:
            raise ValueError(f"invalid angle: {text!r}")
        return cls(float(match.group(1)), match.group(2) or "deg")

    @property
    def degrees(self) -> float:
        """The angle in degrees."""
        return self.value * DEGREES_PER[self.unit]

    @property
    def radians(self) -> float:
        """The angle in radians."""
        return math.radians(self.degrees)

    def to(self, unit: str) -> Angle:
        """The same angle in another unit.

        Parameters
        ----------
        unit : str
            ``"deg"``, ``"rad"``, ``"grad"``, ``"turn"`` or a spelled-out name (``"degrees"``).

        Returns
        -------
        Angle
            An equal angle measured in *unit*.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.deg(180).to("turn"))
        '0.5turn'
        """
        unit = Angle(0, unit).unit
        return Angle(self.degrees / DEGREES_PER[unit], unit)

    def _degrees_as_self(self, degrees: float) -> Angle:
        return Angle(degrees / DEGREES_PER[self.unit], self.unit)

    def wrap(self) -> Angle:
        """The same direction within one turn, from 0 up to (not including) a full turn.

        Returns
        -------
        Angle
            The wrapped angle, in this angle's unit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.deg(-90).wrap()), str(svg.turn(1.25).wrap())
        ('270deg', '0.25turn')
        """
        return self._degrees_as_self(self.degrees % FULL_TURN_DEGREES)

    def difference(self, other: AngleLike, *, direction: TurnDirection = "shorter") -> Angle:
        """The turn from this angle to *other*, the short way round unless a direction is given.

        Parameters
        ----------
        other : Angle or float
            The target angle; numbers are degrees.
        direction : {"shorter", "clockwise", "counterclockwise"}, optional
            ``"shorter"`` takes the shorter arc (at most half a turn either way);
            ``"counterclockwise"`` turns counter-clockwise on screen (negative angles) and
            ``"clockwise"`` clockwise (positive angles). Defaults to ``"shorter"``.

        Returns
        -------
        Angle
            The signed turn, in this angle's unit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.deg(350).difference(10)), str(svg.deg(350).difference(10, direction="counterclockwise"))
        ('20deg', '-340deg')
        """
        turn = (Angle.from_string(other).degrees - self.degrees) % FULL_TURN_DEGREES
        if direction == "shorter":
            turn = turn - FULL_TURN_DEGREES if turn > HALF_TURN_DEGREES else turn
        elif direction == "counterclockwise":
            turn = turn - FULL_TURN_DEGREES if turn else 0.0
        return self._degrees_as_self(turn)

    def interpolate(self, other: AngleLike, t: float, *, direction: TurnDirection = "shorter") -> Angle:
        """The angle a fraction *t* of the way to *other*, turning as `difference` does.

        Parameters
        ----------
        other : Angle or float
            The end angle; numbers are degrees.
        t : float
            0 gives this angle, 1 gives *other* (as the same direction).
        direction : {"shorter", "clockwise", "counterclockwise"}, optional
            Turning direction, as in `difference`. Defaults to ``"shorter"``.

        Returns
        -------
        Angle
            The blended angle, in this angle's unit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.deg(350).interpolate(10, 0.5))
        '360deg'
        """
        return self + self.difference(other, direction=direction) * t

    def clamp(self, low: AngleLike, high: AngleLike, *, circular: bool = False) -> Angle:
        """This angle limited to the range from *low* to *high*.

        Parameters
        ----------
        low, high : Angle or float
            The limits; numbers are degrees.
        circular : bool, optional
            Treat the range as the arc swept clockwise from *low* to *high*,
            so directions are compared modulo a turn and an angle outside snaps
            to the nearer end. Defaults to False (plain numeric clamping).

        Returns
        -------
        Angle
            The limited angle, in this angle's unit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.deg(100).clamp(0, 90)), str(svg.deg(5).clamp(350, 20, circular=True))
        ('90deg', '5deg')
        >>> str(svg.deg(100).clamp(350, 20, circular=True))
        '20deg'
        """
        start, end = Angle.from_string(low), Angle.from_string(high)
        if not circular:
            return self._degrees_as_self(min(max(self.degrees, start.degrees), end.degrees))
        width = start.difference(end, direction="clockwise").degrees
        if start.difference(self, direction="clockwise").degrees <= width:
            return self
        before, after = abs(self.difference(start).degrees), abs(self.difference(end).degrees)
        return start.to(self.unit) if before < after else end.to(self.unit)

    def sin(self) -> float:
        """The sine of this angle.

        Examples
        --------
        >>> import svgwriter as svg
        >>> round(svg.deg(90).sin(), 6)
        1.0
        """
        return math.sin(self.radians)

    def cos(self) -> float:
        """The cosine of this angle.

        Examples
        --------
        >>> import svgwriter as svg
        >>> round(svg.deg(90).cos(), 6)
        0.0
        """
        return math.cos(self.radians)

    def tan(self) -> float:
        """The tangent of this angle.

        Examples
        --------
        >>> import svgwriter as svg
        >>> round(svg.deg(45).tan(), 6)
        1.0
        """
        return math.tan(self.radians)

    def arc_length(self, radius: Length | float) -> Length:
        """Length of the arc this angle sweeps on a circle of *radius*.

        Parameters
        ----------
        radius : Length or float
            The radius; numbers are user units.

        Returns
        -------
        Length
            The arc length, in the radius's unit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.turn(0.5).arc_length(svg.mm(10)))
        '31.4159mm'
        """
        from .lengths import Length

        return Length.from_string(radius) * abs(self.radians)

    def _value(self, other: object) -> float:
        """*other* in this angle's unit; plain numbers and unitless text are in the default angle unit."""
        if isinstance(other, bool) or not isinstance(other, (Angle, int, float, str)):
            raise TypeError(f"cannot combine an angle and {type(other).__name__}")
        if _number(other):
            if other == 0:
                return 0.0
            parsed = Angle(float(other), default_angle_unit())  # type: ignore[arg-type]
        else:
            parsed = Angle.from_string(other)
            if isinstance(other, str) and ANGLE_RE.match(other).group(2) is None:  # type: ignore[union-attr]
                parsed = Angle(parsed.value, default_angle_unit())
        return parsed.degrees / DEGREES_PER[self.unit]

    def __add__(self, other: AngleLike) -> Angle:
        return Angle(self.value + self._value(other), self.unit)

    __radd__ = __add__

    def __sub__(self, other: AngleLike) -> Angle:
        return Angle(self.value - self._value(other), self.unit)

    def __rsub__(self, other: float) -> Angle:
        return Angle(self._value(other) - self.value, self.unit)

    def __mul__(self, other: object) -> Any:
        """``angle * number`` is an angle; a length or angle factor gives a `Quantity`."""
        if _number(other):
            return Angle(self.value * other, self.unit)  # type: ignore[operator]
        return Quantity.of(self) * other

    __rmul__ = __mul__

    def __truediv__(self, other: object) -> Any:
        """``angle / number`` is an angle; ``angle / angle`` is their plain ratio."""
        if isinstance(other, Angle):
            return self.degrees / other.degrees
        if _number(other):
            return Angle(self.value / other, self.unit)  # type: ignore[operator]
        return Quantity.of(self) / other

    def __rtruediv__(self, other: object) -> Any:
        return Quantity.of(other) / self

    def __pow__(self, power: int) -> Any:
        return Quantity.of(self) ** power

    def __round__(self, ndigits: int | None = None) -> Angle:
        """``round(angle, 2)``: the value rounded, in the same unit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(round(svg.deg(12.3456), 1))
        '12.3deg'
        """
        return Angle(float(round(self.value, ndigits or 0)), self.unit)

    def __floordiv__(self, other: object) -> Any:
        """``angle // angle`` is a whole number of times it fits; ``angle // number`` is an angle.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.deg(370) // svg.deg(360), str(svg.deg(370) // 3)
        (1.0, '123deg')
        """
        if isinstance(other, (Angle, str)):
            return self.value // self._value(other)
        if _number(other):
            return Angle(self.value // other, self.unit)  # type: ignore[operator]
        return NotImplemented

    def __mod__(self, other: object) -> Any:
        """The remainder, in this unit: ``deg(370) % deg(360)`` is ``10deg``.

        A plain number divides the angle, as in ``angle / number``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.deg(370) % svg.deg(360)), str(svg.turn(1.25) % svg.deg(180))
        ('10deg', '0.25turn')
        """
        if isinstance(other, (Angle, str)):
            return Angle(self.value % self._value(other), self.unit)
        if _number(other):
            return Angle(self.value % other, self.unit)  # type: ignore[operator]
        return NotImplemented

    def __divmod__(self, other: object) -> Any:
        """``divmod(angle, angle)`` is (whole times, remainder); by a number, (angle, angle).

        Examples
        --------
        >>> import svgwriter as svg
        >>> times, rest = divmod(svg.deg(370), svg.deg(360))
        >>> times, str(rest)
        (1.0, '10deg')
        """
        quotient = self // other
        if quotient is NotImplemented:
            return NotImplemented
        return quotient, self % other

    def __neg__(self) -> Angle:
        return Angle(-self.value, self.unit)

    def __abs__(self) -> Angle:
        return Angle(abs(self.value), self.unit)

    def __float__(self) -> float:
        return self.degrees

    def __eq__(self, other: object) -> bool:
        """Equal turns of any unit; plain numbers are in the default angle unit (degrees).

        Angles are unhashable, since equality follows `svg.units.default`; key by ``angle.degrees``.
        """
        if isinstance(other, bool) or not isinstance(other, (Angle, int, float)):
            return NotImplemented
        return round(self.degrees, EQUAL_DIGITS) == round(self._value(other) * DEGREES_PER[self.unit], EQUAL_DIGITS)

    __hash__ = None  # type: ignore[assignment]

    def __lt__(self, other: AngleLike) -> bool:
        return self.value < self._value(other)

    def __le__(self, other: AngleLike) -> bool:
        return self.value <= self._value(other)

    def __gt__(self, other: AngleLike) -> bool:
        return self.value > self._value(other)

    def __ge__(self, other: AngleLike) -> bool:
        return self.value >= self._value(other)

    def svg_value(self, precision: int = DEFAULT_PRECISION) -> str:
        """The angle as SVG writes it: degrees, without a unit.

        Parameters
        ----------
        precision : int, optional
            Most decimal places written. Defaults to 4.

        Returns
        -------
        str
            The degrees as text.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.turn(0.25).svg_value()
        '90'
        """
        return format_number(self.degrees, precision)

    def __str__(self) -> str:
        return format_number(self.value, DEFAULT_PRECISION) + self.unit


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
