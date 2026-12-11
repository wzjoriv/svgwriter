"""
Unit factories: ``mm(5)``, ``5 * mm``, ``length(5, "mm")``, ``deg(30)``, ``angle(30, "degrees")``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast, overload

from .angles import Angle
from .lengths import Length, Unit
from .quantities import relative_error

if TYPE_CHECKING:
    import numpy as np

    from ...types import ArrayLike

__all__ = [
    "AngleUnit",
    "LengthUnit",
    "angle",
    "cm",
    "deg",
    "em",
    "ex",
    "ft",
    "furlong",
    "grad",
    "inch",
    "km",
    "length",
    "m",
    "mi",
    "mil",
    "mm",
    "nmi",
    "pc",
    "percent",
    "pt",
    "px",
    "q",
    "rad",
    "turn",
    "um",
    "yd",
]


def _is_array(value: object) -> bool:
    """Whether *value* holds several numbers: an ndarray, list or tuple."""
    if isinstance(value, (list, tuple)):
        return True
    return type(value).__module__ == "numpy" and getattr(value, "ndim", 0) > 0


def _scaled(values: object, factor: float) -> np.ndarray:
    import numpy as np

    return np.asarray(values, dtype=float) * factor


def length(value: float, unit: Unit | str = Unit.NONE) -> Length:
    """A length from a number and a unit, which may be spelled out.

    Parameters
    ----------
    value : float
        The magnitude.
    unit : Unit or str, optional
        ``"mm"``, ``"in"``, ``"millimetres"``, ``"inches"``, ``"m"``, ``"ft"``, ...;
        metres and feet are stored as millimetres and inches. Defaults to user units.

    Returns
    -------
    Length
        The length.

    Raises
    ------
    ValueError
        If the unit is unknown.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.length(2, "centimetres")), str(svg.length(0.5, "m"))
    ('2cm', '500mm')
    """
    return Length(float(value), unit)


def angle(value: float, unit: str = "deg") -> Angle:
    """An angle from a number and a unit, which may be spelled out.

    Parameters
    ----------
    value : float
        The magnitude.
    unit : str, optional
        ``"deg"``, ``"rad"``, ``"grad"``, ``"turn"`` or a name such as
        ``"degrees"``, ``"radians"``, ``"gon"``, ``"turns"``. Defaults to "deg".

    Returns
    -------
    Angle
        The angle.

    Raises
    ------
    ValueError
        If the unit is unknown.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.angle(0.25, "turns")), svg.angle(1, "radians").unit
    ('0.25turn', 'rad')
    """
    return Angle(float(value), unit)


@dataclass(frozen=True, eq=False, init=False, repr=False)  # frozen like its base, so type checkers accept it
class LengthUnit(Length):
    """One of a unit, usable as a length or as a factory: ``mm(5)``, ``5 * mm`` and ``height=inch``.

    A unit is a `Length` of 1 in that unit, so it goes anywhere a length does. Units SVG has no name
    for (metres, feet, miles...) are written in the nearest SVG unit.

    Parameters
    ----------
    unit : Unit or str
        The unit, by suffix or spelled out (``"mm"``, ``"miles"``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(5 * svg.mm), str(svg.inch(2) - 10 * svg.mm), str(svg.units.ft(1))
    ('5mm', '1.6063in', '12in')
    >>> svg.inch == 96, str(svg.units.mi(1))
    (True, '63360in')

    An array, list or tuple of numbers gives a float array in user units (pixels) instead, ready for
    point arrays, polylines and batches; ``em``, ``ex`` and ``percent`` need an element to resolve
    against, so they raise for arrays:

    >>> svg.inch([1, 2])
    array([ 96., 192.])
    >>> import numpy as np
    >>> np.array([0.0, 25.4]) * svg.mm
    array([ 0., 96.])
    """

    __slots__ = ()
    __array_ufunc__ = None

    def __init__(self, unit: Unit | str) -> None:
        super().__init__(1.0, unit)

    @overload
    def __call__(self, value: float) -> Length: ...

    @overload
    def __call__(self, value: ArrayLike) -> np.ndarray: ...

    def __call__(self, value: float | ArrayLike) -> Any:
        if _is_array(value):
            if not self.absolute:
                raise relative_error(self)
            return _scaled(value, self.to_user_units())
        return Length(float(cast(float, value)) * self.value, self.unit)

    def __mul__(self, other: object) -> Any:
        return self(other) if _is_array(other) else super().__mul__(other)

    __rmul__ = __mul__

    def __repr__(self) -> str:
        return f"LengthUnit({str(self.unit)!r})" if self.value == 1 else f"LengthUnit({self.value:g}{self.unit})"


@dataclass(frozen=True, eq=False, init=False, repr=False)  # frozen like its base, so type checkers accept it
class AngleUnit(Angle):
    """One of a unit, usable as an angle or as a factory: ``deg(30)``, ``30 * deg`` and ``rotate=turn``.

    Parameters
    ----------
    unit : str
        The unit, by suffix or spelled out (``"deg"``, ``"radians"``).

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(30 * svg.deg), str(svg.turn(0.5)), str(svg.turn)
    ('30deg', '0.5turn', '1turn')

    An array, list or tuple of numbers gives a float array in degrees, the unit every angle
    argument takes:

    >>> svg.turn([0.25, 0.5])
    array([ 90., 180.])
    >>> import numpy as np
    >>> np.array([0.0, np.pi]) * svg.rad
    array([  0., 180.])
    """

    __slots__ = ()
    __array_ufunc__ = None

    def __init__(self, unit: str) -> None:
        super().__init__(1.0, unit)

    @overload
    def __call__(self, value: float) -> Angle: ...

    @overload
    def __call__(self, value: ArrayLike) -> np.ndarray: ...

    def __call__(self, value: float | ArrayLike) -> Any:
        if _is_array(value):
            return _scaled(value, self.degrees)
        return Angle(float(cast(float, value)) * self.value, self.unit)

    def __mul__(self, other: object) -> Any:
        return self(other) if _is_array(other) else super().__mul__(other)

    __rmul__ = __mul__

    def __repr__(self) -> str:
        return f"AngleUnit({self.unit!r})"


px = LengthUnit(Unit.PX)
"""Pixels (user units): ``px(5)`` or ``5 * px``."""
pt = LengthUnit(Unit.PT)
"""Points, 72 per inch: ``pt(5)`` or ``5 * pt``."""
pc = LengthUnit(Unit.PC)
"""Picas, 6 per inch: ``pc(5)`` or ``5 * pc``."""
mm = LengthUnit(Unit.MM)
"""Millimetres: ``mm(5)`` or ``5 * mm``."""
q = LengthUnit(Unit.Q)
"""Quarter millimetres, written ``Q``: ``q(5)`` or ``5 * q``."""
cm = LengthUnit(Unit.CM)
"""Centimetres: ``cm(5)`` or ``5 * cm``."""
m = LengthUnit("m")
"""Metres, written as millimetres: ``m(1)`` is ``1000mm``."""
inch = LengthUnit(Unit.IN)
"""Inches: ``inch(5)`` or ``5 * inch``."""
ft = LengthUnit("ft")
"""Feet, written as inches: ``ft(1)`` is ``12in``."""
km = LengthUnit("km")
"""Kilometres, written as millimetres."""
um = LengthUnit("um")
"""Micrometres, written as millimetres."""
yd = LengthUnit("yd")
"""Yards, written as inches."""
mi = LengthUnit("mi")
"""Miles, written as inches."""
furlong = LengthUnit("furlong")
"""Furlongs (220 yards), written as inches."""
mil = LengthUnit("mil")
"""Thousandths of an inch (thou)."""
nmi = LengthUnit("nmi")
"""Nautical miles (1852 m), written as millimetres."""
em = LengthUnit(Unit.EM)
"""Font-size multiples: ``em(5)`` or ``5 * em``."""
ex = LengthUnit(Unit.EX)
"""x-height multiples: ``ex(5)`` or ``5 * ex``."""
percent = LengthUnit(Unit.PERCENT)
"""Percentages: ``percent(5)`` or ``5 * percent``."""

deg = AngleUnit("deg")
"""Degrees: ``deg(30)`` or ``30 * deg``."""
rad = AngleUnit("rad")
"""Radians: ``rad(1)`` or ``1 * rad``."""
grad = AngleUnit("grad")
"""Gradians, 400 per turn: ``grad(50)``."""
turn = AngleUnit("turn")
"""Full turns: ``turn(0.25)`` is 90 degrees."""
