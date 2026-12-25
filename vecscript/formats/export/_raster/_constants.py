"""
Constants for the raster encoders, animated images and icons.
"""

from __future__ import annotations

import struct
from typing import Final

__all__ = [
    "ANIMATION_MIN_DELAY",
    "ANIMATION_SHORT_DELAY",
    "KEY_TIME_DIGITS",
    "MIN_DPI",
    "QUALITY_RANGE",
    "RASTER_LIMITS",
    "CODE_SPAN",
    "IMAGE_RENDERING_NEAREST",
    "BITS_PER_PIXEL",
    "CHANNEL_MAX",
    "DEFAULT_GIF_FPS",
    "ICNS_HEADER",
    "ICNS_SIZES",
    "ICNS_TYPES",
    "ICC_FORMATS",
    "ANIMATED_FORMATS",
    "ANIMATION_OPTIONS",
    "NO_ANIMATION",
    "NO_ICC",
    "RENAMED_RASTER_FORMATS",
    "ICO_ENTRY",
    "ICO_HEADER",
    "ICO_MAX",
    "ICO_SIZES",
    "LOSSLESS",
    "MILLISECONDS",
    "RIFF_HEADER",
    "WEBP_ALPHA_FLAG",
    "WEBP_ANIMATION_FLAG",
    "WEBP_CHUNK_HEADER",
    "WEBP_NO_BLEND",
]

ANIMATION_MIN_DELAY: Final = 0.02
ANIMATION_SHORT_DELAY: Final = 0.1
"""Seconds a frame of a read animation shows when its file gives under ``ANIMATION_MIN_DELAY``, as browsers do."""
KEY_TIME_DIGITS: Final = 6
"""Decimals of the key times and duration of a read animation."""
RENAMED_RASTER_FORMATS: Final = {
    "image": "format='png' (each raster format reads its own files: png, jpeg, webp, gif, bmp)",
    "icon": "format='ico' (or 'icns'; each reads its own files)",
    "ppm": "format='pnm' (the Netpbm format; '.ppm' still selects it)",
}
"""The raster format names of earlier versions and what reads their files now."""
ICC_FORMATS: Final = ("png", "jpeg")
ANIMATED_FORMATS: Final = ("png", "webp")
"""Raster formats whose ``animate=True`` writes the SMIL animation (GIF has its own writer)."""
ANIMATION_OPTIONS: Final = ("animate", "fps", "duration", "loop", "processes")
NO_ICC: Final = "cannot embed an ICC profile; use one of png, jpeg or tiff"
"""Why a raster format without a profile slot refuses ``icc=``."""
NO_ANIMATION: Final = "holds one still image; animate with gif, png (animate=True) or webp (animate=True)"
"""Why a still raster format refuses the animation options."""
"""Raster formats whose ``icc=`` option converts the pixels and embeds the profile."""
DEFAULT_GIF_FPS: Final = 12.0
RIFF_HEADER: Final = 12
WEBP_CHUNK_HEADER: Final = 8
WEBP_ANIMATION_FLAG: Final = 0x02
WEBP_ALPHA_FLAG: Final = 0x10
WEBP_NO_BLEND: Final = 0x02
MILLISECONDS: Final = 1000
LOSSLESS: Final = 100
CHANNEL_MAX: Final = 255
ICO_SIZES: Final = (16, 24, 32, 48, 64, 128, 256)
ICNS_SIZES: Final = (16, 32, 64, 128, 256, 512, 1024)
ICO_MAX: Final = 256
ICO_HEADER: Final = struct.Struct("<HHH")
ICO_ENTRY: Final = struct.Struct("<BBBBHHII")
ICNS_HEADER: Final = struct.Struct(">4sI")
ICNS_TYPES: Final = {16: (b"icp4",), 32: (b"icp5", b"ic11"), 64: (b"icp6", b"ic12"), 128: (b"ic07",),
                     256: (b"ic08", b"ic13"), 512: (b"ic09", b"ic14"), 1024: (b"ic10",)}
BITS_PER_PIXEL: Final = 32
CODE_SPAN: Final = 1 << 24
"""How many image pixels 8-bit RGB codes can number, zero included."""
IMAGE_RENDERING_NEAREST: Final = "pixelated"

QUALITY_RANGE: Final = (0, 100)
MIN_DPI: Final = 1
RASTER_LIMITS: Final = {"quality": QUALITY_RANGE, "dpi": (MIN_DPI, None)}
"""Allowed values of the raster options: an encoder quality in percent and a resolution of at least one dot per inch."""
