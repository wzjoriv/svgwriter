"""
Colors, blend and tile modes, color filters, shaders and ``skia.Paint``, kept in Python and handed to CanvasKit
as a :class:`~._adapter.PaintSpec` when something is drawn.
"""

from __future__ import annotations

import enum
from collections.abc import Iterator, Sequence
from typing import TYPE_CHECKING, Any, Final

from ._adapter import FilterSpec, PaintSpec, ShaderSpec
from ._measure import DEFAULT_MITER, StrokeRec, _Cap, _Join
from ._support import Partial, PartialType, unsupported
from ._values import Matrix, Point

if TYPE_CHECKING:
    from ._effects import _PathEffect
    from ._image_filters import ImageFilter
    from ._path import Path

__all__ = [
    "BlendMode",
    "Color",
    "Color4f",
    "ColorChannel",
    "ColorFilter",
    "ColorFilters",
    "FilterMode",
    "GradientShader",
    "LumaColorFilter",
    "Paint",
    "SamplingOptions",
    "Shader",
    "TileMode",
]

CHANNEL_MAX: Final = 255
BYTE: Final = 8
ALPHA_SHIFT, RED_SHIFT, GREEN_SHIFT = 24, 16, 8
OPAQUE: Final = 0xFF
LINEAR_KNEE: Final = 0.04045
LINEAR_SLOPE: Final = 12.92
GAMMA: Final = 2.4
GAMMA_OFFSET: Final = 0.055
SRGB_KNEE: Final = 0.0031308
MATRIX_SIZE: Final = 20


def Color(r: int, g: int, b: int, a: int = OPAQUE) -> int:
    """The color as a ``0xAARRGGBB`` integer, as ``skia.Color``."""
    return (int(a) & OPAQUE) << ALPHA_SHIFT | (int(r) & OPAQUE) << RED_SHIFT | (int(g) & OPAQUE) << GREEN_SHIFT | (
        int(b) & OPAQUE)


def _unpacked(color: int) -> tuple[float, float, float, float]:
    """A ``0xAARRGGBB`` integer as RGBA floats."""
    return tuple((color >> shift & OPAQUE) / CHANNEL_MAX  # type: ignore[return-value]
                 for shift in (RED_SHIFT, GREEN_SHIFT, 0, ALPHA_SHIFT))


class Color4f(Partial):
    """A straight RGBA color in floats, as ``skia.Color4f``."""

    __slots__ = ("fA", "fB", "fG", "fR")

    def __init__(self, r: float = 0.0, g: float = 0.0, b: float = 0.0, a: float = 1.0) -> None:
        self.fR, self.fG, self.fB, self.fA = float(r), float(g), float(b), float(a)

    def toColor(self) -> int:
        """The color as a ``0xAARRGGBB`` integer."""
        return Color(*(round(min(max(value, 0.0), 1.0) * CHANNEL_MAX) for value in self))

    def __iter__(self) -> Iterator[float]:
        return iter((self.fR, self.fG, self.fB, self.fA))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Color4f) and tuple(self) == tuple(other)

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"Color4f({self.fR:g}, {self.fG:g}, {self.fB:g}, {self.fA:g})"


def _rgba(color: int | Color4f) -> tuple[float, float, float, float]:
    """A color given either way as RGBA floats."""
    if isinstance(color, Color4f):
        return color.fR, color.fG, color.fB, color.fA
    return _unpacked(int(color))


class BlendMode(enum.IntEnum):
    """How drawing combines with what is under it, in skia's (and CanvasKit's) order."""

    kClear = 0
    kSrc = 1
    kDst = 2
    kSrcOver = 3
    kDstOver = 4
    kSrcIn = 5
    kDstIn = 6
    kSrcOut = 7
    kDstOut = 8
    kSrcATop = 9
    kDstATop = 10
    kXor = 11
    kPlus = 12
    kModulate = 13
    kScreen = 14
    kOverlay = 15
    kDarken = 16
    kLighten = 17
    kColorDodge = 18
    kColorBurn = 19
    kHardLight = 20
    kSoftLight = 21
    kDifference = 22
    kExclusion = 23
    kMultiply = 24
    kHue = 25
    kSaturation = 26
    kColor = 27
    kLuminosity = 28


