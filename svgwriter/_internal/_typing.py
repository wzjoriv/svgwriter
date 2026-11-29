"""
Shared type aliases, type variables and version shims.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    Literal,
    NamedTuple,
    NewType,
    ParamSpec,
    TypeAlias,
    TypeVar,
)

if TYPE_CHECKING:  # type checkers know typing_extensions on every Python; it is not needed at run time
    from typing_extensions import NotRequired, Required, Self
elif sys.version_info >= (3, 11):
    from typing import NotRequired, Required, Self
else:

    class _Passthrough:
        """Runtime stand-in for typing forms missing on 3.10."""

        def __getitem__(self, item: Any) -> Any:
            return item

    Required = NotRequired = _Passthrough()
    Self = TypeVar("Self")

from ._stack import Stack

_T = TypeVar("_T")
Pair: TypeAlias = tuple[_T, _T]
Matrix6: TypeAlias = tuple[float, float, float, float, float, float]

__all__ = [
    "Align",
    "AttributeType",
    "AnyPath",
    "BlendModeName",
    "ElementId",
    "FillRule",
    "LengthAdjust",
    "LineCap",
    "LineJoin",
    "Matrix6",
    "N",
    "NotRequired",
    "Number",
    "Opacity",
    "P",
    "Pair",
    "Points",
    "R",
    "Required",
    "Self",
    "SpreadMethod",
    "Stack",
    "T",
    "TransformKind",
    "Units",
    "ValueRange",
]


class ValueRange(NamedTuple):
    """Inclusive bounds metadata for ``Annotated`` numbers."""

    low: float
    high: float


T = TypeVar("T")
R = TypeVar("R")
P = ParamSpec("P")
N = TypeVar("N", int, float)

Number: TypeAlias = int | float
AnyPath: TypeAlias = "str | os.PathLike[str]"
Points: TypeAlias = Iterable[tuple[float, float]]
Opacity = Annotated[float, ValueRange(0.0, 1.0)]
ElementId = NewType("ElementId", str)

LineCap = Literal["butt", "round", "square", "inherit"]
LineJoin = Literal["miter", "round", "bevel", "inherit"]
FillRule = Literal["nonzero", "evenodd", "inherit"]
Units = Literal["userSpaceOnUse", "objectBoundingBox"]
TransformKind = Literal["translate", "scale", "rotate", "skewX", "skewY"]
SpreadMethod = Literal["pad", "reflect", "repeat"]
BlendModeName = Literal[
    "normal", "multiply", "screen", "overlay", "darken", "lighten", "color-dodge", "color-burn", "hard-light",
    "soft-light", "difference", "exclusion", "hue", "saturation", "color", "luminosity",
]
LengthAdjust = Literal["spacing", "spacingAndGlyphs"]
AttributeType = Literal["CSS", "XML", "auto"]
Align = Literal[
    "none",
    "xMinYMin", "xMidYMin", "xMaxYMin",
    "xMinYMid", "xMidYMid", "xMaxYMid",
    "xMinYMax", "xMidYMax", "xMaxYMax",
]
