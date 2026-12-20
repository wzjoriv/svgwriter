"""
Lengths with units (``10``, ``2.5mm``, ``50%``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Final, overload

from ..._internal._constants import (
    CM_PER_INCH,
    DEFAULT_FONT_SIZE,
    DEFAULT_PRECISION,
    EX_PER_EM,
    MM_PER_INCH,
    PC_PER_INCH,
    PT_PER_INCH,
    PX_PER_INCH,
    Q_PER_INCH,
)
from ..._internal._enums import Keyword
from ..._internal._numbers import format_number
from ..._internal._pictured import Pictured
from ._constants import EQUAL_DIGITS, LENGTH_RE, LENGTH_SPELLINGS, LENGTH_UNITS
from ._default import default_unit
from .quantities import Quantity, relative_error

if TYPE_CHECKING:
    from ...types import AngleLike
    from ..transform.matrix import Point

__all__ = ["Length", "Unit"]


class Unit(Keyword):
    """Length units: SVG 1.1's plus CSS's ``Q`` (quarter millimeters).

    ``NONE`` (also ``USER``) means user units. ``PIXEL`` and ``INCH`` are
    aliases of ``PX`` and ``IN``. ``str(unit)`` gives the suffix as written in SVG.

    See Also
    --------
    Length : A value with a unit.

    Examples
    --------
    >>> from svgwriter.model.units import Unit
    >>> Unit("mm") is Unit.MM
    True
    >>> str(Unit.PERCENT)
    '%'
    """

    NONE = ""
    PX = "px"
    PT = "pt"
    PC = "pc"
    MM = "mm"
    CM = "cm"
    IN = "in"
    EM = "em"
    EX = "ex"
    PERCENT = "%"
    Q = "Q"
    USER = ""
    PIXEL = "px"
    INCH = "in"

    def __str__(self) -> str:
        return self.value


_ABSOLUTE_PER_INCH: Final = {
    Unit.IN: 1.0,
    Unit.PT: PT_PER_INCH,
    Unit.PC: PC_PER_INCH,
    Unit.MM: MM_PER_INCH,
    Unit.CM: CM_PER_INCH,
    Unit.Q: Q_PER_INCH,
}


@dataclass(frozen=True, slots=True, eq=False, init=False)
class Length(Pictured):
    """A number with an optional unit.

    The unit may be spelled out (``"millimetres"``, ``"inches"``); meters and
    feet are accepted too and stored as millimeters and inches, since SVG has
    no such units. Multiplying or dividing by other lengths and angles gives a
    `~svgwriter.model.units.quantities.Quantity` (an area, for instance) that turns
    back into a length when the dimensions cancel.

    Parameters
    ----------
    value : float or str
        The magnitude, or length text such as ``"10mm"``, ``"2.5in"`` or ``"50%"``.
    unit : Unit or str, optional
        The unit; ``Unit.NONE`` means user units. With text that has its own unit, leave it out.
        Defaults to ``Unit.NONE``.

    See Also
    --------
    Unit : The available units.

    Examples
    --------
    >>> from svgwriter.model.units import Length, Unit
    >>> str(Length(2.5, Unit.MM))
    '2.5mm'
    >>> Length.from_string("1in").to_user_units()
    96.0
    >>> str(Length(1.5, "metres")), str(Length(2, "ft"))
    ('1500mm', '24in')
    >>> Length(96) == 96, Length(1, "in") == 96, Length(1, "em") == 16
    (True, True, False)
    >>> Length("10mm") == Length(10, "mm"), str(Length("50%"))
    (True, '50%')
    """

    value: float
    unit: Unit = Unit.NONE

    def __svgwriter__(self) -> Any:
        """A ruler as long as the length (``doc.add(length)``, notebook display)."""
        from ..._internal._previews import length_picture

        return length_picture(self)

    def __init__(self, value: float | str, unit: Unit | str = Unit.NONE) -> None:
        if isinstance(value, str):
            parsed = _parse_cached(value)
            if unit not in (Unit.NONE, "") and parsed.unit is not Unit.NONE:
                raise ValueError(f"{value!r} already has a unit; leave the unit argument out")
            value = parsed.value
            unit = parsed.unit if unit in (Unit.NONE, "") else unit
        if not isinstance(unit, Unit):
            spelling = LENGTH_SPELLINGS.get(str(unit).lower())
            if spelling is None:
                raise ValueError(f"unknown length unit {unit!r}; use one of {', '.join(filter(None, LENGTH_UNITS))} "
                                 "or a spelled-out name (\"inches\", \"meters\", ...)")
            suffix, scale, _ = LENGTH_UNITS[spelling]
            value, unit = value * scale, Unit(suffix)
        object.__setattr__(self, "value", value)
        object.__setattr__(self, "unit", unit)

    @overload
    @classmethod
    def from_string(cls, text: str) -> Length: ...
    @overload
    @classmethod
    def from_string(cls, text: float) -> Length: ...
    @overload
    @classmethod
    def from_string(cls, text: Length) -> Length: ...
    @overload
    @classmethod
    def from_string(cls, text: object) -> Length: ...
    @classmethod
    def from_string(cls, text: object) -> Length:
        """Parse length text such as ``"12.5mm"``.

        Numbers become unitless lengths and `Length` values pass through unchanged.

        Parameters
        ----------
        text : str or float or Length
            The value to convert.

        Returns
        -------
        Length
            The parsed length.

        Raises
        ------
        ValueError
            If the text is not a valid length.
        TypeError
            If the value is an angle or another non-length quantity.

        Examples
        --------
        >>> from svgwriter.model.units import Length
        >>> Length.from_string("12.5mm")
        Length(value=12.5, unit=<Unit.MM: 'mm'>)
        >>> Length.from_string(3).value
        3.0
        """
        if isinstance(text, Length):
            return text
        if isinstance(text, (int, float)):
            return cls(float(text))
        if not isinstance(text, str):
            raise TypeError(f"needs a length, got {_dimension(text)}")
        return _parse_cached(text)

    def to_user_units(
        self,
        *,
        units_per_inch: float = PX_PER_INCH,
        font_size: float = DEFAULT_FONT_SIZE,
        reference: float | None = None,
    ) -> float:
        """Convert to user units (pixels).

        Absolute units use `units_per_inch`; ``em`` and ``ex`` use the font size.

        Parameters
        ----------
        units_per_inch : float, optional
            User units per inch for absolute units. Defaults to 96, as SVG defines.
        font_size : float, optional
            Font size in pixels for ``em`` and ``ex``. Defaults to the library default font size.
        reference : float, optional
            The length that ``100%`` resolves to. Defaults to None.

        Returns
        -------
        float
            The length in user units.

        Raises
        ------
        RelativeLengthError
            If the length is a percentage and no `reference` is given.

        Examples
        --------
        >>> from svgwriter.model.units import Length, Unit
        >>> Length(1, Unit.IN).to_user_units(units_per_inch=72)
        72.0
        >>> Length(50, Unit.PERCENT).to_user_units(reference=200)
        100.0
        """
        if self.unit in (Unit.NONE, Unit.PX):
            return self.value
        if self.unit is Unit.EM:
            return self.value * font_size
        if self.unit is Unit.EX:
            return self.value * font_size * EX_PER_EM
        if self.unit is Unit.PERCENT:
            if reference is None:
                from ..._internal._errors import RelativeLengthError

                raise RelativeLengthError(f"{self} needs a viewport to resolve against; add the element to a document "
                                          "with a width and height (or a viewBox), or give an absolute length")
            return self.value * reference / 100.0
        return self.value * units_per_inch / _ABSOLUTE_PER_INCH[self.unit]

    def svg_value(self, precision: int = DEFAULT_PRECISION) -> str:
        """Serialize the length as attribute text.

        Parameters
        ----------
        precision : int, optional
            Maximum number of decimal places. Defaults to the library default precision.

        Returns
        -------
        str
            The number followed by its unit.

        Examples
        --------
        >>> from svgwriter.model.units import Length, Unit
        >>> Length(1.23456, Unit.PX).svg_value(2)
        '1.23px'
        """
        return format_number(self.value, precision) + self.unit.value

    def __str__(self) -> str:
        return self.svg_value()

    def __float__(self) -> float:
        return self.to_user_units()

    @property
    def absolute(self) -> bool:
        """Whether the unit converts to user units without context (not ``em``, ``ex`` or ``%``)."""
        return self.unit is Unit.NONE or self.unit is Unit.PX or self.unit in _ABSOLUTE_PER_INCH

    def to(self, unit: Unit | str) -> Length:
        """The same length in another absolute unit.

        Parameters
        ----------
        unit : Unit or str
            Target unit (``"mm"``, ``"in"``, ``"px"``, ``""`` for user units, ...).

        Returns
        -------
        Length
            The converted length, at 96 user units per inch as SVG defines.

        Raises
        ------
        ValueError
            If either unit is relative (``em``, ``ex``, ``%``).

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.inch(1).to("mm")
        Length(value=25.4, unit=<Unit.MM: 'mm'>)
        """
        target = Length(0, unit).unit
        if target is self.unit:
            return self
        if not (self.absolute and Length(0, target).absolute):
            raise ValueError(f"cannot convert {self.unit.value or 'user units'} to {target.value or 'user units'}: "
                             "relative units need a font size or reference length")
        pixels = self.to_user_units()
        per_inch = _ABSOLUTE_PER_INCH.get(target)
        return Length(pixels if per_inch is None else pixels / PX_PER_INCH * per_inch, target)

    def _other(self, other: object, operation: str) -> Length:
        """*other* as a length in this length's unit, for addition and comparison.

        Plain numbers and unitless text are in the default unit (`svg.units.default`, user units unless set).
        """
        if not isinstance(other, (Length, int, float, str)) or isinstance(other, bool):
            raise TypeError(f"cannot {operation} {_dimension(other)} and a length")
        if isinstance(other, (int, float)):
            if other == 0:
                return Length(0.0, self.unit)
            value = Length(float(other), default_unit())
        else:
            value = Length.from_string(other)
            if value.unit is Unit.NONE and isinstance(other, str):
                value = Length(value.value, default_unit())
        if value.unit is self.unit:
            return value
        if self.absolute and value.absolute:
            return value.to(self.unit)
        raise relative_error(self if not self.absolute else value)

    def __add__(self, other: Length | float | str) -> Length:
        """``5mm + 1in``; the result keeps this unit, and a plain number is in the default unit (user units).

        The number may be on either side: ``5 + mm(10)`` is millimeters too. See `svg.units.default`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.mm(5) + "1in"), str(svg.inch(1) + 96), str(96 + svg.inch(1))
        ('30.4mm', '2in', '2in')
        """
        return Length(self.value + self._other(other, "add").value, self.unit)

    def __radd__(self, other: float) -> Length:
        return self + other

    def __sub__(self, other: Length | float | str) -> Length:
        return Length(self.value - self._other(other, "subtract").value, self.unit)

    def __rsub__(self, other: float) -> Length:
        return -self + other

    def __mul__(self, other: object) -> Any:
        """``length * number`` is a length; a length or angle factor gives a `Quantity` such as an area."""
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return Length(self.value * other, self.unit)
        return Quantity.of(self) * other

    __rmul__ = __mul__

    def __truediv__(self, other: object) -> Any:
        """``length / number`` is a length; ``length / length`` is their plain ratio."""
        if isinstance(other, (Length, str)):
            return self.value / self._other(other, "divide").value
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return Length(self.value / other, self.unit)
        return Quantity.of(self) / other

    def __rtruediv__(self, other: object) -> Any:
        return Quantity.of(other) / self

    def __pow__(self, power: int) -> Any:
        return Quantity.of(self) ** power

    def __round__(self, ndigits: int | None = None) -> Length:
        """``round(length, 2)``: the value rounded, in the same unit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(round(svg.mm(2.34567), 2)), str(round(svg.cm(2.6)))
        ('2.35mm', '3cm')
        """
        return Length(float(round(self.value, ndigits or 0)), self.unit)

    def __floordiv__(self, other: object) -> Any:
        """``length // length`` is a whole number of times it fits; ``length // number`` is a length.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.mm(10) // svg.cm(0.3), str(svg.mm(10) // 3)
        (3.0, '3mm')
        """
        if isinstance(other, (Length, str)):
            return self.value // self._other(other, "divide").value
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return Length(self.value // other, self.unit)
        return NotImplemented

    def __mod__(self, other: object) -> Any:
        """The remainder, in this unit: ``mm(10) % cm(0.3)`` is ``1mm``; ``mm(10) % 3`` is ``1mm``.

        A plain number divides the length, as in ``length / number``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.mm(10) % svg.mm(3)), str(svg.mm(10) % svg.cm(0.3)), str(svg.mm(10) % 4)
        ('1mm', '1mm', '2mm')
        """
        if isinstance(other, (Length, str)):
            return Length(self.value % self._other(other, "divide").value, self.unit)
        if isinstance(other, (int, float)) and not isinstance(other, bool):
            return Length(self.value % other, self.unit)
        return NotImplemented

    def __divmod__(self, other: object) -> Any:
        """``divmod(length, length)`` is (whole times, remainder); by a number, (length, length).

        Examples
        --------
        >>> import svgwriter as svg
        >>> times, rest = divmod(svg.mm(10), svg.mm(3))
        >>> times, str(rest)
        (3.0, '1mm')
        """
        quotient = self // other
        if quotient is NotImplemented:
            return NotImplemented
        return quotient, self % other

    def __matmul__(self, angle: AngleLike) -> Point:
        """``distance @ angle``: the point at that distance from the origin, in that direction.

        Plain numbers are degrees; positive angles turn from +x towards +y.

        Examples
        --------
        >>> import svgwriter as svg
        >>> p = svg.px(2) @ svg.deg(90)
        >>> round(p.x, 9), p.y
        (0.0, 2.0)
        """
        from ..transform.matrix import Point
        from .angles import Angle

        direction = Angle.from_string(angle)
        radius = self.to_user_units()
        return Point(radius * math.cos(direction.radians), radius * math.sin(direction.radians))

    def __neg__(self) -> Length:
        return Length(-self.value, self.unit)

    def __abs__(self) -> Length:
        return Length(abs(self.value), self.unit)

    def __eq__(self, other: object) -> bool:
        """Equal physical lengths; plain numbers are in the default unit, and relative units only equal themselves.

        Lengths are unhashable, since equality follows `svg.units.default`; key by ``length.to("px").value``.
        """
        if isinstance(other, bool) or not isinstance(other, (Length, int, float)):
            return NotImplemented
        right = other if isinstance(other, Length) else Length(float(other), default_unit())
        if self.absolute and right.absolute:
            return round(self.to_user_units(), EQUAL_DIGITS) == round(right.to_user_units(), EQUAL_DIGITS)
        return self.value == right.value and self.unit is right.unit

    __hash__ = None  # type: ignore[assignment]

    def __lt__(self, other: Length | float) -> bool:
        return self.value < self._other(other, "compare").value

    def __le__(self, other: Length | float) -> bool:
        return self.value <= self._other(other, "compare").value

    def __gt__(self, other: Length | float) -> bool:
        return self.value > self._other(other, "compare").value

    def __ge__(self, other: Length | float) -> bool:
        return self.value >= self._other(other, "compare").value


def _dimension(value: object) -> str:
    from .angles import Angle

    if isinstance(value, Quantity):
        return value.dimension
    return "angle" if isinstance(value, Angle) else type(value).__name__


@lru_cache(maxsize=512)
def _parse_cached(text: str) -> Length:
    match = LENGTH_RE.match(text)
    if match is None:
        raise ValueError(f"invalid length: {text!r}")
    number, unit = match.groups()
    return Length(float(number), unit or "")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
