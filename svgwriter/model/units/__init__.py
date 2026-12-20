"""
Lengths, angles and their units: ``svg.mm(5)``, ``5 * svg.inch``, ``svg.Length``, ``svg.Angle``, ``svg.types.Quantity``.

Units SVG has no suffix for (meters, feet, miles, ...) are written in the nearest SVG unit, so every value
converts back to SVG.
"""

from ._default import default
from ._factories import (
    AngleUnit,
    LengthUnit,
    angle,
    cm,
    deg,
    em,
    ex,
    ft,
    furlong,
    grad,
    inch,
    km,
    length,
    m,
    mi,
    mil,
    mm,
    nmi,
    pc,
    percent,
    pt,
    px,
    q,
    rad,
    turn,
    um,
    yd,
)
from .angles import Angle
from .lengths import Length, Unit
from .quantities import Quantity

__all__ = [
    "Angle",
    "AngleUnit",
    "Length",
    "LengthUnit",
    "Quantity",
    "Unit",
    "angle",
    "cm",
    "default",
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


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
