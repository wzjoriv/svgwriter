"""
Constants for the structural elements: image hrefs, data URIs, MIME types and channel scale.
"""

from __future__ import annotations

from typing import Final

__all__ = ["CHANNEL_MAX", "CMYK_SPACE", "COATED_INTENT", "DATA_URI_PREFIX", "HREF", "JPEG_MAGIC", "MIME_TYPES", "SRGB_SPACE", "UNIT_SPACES"]

CHANNEL_MAX: Final = 255.0
DATA_URI_PREFIX: Final = "data:"
HREF: Final = "xlink:href"
JPEG_MAGIC: Final = b"\xff\xd8\xff"
MIME_TYPES: Final = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}
SRGB_SPACE: Final = "srgb"
CMYK_SPACE: Final = "cmyk"
COATED_INTENT: Final = "relative-colorimetric"
"""Intent of the built-in coated press that profile-less ``"cmyk"`` pixels use: exact where the press reaches."""
UNIT_SPACES: Final = frozenset({"srgb", "srgb-linear", "display-p3", "a98-rgb", "rec2020", "cmyk"})
"""Pixel spaces whose channels all run ``0..1``, so ``uint8`` arrays mean ``0..255``."""
