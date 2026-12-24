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

__all__ = ["skia_frames", "skia_rgba"]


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


def skia_frames(data: bytes) -> tuple[list[np.ndarray], list[float], int] | None:
    """The frames of an animated GIF or WebP, composed as viewers show them, or None for a still image.

    Parameters
    ----------
    data : bytes
        The encoded image.

    Returns
    -------
    tuple or None
        ``(frames, seconds, plays)``: full-size ``uint8`` RGBA frames in sRGB, how long each shows, and how
        many times the animation plays (0 forever). None for one frame, or when the drawing backend reads no animation.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(4, 4)
    >>> _ = doc.rect(0, 0, 4, 4).add(svg.Animate(attribute_name="opacity", from_=1, to=0, dur=1))
    >>> frames, seconds, plays = skia_frames(doc.export("gif", fps=2))
    >>> len(frames), seconds, plays
    (2, [0.5, 0.5], 0)

    Notes
    -----
    The codec reads frames straight from the ``Data`` it opened without holding a reference to it, so the
    ``Data`` stays bound here until every frame is decoded; a temporary one is freed at once and the WebP
    frames then decode from reused memory, failing or garbled depending on the allocator.
    """
    encoded = sk.Data.MakeWithCopy(data)
    codec = sk.Codec.MakeFromData(encoded)
    if codec is None or not hasattr(codec, "getFrameCount") or codec.getFrameCount() < 2:
        return None
    size = codec.getInfo()
    info = sk.ImageInfo.Make(size.width(), size.height(), sk.kRGBA_8888_ColorType, sk.kUnpremul_AlphaType,
                             sk.ColorSpace.MakeSRGB())
    frames, seconds = [], []
    for index, details in enumerate(codec.getFrameInfo()):
        options = sk.Codec.Options()
        options.fFrameIndex = index
        rgba = np.zeros((size.height(), size.width(), 4), np.uint8)
        if codec.getPixels(info, rgba, info.minRowBytes(), options) != sk.Codec.Result.kSuccess:
            raise ValueError(f"could not decode frame {index} of the animation")
        frames.append(rgba)
        seconds.append(details.fDuration / 1000)
    repeats = codec.getRepetitionCount()
    return frames, seconds, 0 if repeats < 0 else repeats + 1
