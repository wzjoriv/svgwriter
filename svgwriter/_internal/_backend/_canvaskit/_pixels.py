"""
Pixels in Python: ``skia.Image`` as an RGBA array, image info, color spaces, data, codecs and encoded formats;
CanvasKit encodes and decodes.

Half-float images (``kRGBA_F16_ColorType``) keep premultiplied ``float32`` pixels, so filter graphs run on them keep
every shade; they are rounded to 8 bits only when CanvasKit draws or encodes them.
"""

from __future__ import annotations

import enum
from typing import TYPE_CHECKING, Any, Final

import numpy as np

from ._support import Partial, adapter, unsupported

if TYPE_CHECKING:
    from ._image_filters import ImageFilter
    from ._paint import SamplingOptions, Shader, TileMode
    from ._values import IPoint, IRect, Matrix

__all__ = [
    "AlphaType",
    "Codec",
    "ColorSpace",
    "ColorType",
    "Data",
    "EncodedImageFormat",
    "Image",
    "ImageInfo",
    "premultiplied",
    "straight",
]

CHANNEL_MAX: Final = 255
CHANNELS: Final = 4
DEFAULT_ENCODE_QUALITY: Final = 100
FORMAT_NAMES: Final = {0: "png", 1: "jpeg", 2: "webp"}


class ColorType(enum.IntEnum):
    """How a pixel is stored; CanvasKit draws 8-bit RGBA, half floats are kept in Python."""

    kUnknown_ColorType = 0
    kRGBA_8888_ColorType = 4
    kRGBA_F16_ColorType = 16


class AlphaType(enum.IntEnum):
    """Whether colors are stored multiplied by their alpha."""

    kUnknown_AlphaType = 0
    kOpaque_AlphaType = 1
    kPremul_AlphaType = 2
    kUnpremul_AlphaType = 3


class EncodedImageFormat(enum.IntEnum):
    """The file formats CanvasKit's full build encodes."""

    kPNG = 0
    kJPEG = 1
    kWEBP = 2