class TileMode(enum.IntEnum):
    """What a shader draws outside its image or gradient, in skia's order."""

    kClamp = 0
    kRepeat = 1
    kMirror = 2
    kDecal = 3


class FilterMode(enum.IntEnum):
    """How images are sampled between pixels."""

    kNearest = 0
    kLinear = 1


class ColorChannel(enum.IntEnum):
    """One color channel."""

    kR = 0
    kG = 1
    kB = 2
    kA = 3


class SamplingOptions(Partial):
    """How images are sampled, as ``skia.SamplingOptions``; mipmaps and cubic sampling are not kept."""

    __slots__ = ("filter",)

    def __init__(self, filter: FilterMode = FilterMode.kNearest, *mipmap: Any) -> None:
        self.filter = FilterMode(int(filter))

    @property
    def nearest(self) -> bool:
        """Whether pixels are not blended."""
        return self.filter == FilterMode.kNearest


def _linear(value: float) -> float:
    return value / LINEAR_SLOPE if value <= LINEAR_KNEE else ((value + GAMMA_OFFSET) / (1 + GAMMA_OFFSET)) ** GAMMA


def _encoded(value: float) -> float:
    return value * LINEAR_SLOPE if value <= SRGB_KNEE else (1 + GAMMA_OFFSET) * value ** (1 / GAMMA) - GAMMA_OFFSET


class ColorFilter(Partial):
    """A color filter, as ``skia.ColorFilter``; CanvasKit makes it when a paint using it draws."""

    __slots__ = ("_spec",)

    def __init__(self, spec: FilterSpec) -> None:
        self._spec = spec

    def filterColor(self, color: int) -> int:
        """*color* (a ``0xAARRGGBB`` integer) through the filter."""
        kind = self._spec[0]
        r, g, b, a = _unpacked(int(color))
        if kind in ("srgb_to_linear", "linear_to_srgb"):
            convert = _linear if kind == "srgb_to_linear" else _encoded
            return Color4f(convert(r), convert(g), convert(b), a).toColor()
        import numpy as np

        from ._color_math import apply_color_filter, unpremultiply

        pixel = np.array([[[r * a, g * a, b * a, a]]], np.float32)
        return Color4f(*unpremultiply(apply_color_filter(self._spec, pixel))[0, 0].tolist()).toColor()


class ColorFilters(metaclass=PartialType):
    """The color filter makers, as ``skia.ColorFilters``."""

    @staticmethod
    def Matrix(matrix: Sequence[float]) -> ColorFilter:
        """Multiply each color by a 4 by 5 matrix, row by row, the last column added in ``0..1``."""
        values = tuple(float(value) for value in matrix)
        if len(values) != MATRIX_SIZE:
            raise ValueError(f"a color matrix has {MATRIX_SIZE} numbers, not {len(values)}")
        return ColorFilter(("matrix", values))

    @staticmethod
    def SRGBToLinearGamma() -> ColorFilter:
        """Decode sRGB colors to linear light."""
        return ColorFilter(("srgb_to_linear",))

    @staticmethod
    def LinearToSRGBGamma() -> ColorFilter:
        """Encode linear light as sRGB."""
        return ColorFilter(("linear_to_srgb",))

    @staticmethod
    def Blend(color: int | Color4f, mode: BlendMode) -> ColorFilter:
        """Blend *color* over every color with *mode*."""
        return ColorFilter(("blend", _rgba(color), int(mode)))

    @staticmethod
    def Compose(outer: ColorFilter, inner: ColorFilter) -> ColorFilter:
        """Apply *inner*, then *outer*."""
        return ColorFilter(("compose", outer._spec, inner._spec))


class LumaColorFilter(metaclass=PartialType):
    """The luminance-to-alpha filter, as ``skia.LumaColorFilter``."""

    @staticmethod
    def Make() -> ColorFilter:
        """Turn each color's luminance into its alpha, leaving it black."""
        return ColorFilter(("luma",))


class Shader(Partial):
    """A shader, as ``skia.Shader``; CanvasKit makes it when a paint using it draws."""

    __slots__ = ("_spec",)

    def __init__(self, spec: ShaderSpec) -> None:
        self._spec = spec


def _point(point: Point | Sequence[float]) -> tuple[float, float]:
    x, y = point
    return float(x), float(y)


