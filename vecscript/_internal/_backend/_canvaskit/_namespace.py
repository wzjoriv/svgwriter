"""
The skia-shaped namespace over CanvasKit that ``sk`` is bound to in the browser.
"""

from __future__ import annotations

from typing import Any, Final

from .._names import GEOMETRY_NAMES, PAINT_NAMES, PIXEL_NAMES, TEXT_NAMES
from ._blob import RSXform, TextBlob, TextBlobBuilder
from ._canvas import PictureRecorder, Surface
from ._effects import DashPathEffect, DiscretePathEffect, Path1DPathEffect
from ._image_filters import ImageFilters, PerlinNoiseShader, RuntimeEffect, TableColorFilter
from ._measure import PathMeasure, StrokeRec
from ._paint import (
    BlendMode,
    Color,
    Color4f,
    ColorChannel,
    ColorFilters,
    FilterMode,
    GradientShader,
    LumaColorFilter,
    Paint,
    SamplingOptions,
    TileMode,
)
from ._path import AsWinding, Op, Path, PathDirection, PathFillType, PathOp, Simplify
from ._pixels import AlphaType, Codec, ColorSpace, ColorType, Data, EncodedImageFormat, Image, ImageInfo
from ._support import CANVASKIT_TITLE, unsupported
from ._text import Font, FontArguments, FontHinting, FontMgr, FontStyle, Typeface
from ._values import IPoint, IRect, ISize, Matrix, Point, Point3, Rect, Size

__all__ = ["PROVIDED_NAMES", "CanvasKitNamespace"]

PROVIDED_NAMES: Final = GEOMETRY_NAMES | PAINT_NAMES | PIXEL_NAMES | TEXT_NAMES
"""The skia names CanvasKit stands in for: all but the streams and vector outputs."""


class CanvasKitNamespace:
    """The skia-shaped namespace over CanvasKit; a name it lacks raises an ImportError naming the action."""

    __slots__ = ("_action",)
    __name__ = "canvaskit"

    AsWinding = staticmethod(AsWinding)
    BlendMode = BlendMode
    Codec = Codec
    Color = staticmethod(Color)
    Color4f = Color4f
    ColorChannel = ColorChannel
    ColorFilters = ColorFilters
    ColorSpace = ColorSpace
    Data = Data
    FilterMode = FilterMode
    Font = Font
    FontArguments = FontArguments
    FontHinting = FontHinting
    FontMgr = FontMgr
    FontStyle = FontStyle
    GradientShader = GradientShader
    Image = Image
    ImageFilters = ImageFilters
    ImageInfo = ImageInfo
    LumaColorFilter = LumaColorFilter
    PictureRecorder = PictureRecorder
    SamplingOptions = SamplingOptions
    Surface = Surface
    TileMode = TileMode
    kJPEG = EncodedImageFormat.kJPEG
    kPNG = EncodedImageFormat.kPNG
    kPremul_AlphaType = AlphaType.kPremul_AlphaType
    kRGBA_8888_ColorType = ColorType.kRGBA_8888_ColorType
    kRGBA_F16_ColorType = ColorType.kRGBA_F16_ColorType
    kUnknown_ColorType = ColorType.kUnknown_ColorType
    kUnpremul_AlphaType = AlphaType.kUnpremul_AlphaType
    kWEBP = EncodedImageFormat.kWEBP
    DashPathEffect = DashPathEffect
    DiscretePathEffect = DiscretePathEffect
    IPoint = IPoint
    IRect = IRect
    ISize = ISize
    Matrix = Matrix
    Op = staticmethod(Op)
    Paint = Paint
    Path = Path
    PerlinNoiseShader = PerlinNoiseShader
    Path1DPathEffect = Path1DPathEffect
    PathDirection = PathDirection
    PathFillType = PathFillType
    PathMeasure = PathMeasure
    PathOp = PathOp
    Point = Point
    Point3 = Point3
    RSXform = RSXform
    Rect = Rect
    RuntimeEffect = RuntimeEffect
    Simplify = staticmethod(Simplify)
    Size = Size
    StrokeRec = StrokeRec
    TableColorFilter = TableColorFilter
    TextBlob = TextBlob
    TextBlobBuilder = TextBlobBuilder
    Typeface = Typeface

    def __init__(self, action: str | None = None) -> None:
        self._action = action

    def for_action(self, action: str) -> CanvasKitNamespace:
        """The namespace whose errors name *action*."""
        return CanvasKitNamespace(action)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        raise unsupported(f"skia's {name}", self._action)

    def __repr__(self) -> str:
        return f"<{CANVASKIT_TITLE} drawing backend>"
