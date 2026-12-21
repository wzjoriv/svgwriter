"""
Decoding encoded images to RGBA with skia.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._backend import lazy_backend
from .._lazy import lazy_numpy

if TYPE_CHECKING:
    import numpy as np
    import skia as sk
else:
    np = lazy_numpy(globals())
    sk = lazy_backend(globals(), "decoding images")

__all__ = ["skia_rgba"]


def skia_rgba(data: bytes, *, managed: bool) -> np.ndarray:
    """Decode *data* to ``uint8`` RGBA, converted to sRGB when *managed*, else the stored values."""
    encoded = sk.Data.MakeWithCopy(data)
    try:
        codec = sk.Codec.MakeFromData(encoded)
    except RuntimeError:
        codec = None
    if codec is None:
        raise ValueError("could not decode the image data: unknown or damaged format")
    size = codec.getInfo()
    info = sk.ImageInfo.Make(size.width(), size.height(), sk.kRGBA_8888_ColorType, sk.kUnpremul_AlphaType,
                               sk.ColorSpace.MakeSRGB() if managed else None)
    rgba = np.zeros((size.height(), size.width(), 4), np.uint8)
    if codec.getPixels(info, rgba, info.minRowBytes()) != sk.Codec.Result.kSuccess:
        raise ValueError("could not decode the image data")
    return rgba