def _gradient(kind: str, geometry: tuple[float, ...], colors: Sequence[int | Color4f], positions: Any,
              mode: TileMode, local: Matrix | None) -> Shader:
    stops = None if positions is None else tuple(float(value) for value in positions)
    matrix = None if local is None else tuple(local._values)
    return Shader((kind, geometry, tuple(_rgba(color) for color in colors), stops, int(mode), matrix))


class GradientShader(metaclass=PartialType):
    """The gradient makers, as ``skia.GradientShader``."""

    @staticmethod
    def MakeLinear(points: Sequence[Point], colors: Sequence[int | Color4f], positions: Any = None,
                   mode: TileMode = TileMode.kClamp, flags: int = 0, localMatrix: Matrix | None = None) -> Shader:
        """A gradient along the line between the two *points*."""
        (x0, y0), (x1, y1) = (_point(point) for point in points)
        return _gradient("linear", (x0, y0, x1, y1), colors, positions, mode, localMatrix)

    @staticmethod
    def MakeRadial(center: Point, radius: float, colors: Sequence[int | Color4f], positions: Any = None,
                   mode: TileMode = TileMode.kClamp, flags: int = 0, localMatrix: Matrix | None = None) -> Shader:
        """A gradient out from *center* to *radius*."""
        return _gradient("radial", (*_point(center), float(radius)), colors, positions, mode, localMatrix)

    @staticmethod
    def MakeTwoPointConical(start: Point, startRadius: float, end: Point, endRadius: float,
                            colors: Sequence[int | Color4f], positions: Any = None, mode: TileMode = TileMode.kClamp,
                            flags: int = 0, localMatrix: Matrix | None = None) -> Shader:
        """A gradient between two circles."""
        geometry = (*_point(start), float(startRadius), *_point(end), float(endRadius))
        return _gradient("conical", geometry, colors, positions, mode, localMatrix)


class _PaintStyle(enum.IntEnum):
    kFill_Style = 0
    kStroke_Style = 1
    kStrokeAndFill_Style = 2