def premultiplied(pixels: np.ndarray) -> np.ndarray:
    """Straight ``uint8`` RGBA multiplied by alpha, rounded."""
    alpha = pixels[..., 3:].astype(np.uint32)
    colors = (pixels[..., :3].astype(np.uint32) * alpha + CHANNEL_MAX // 2) // CHANNEL_MAX
    return np.concatenate([colors.astype(np.uint8), pixels[..., 3:]], axis=-1)


def straight(pixels: np.ndarray) -> np.ndarray:
    """Premultiplied ``uint8`` RGBA divided by alpha, rounded; transparent pixels stay zero."""
    alpha = pixels[..., 3:].astype(np.uint32)
    safe = np.maximum(alpha, 1)
    colors = np.minimum((pixels[..., :3].astype(np.uint32) * CHANNEL_MAX + safe // 2) // safe, CHANNEL_MAX)
    return np.concatenate([np.where(alpha > 0, colors, 0).astype(np.uint8), pixels[..., 3:]], axis=-1)


def _eight_bit(color_type: Any, what: str) -> None:
    if int(color_type) != ColorType.kRGBA_8888_ColorType:
        raise unsupported(f"{what} with {ColorType(int(color_type)).name}")


def _stored(color_type: Any, what: str) -> ColorType:
    """*color_type* when pixels can be kept in it (8-bit or half-float RGBA)."""
    kind = ColorType(int(color_type))
    if kind not in (ColorType.kRGBA_8888_ColorType, ColorType.kRGBA_F16_ColorType):
        raise unsupported(f"{what} with {kind.name}")
    return kind


def _rounded(pixels: np.ndarray) -> np.ndarray:
    """Float pixels in ``0..1`` as ``uint8``."""
    return np.clip(np.rint(pixels * CHANNEL_MAX), 0, CHANNEL_MAX).astype(np.uint8)


class ColorSpace(Partial):
    """A color space, as ``skia.ColorSpace``; only sRGB."""

    __slots__ = ()

    @staticmethod
    def MakeSRGB() -> ColorSpace:
        """sRGB."""
        return SRGB

    def isSRGB(self) -> bool:
        """Always true."""
        return True


SRGB: Final = ColorSpace()


class ImageInfo(Partial):
    """A pixel grid's size and storage, as ``skia.ImageInfo``."""

    __slots__ = ("_alpha", "_color", "_height", "_space", "_width")

    def __init__(self, width: int, height: int, colorType: ColorType, alphaType: AlphaType,
                 colorSpace: ColorSpace | None = None) -> None:
        self._width, self._height = int(width), int(height)
        self._color, self._alpha, self._space = ColorType(int(colorType)), AlphaType(int(alphaType)), colorSpace

    @classmethod
    def Make(cls, width: int, height: int, colorType: ColorType, alphaType: AlphaType,
             colorSpace: ColorSpace | None = None) -> ImageInfo:
        """The info for a *width* by *height* grid."""
        return cls(width, height, colorType, alphaType, colorSpace)

    def width(self) -> int:
        """Columns."""
        return self._width

    def height(self) -> int:
        """Rows."""
        return self._height

    def colorType(self) -> ColorType:
        """How a pixel is stored."""
        return self._color

    def alphaType(self) -> AlphaType:
        """Whether colors are premultiplied."""
        return self._alpha

    def colorSpace(self) -> ColorSpace | None:
        """The color space, or None for the stored values."""
        return self._space

    def bounds(self) -> IRect:
        """The grid as a rectangle at the origin."""
        from ._values import IRect

        return IRect(0, 0, self._width, self._height)

    def bytesPerPixel(self) -> int:
        """Bytes per pixel."""
        return CHANNELS * (2 if self._color == ColorType.kRGBA_F16_ColorType else 1)

    def minRowBytes(self) -> int:
        """Bytes per row without padding."""
        return self._width * self.bytesPerPixel()


class Data(Partial):
    """Bytes, as ``skia.Data``."""

    __slots__ = ("_bytes",)

    def __init__(self, data: bytes = b"") -> None:
        self._bytes = bytes(data)

    @classmethod
    def MakeWithCopy(cls, data: Any) -> Data:
        """A copy of *data*."""
        return cls(bytes(data))

    @classmethod
    def MakeEmpty(cls) -> Data:
        """No bytes."""
        return cls()

    def size(self) -> int:
        """How many bytes."""
        return len(self._bytes)

    def bytes(self) -> bytes:
        """The bytes."""
        return self._bytes

    def __bytes__(self) -> bytes:
        return self._bytes

    def __len__(self) -> int:
        return len(self._bytes)


def _copy_out(pixels: np.ndarray, source_alpha: AlphaType, info: ImageInfo, dst: np.ndarray,
              row_bytes: int) -> bool:
    """Write *pixels* into *dst* as *info* says; False when the sizes do not fit."""
    _eight_bit(info.colorType(), "reading pixels")
    rows, columns = pixels.shape[:2]
    if info.width() > columns or info.height() > rows or row_bytes < info.minRowBytes():
        return False
    converted = _converted(pixels, source_alpha, info.alphaType())[:info.height(), :info.width()]
    target = np.asarray(dst).reshape(-1).view(np.uint8)
    for row in range(info.height()):
        start = row * row_bytes
        target[start:start + info.minRowBytes()] = converted[row].reshape(-1)
    return True


def _converted(pixels: np.ndarray, source: AlphaType, wanted: AlphaType) -> np.ndarray:
    if wanted == AlphaType.kUnpremul_AlphaType and source == AlphaType.kPremul_AlphaType:
        return straight(pixels)
    if wanted == AlphaType.kPremul_AlphaType and source == AlphaType.kUnpremul_AlphaType:
        return premultiplied(pixels)
    return pixels


class Image(Partial):
    """Immutable pixels, as ``skia.Image``: an 8-bit RGBA array, or premultiplied floats for half-float images,
    kept in Python."""

    __slots__ = ("__weakref__", "_alpha", "_pixels")

    def __init__(self, pixels: np.ndarray, alpha: AlphaType) -> None:
        self._pixels = pixels
        self._pixels.flags.writeable = False
        self._alpha = alpha

    @classmethod
    def fromarray(cls, array: np.ndarray, colorType: ColorType = ColorType.kRGBA_8888_ColorType,
                  alphaType: AlphaType = AlphaType.kUnpremul_AlphaType, colorSpace: ColorSpace | None = None,
                  copy: bool = True) -> Image:
        """An image of the ``(rows, columns, 4)`` array *array*: ``uint8``, or floats for half-float images."""
        kind = _stored(colorType, "Image.fromarray")
        floats = kind == ColorType.kRGBA_F16_ColorType
        pixels = np.array(array, dtype=np.float32 if floats else np.uint8, copy=True)
        if pixels.ndim != 3 or pixels.shape[2] != CHANNELS:
            raise ValueError(f"expected an array of shape (rows, columns, {CHANNELS}), not {pixels.shape}")
        alpha = AlphaType(int(alphaType))
        if floats:
            if alpha == AlphaType.kUnpremul_AlphaType:
                pixels[..., :3] *= pixels[..., 3:]
            return cls(pixels, AlphaType.kPremul_AlphaType)
        return cls(pixels, AlphaType.kPremul_AlphaType if alpha == AlphaType.kOpaque_AlphaType else alpha)

    @classmethod
    def MakeFromEncoded(cls, data: Data) -> Image | None:
        """The decoded PNG, JPEG, WebP or GIF *data*, or None when it cannot be read."""
        pixels = adapter().decode(bytes(data), True)
        return None if pixels is None else cls(pixels, AlphaType.kUnpremul_AlphaType)

    def width(self) -> int:
        """Columns."""
        return int(self._pixels.shape[1])

    def height(self) -> int:
        """Rows."""
        return int(self._pixels.shape[0])

    def alphaType(self) -> AlphaType:
        """Whether colors are premultiplied."""
        return self._alpha

    def colorType(self) -> ColorType:
        """How a pixel is stored."""
        return ColorType.kRGBA_F16_ColorType if self._pixels.dtype != np.uint8 else ColorType.kRGBA_8888_ColorType

    def imageInfo(self) -> ImageInfo:
        """The size and storage."""
        return ImageInfo(self.width(), self.height(), self.colorType(), self._alpha)

    def premultiplied(self) -> np.ndarray:
        """The pixels multiplied by alpha in 8 bits, as CanvasKit draws them."""
        if self._pixels.dtype != np.uint8:
            return _rounded(self._pixels)
        return _converted(self._pixels, self._alpha, AlphaType.kPremul_AlphaType)

    def floats(self) -> np.ndarray:
        """The premultiplied pixels as ``float32`` in ``0..1``."""
        if self._pixels.dtype != np.uint8:
            return np.array(self._pixels)
        return self.premultiplied().astype(np.float32) / CHANNEL_MAX

    def toarray(self, colorType: ColorType = ColorType.kRGBA_8888_ColorType,
                alphaType: AlphaType = AlphaType.kUnpremul_AlphaType, colorSpace: ColorSpace | None = None,
                ) -> np.ndarray:
        """The pixels as a new ``(rows, columns, 4)`` array: ``uint8``, or ``float16`` for half floats."""
        alpha = AlphaType(int(alphaType))
        if _stored(colorType, "Image.toarray") == ColorType.kRGBA_F16_ColorType:
            pixels = self.floats()
            if alpha == AlphaType.kUnpremul_AlphaType:
                from ._color_math import unpremultiply

                pixels = unpremultiply(pixels)
            return pixels.astype(np.float16)
        if self._pixels.dtype != np.uint8:
            return np.array(_converted(_rounded(self._pixels), AlphaType.kPremul_AlphaType, alpha))
        return np.array(_converted(self._pixels, self._alpha, alpha))

    def makeSubset(self, subset: IRect) -> Image | None:
        """The pixels inside *subset*, or None when it is not inside the image."""
        left, top, right, bottom = (int(value) for value in subset)
        if not (0 <= left < right <= self.width() and 0 <= top < bottom <= self.height()):
            return None
        return Image(np.array(self._pixels[top:bottom, left:right]), self._alpha)

    def makeWithFilter(self, context: Any, filter: ImageFilter, subset: IRect, clipBounds: IRect, outSubset: IRect,
                       offset: IPoint) -> Image | None:
        """The image through *filter*, over *clipBounds*, as half floats; *outSubset* and *offset* say where."""
        from ._image_filters import run_filter

        left, top, right, bottom = (int(value) for value in clipBounds)
        if left or top:
            raise unsupported("Image.makeWithFilter with clip bounds away from the origin")
        if right <= left or bottom <= top:
            return None
        pixels = run_filter(filter, self.floats(), (right, bottom))
        outSubset.fLeft, outSubset.fTop, outSubset.fRight, outSubset.fBottom = 0, 0, right, bottom
        offset.fX, offset.fY = 0, 0
        return Image(np.ascontiguousarray(pixels, np.float32), AlphaType.kPremul_AlphaType)

    def readPixels(self, dstInfo: ImageInfo, dstPixels: np.ndarray, dstRowBytes: int | None = None,
                   srcX: int = 0, srcY: int = 0) -> bool:
        """Copy the pixels into *dstPixels* as *dstInfo* says."""
        if srcX or srcY:
            raise unsupported("Image.readPixels from an offset")
        floats = self._pixels.dtype != np.uint8
        return _copy_out(self.premultiplied() if floats else self._pixels,
                         AlphaType.kPremul_AlphaType if floats else self._alpha, dstInfo, dstPixels,
                         dstInfo.minRowBytes() if dstRowBytes is None else int(dstRowBytes))

    def encodeToData(self, format: EncodedImageFormat = EncodedImageFormat.kPNG,
                     quality: int = DEFAULT_ENCODE_QUALITY) -> Data | None:
        """The image as PNG, JPEG or WebP, or None when encoding fails."""
        stored = self.premultiplied() if self._pixels.dtype != np.uint8 else self._pixels
        encoded = adapter().encode(stored, self._alpha == AlphaType.kPremul_AlphaType,
                                   FORMAT_NAMES[int(format)], int(quality))
        return None if encoded is None else Data(encoded)

    def makeShader(self, tmx: TileMode | None = None, tmy: TileMode | None = None,
                   sampling: SamplingOptions | None = None, localMatrix: Matrix | None = None) -> Shader:
        """A shader repeating the image as the tile modes say."""
        from ._paint import Shader, TileMode

        tiles = [TileMode.kClamp if mode is None else mode for mode in (tmx, tmy)]
        nearest = sampling is None or sampling.nearest
        return Shader(("image", self, int(tiles[0]), int(tiles[1]), nearest,
                       None if localMatrix is None else tuple(localMatrix._values)))


class _Result(enum.IntEnum):
    kSuccess = 0
    kIncompleteInput = 1
    kErrorInInput = 2
    kInvalidConversion = 3
    kInvalidScale = 4
    kInvalidParameters = 5
    kInvalidInput = 6
    kCouldNotRewind = 7
    kInternalError = 8
    kUnimplemented = 9


class Codec(Partial):
    """An encoded image read on demand, as ``skia.Codec``."""

    __slots__ = ("_data", "_stored")

    Result = _Result

    def __init__(self, data: bytes, stored: np.ndarray) -> None:
        self._data, self._stored = data, stored

    @classmethod
    def MakeFromData(cls, data: Data) -> Codec | None:
        """A codec for *data*, or None when its format is unknown or damaged."""
        raw = bytes(data)
        stored = adapter().decode(raw, False)
        return None if stored is None else cls(raw, stored)

    def getInfo(self) -> ImageInfo:
        """The image's size, as stored."""
        rows, columns = self._stored.shape[:2]
        return ImageInfo(columns, rows, ColorType.kRGBA_8888_ColorType, AlphaType.kUnpremul_AlphaType)

    def getPixels(self, info: ImageInfo, pixels: np.ndarray, rowBytes: int | None = None) -> _Result:
        """Decode into *pixels* as *info* says, converted to sRGB when it has a color space."""
        decoded = self._stored if info.colorSpace() is None else adapter().decode(self._data, True)
        if decoded is None:
            return _Result.kErrorInInput
        written = _copy_out(decoded, AlphaType.kUnpremul_AlphaType, info, pixels,
                            info.minRowBytes() if rowBytes is None else int(rowBytes))
        return _Result.kSuccess if written else _Result.kInvalidParameters

