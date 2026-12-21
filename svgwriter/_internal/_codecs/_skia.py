"""
Decoding encoded images to RGBA with skia.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._lazy import lazy_numpy, lazy_skia

if TYPE_CHECKING:
    import numpy as np
    import skia
else:
    np = lazy_numpy(globals())
    skia = lazy_skia(globals(), "decoding images")

__all__ = ["skia_rgba"]


def skia_rgba(data: bytes, *, managed: bool) -> np.ndarray:
    """Decode *data* to ``uint8`` RGBA, converted to sRGB when *managed*, else the stored values."""
    encoded = skia.Data.MakeWithCopy(data)
    try:
        codec = skia.Codec.MakeFromData(encoded)
    except RuntimeError:
        codec = None
    if codec is None:
        raise ValueError("could not decode the image data: unknown or damaged format")
    size = codec.getInfo()
    info = skia.ImageInfo.Make(size.width(), size.height(), skia.kRGBA_8888_ColorType, skia.kUnpremul_AlphaType,
                               skia.ColorSpace.MakeSRGB() if managed else None)
    rgba = np.zeros((size.height(), size.width(), 4), np.uint8)
    if codec.getPixels(info, rgba, info.minRowBytes()) != skia.Codec.Result.kSuccess:
        raise ValueError("could not decode the image data")
    return rgba