class Paint(Partial):
    """How to draw, as ``skia.Paint``: color, alpha, antialiasing, stroke settings, blend mode, shader, color
    filter, path effect and image filter (which a canvas runs when a layer saved with it is restored)."""

    __slots__ = ("_antialias", "_blend", "_cap", "_color", "_effect", "_filter", "_image_filter", "_join", "_miter",
                 "_shader", "_spec", "_style", "_width")

    Style = _PaintStyle
    Cap = _Cap
    Join = _Join
    kFill_Style = _PaintStyle.kFill_Style
    kStroke_Style = _PaintStyle.kStroke_Style
    kStrokeAndFill_Style = _PaintStyle.kStrokeAndFill_Style
    kButt_Cap, kRound_Cap, kSquare_Cap = _Cap
    kMiter_Join, kRound_Join, kBevel_Join = _Join

    _SETTERS: Final = {"AntiAlias": "setAntiAlias", "Color": "setColor", "Color4f": "setColor4f",
                       "Alphaf": "setAlphaf", "Style": "setStyle", "StrokeWidth": "setStrokeWidth",
                       "StrokeCap": "setStrokeCap", "StrokeJoin": "setStrokeJoin", "StrokeMiter": "setStrokeMiter",
                       "BlendMode": "setBlendMode", "Shader": "setShader", "ColorFilter": "setColorFilter",
                       "PathEffect": "setPathEffect", "ImageFilter": "setImageFilter"}

    def __init__(self, *other: Paint, **settings: Any) -> None:
        source = other[0] if other else None
        self._color: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0)
        self._antialias, self._style, self._width = False, _PaintStyle.kFill_Style, 0.0
        self._cap, self._join, self._miter = _Cap.kButt_Cap, _Join.kMiter_Join, DEFAULT_MITER
        self._blend = BlendMode.kSrcOver
        self._shader: Shader | None = None
        self._filter: ColorFilter | None = None
        self._effect: _PathEffect | None = None
        self._image_filter: ImageFilter | None = None
        self._spec: PaintSpec | None = None
        if source is not None:
            for name in self.__slots__:
                setattr(self, name, getattr(source, name))
        for name, value in settings.items():
            if name not in self._SETTERS:
                raise unsupported(f"Paint({name}=...)")
            getattr(self, self._SETTERS[name])(value)

    def _changed(self) -> None:
        self._spec = None

    def spec(self) -> PaintSpec:
        """The settings CanvasKit draws with, made once per change."""
        if self._spec is None:
            self._spec = PaintSpec(self._color, self._antialias, int(self._style), self._width, int(self._cap),
                                   int(self._join), self._miter, int(self._blend),
                                   None if self._shader is None else self._shader._spec,
                                   None if self._filter is None else self._filter._spec)
        return self._spec

    def setAntiAlias(self, antialias: bool) -> None:
        """Smooth edges."""
        self._antialias = bool(antialias)
        self._changed()

    def isAntiAlias(self) -> bool:
        """Whether edges are smoothed."""
        return self._antialias

    def setColor(self, color: int | Color4f) -> None:
        """Draw in *color* (a ``0xAARRGGBB`` integer)."""
        self._color = _rgba(color)
        self._changed()

    def setColor4f(self, color: Color4f, colorSpace: Any = None) -> None:
        """Draw in *color*."""
        self._color = _rgba(color)
        self._changed()

    def getColor(self) -> int:
        """The color as a ``0xAARRGGBB`` integer."""
        return Color4f(*self._color).toColor()

    def getColor4f(self) -> Color4f:
        """The color."""
        return Color4f(*self._color)

    def setAlphaf(self, alpha: float) -> None:
        """Set the color's alpha."""
        self._color = (*self._color[:3], min(max(float(alpha), 0.0), 1.0))  # type: ignore[assignment]
        self._changed()

    def getAlphaf(self) -> float:
        """The color's alpha."""
        return self._color[3]

    def setStyle(self, style: _PaintStyle) -> None:
        """Fill, stroke, or both."""
        self._style = _PaintStyle(int(style))
        self._changed()

    def getStyle(self) -> _PaintStyle:
        """Whether this fills, strokes or both."""
        return self._style

    def setStrokeWidth(self, width: float) -> None:
        """Stroke *width* wide; 0 is a hairline."""
        self._width = float(width)
        self._changed()

    def getStrokeWidth(self) -> float:
        """The stroke width."""
        return self._width

    def setStrokeCap(self, cap: _Cap) -> None:
        """End open contours with *cap*."""
        self._cap = _Cap(int(cap))
        self._changed()

    def setStrokeJoin(self, join: _Join) -> None:
        """Join segments with *join*."""
        self._join = _Join(int(join))
        self._changed()

    def setStrokeMiter(self, miter: float) -> None:
        """Bevel miter joins longer than *miter* times the width."""
        self._miter = float(miter)
        self._changed()

    def setBlendMode(self, mode: BlendMode) -> None:
        """Combine with what is under it by *mode*."""
        self._blend = BlendMode(int(mode))
        self._changed()

    def setShader(self, shader: Shader | None) -> None:
        """Color with *shader* instead of the color, keeping its alpha."""
        self._shader = shader
        self._changed()

    def setColorFilter(self, filter: ColorFilter | None) -> None:
        """Pass colors through *filter*."""
        self._filter = filter
        self._changed()

    def setPathEffect(self, effect: _PathEffect | None) -> None:
        """Change each drawn path by *effect* first."""
        self._effect = effect

    def getPathEffect(self) -> _PathEffect | None:
        """The path effect."""
        return self._effect

    def setImageFilter(self, filter: ImageFilter | None) -> None:
        """Filter the layer saved with this paint by *filter* when it is restored."""
        self._image_filter = filter

    def getImageFilter(self) -> ImageFilter | None:
        """The image filter."""
        return self._image_filter

    def getFillPath(self, src: Path, dst: Path, cullRect: Any = None, resScale: float = 1.0) -> bool:
        """Write the area this paint covers drawing *src* into *dst*; False for a hairline, which covers none."""
        if self._style == _PaintStyle.kStrokeAndFill_Style:
            raise unsupported("Paint.getFillPath with stroke-and-fill")
        record = StrokeRec(StrokeRec.kFill_InitStyle)
        record.setResScale(resScale)
        if self._style == _PaintStyle.kStroke_Style:
            record.setStrokeStyle(self._width)
            record.setStrokeParams(self._cap, self._join, self._miter)
        if record.applyToPath(dst, src):
            return True
        dst.reset()
        dst.addPath(src)
        dst.setFillType(src.getFillType())
        return not record.isHairlineStyle()
