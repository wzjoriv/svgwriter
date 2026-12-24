"""
Shared type aliases, type variables and version shims.
"""

from __future__ import annotations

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
    from typing_extensions import NotRequired, Required, Self, dataclass_transform
elif sys.version_info >= (3, 11):
    from typing import NotRequired, Required, Self, dataclass_transform
else:

    def dataclass_transform(**_: Any) -> Any:
        """Runtime stand-in for ``typing.dataclass_transform`` on 3.10: returns the function unchanged."""
        return lambda function: function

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
    "BinaryFormatName",
    "BlendModeName",
    "TurbulenceTypeName",
    "ColorMatrixTypeName",
    "TransferTypeName",
    "CompositeOperatorName",
    "MorphologyOperatorName",
    "EdgeModeName",
    "ChannelName",
    "Cap",
    "ElementId",
    "Fallback",
    "FillRule",
    "Join",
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
    "TextFormatName",
    "TransformKind",
    "CoordinateUnits",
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
Points: TypeAlias = Iterable[tuple[float, float]]
Opacity = Annotated[float, ValueRange(0.0, 1.0)]
ElementId = NewType("ElementId", str)

Cap = Literal["butt", "round", "square"]
Join = Literal["miter", "round", "bevel"]
LineCap = Literal[Cap, "inherit"]
LineJoin = Literal[Join, "inherit"]
FillRule = Literal["nonzero", "evenodd", "inherit"]
CoordinateUnits = Literal["userSpaceOnUse", "objectBoundingBox"]
TransformKind = Literal["translate", "scale", "rotate", "skewX", "skewY"]
SpreadMethod = Literal["pad", "reflect", "repeat"]
Fallback = Literal["image", "drop"]
BinaryFormatName = Literal["bmp", "docx", "emf", "eps", "fcm", "gif", "icns", "ico", "jpeg", "pdf", "png", "pnm", "pptx",
                           "svgz", "tiff", "webp", "xlsx"]
"""The built-in formats whose ``export`` is ``bytes``."""
TextFormatName = Literal["d2", "dot", "drawio", "dxf", "excalidraw", "gcode", "geojson", "hpgl", "html", "mermaid", "sprite",
                         "svg", "tikz", "wkt"]
"""The built-in formats whose ``export`` is ``str``."""
"""What a vector export does with filters and masks: draw a picture of the element, or drop the effect."""
BlendModeName = Literal[
    "normal", "multiply", "screen", "overlay", "darken", "lighten", "color-dodge", "color-burn", "hard-light",
    "soft-light", "difference", "exclusion", "hue", "saturation", "color", "luminosity",
    "color_dodge", "color_burn", "hard_light", "soft_light",
]
TurbulenceTypeName = Literal["turbulence", "fractalNoise", "fractal_noise"]
ColorMatrixTypeName = Literal["matrix", "saturate", "hueRotate", "hue_rotate", "luminanceToAlpha", "luminance_to_alpha"]
TransferTypeName = Literal["identity", "table", "discrete", "linear", "gamma"]
CompositeOperatorName = Literal["over", "in", "out", "atop", "xor", "arithmetic"]
MorphologyOperatorName = Literal["erode", "dilate"]
EdgeModeName = Literal["duplicate", "wrap", "none"]
ChannelName = Literal["R", "G", "B", "A", "r", "g", "b", "a"]
LengthAdjust = Literal["spacing", "spacingAndGlyphs"]
AttributeType = Literal["CSS", "XML", "auto"]
Align = Literal[
    "none",
    "xMinYMin", "xMidYMin", "xMaxYMin",
    "xMinYMid", "xMidYMid", "xMaxYMid",
    "xMinYMax", "xMidYMax", "xMaxYMax",
]
