"""
Constants of ICC colour management: profile keywords, intents and embedded-profile layouts.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "AUTO_PROFILE",
    "BPC_INTENTS",
    "COLOR_PROFILE",
    "DEFAULT_INTENT",
    "OUTPUT_INTENT",
    "OUTPUT_INTENTS",
    "ICC_COLOR_RE",
    "GAMUT_TOLERANCE",
    "GAMUT_WARNING",
    "ICC_PAINTS",
    "INK_PRECISION",
    "SENTINEL_BARRIERS",
    "SENTINEL_PAINTS",
    "SENTINEL_START",
    "SENTINEL_STEP",
    "LIGHTNESS_IGNORED",
    "INTENTS",
    "JPEG_APP0",
    "JPEG_APP2",
    "JPEG_ICC_CHUNK",
    "JPEG_ICC_HEADER",
    "JPEG_ICC_PREFIX",
    "JPEG_MARKER",
    "JPEG_SEGMENT_LENGTH",
    "JPEG_SOI",
    "JPEG_START_OF_SCAN",
    "OUTPUT_PROFILES",
    "PNG_COLOR_CHUNKS",
    "PNG_ICC_DEFLATE",
    "PNG_ICC_NAME",
    "PNG_CHUNK_OVERHEAD",
    "PNG_ICC_CHUNK",
    "PNG_IMAGE_DATA",
    "PNG_SIGNATURE",
    "PROFILE_CACHE",
    "PROOF_LAB",
    "SRGB_PROFILE",
    "TRANSFORM_CACHE",
]

COLOR_PROFILE: Final = "color-profile"
AUTO_PROFILE: Final = "auto"
SRGB_PROFILE: Final = "srgb"
ICC_PAINTS: Final = ("fill", "stroke", "stop-color", "flood-color", "lighting-color")
INK_PRECISION: Final = 4
"""Decimals of ink values written straight to a press."""
SENTINEL_PAINTS: Final = frozenset({"fill", "stroke", "stop-color"})
"""Paints whose ink or profile colour reaches a PDF page as device values, through a stand-in sRGB colour."""
SENTINEL_BARRIERS: Final = frozenset({"filter", "mask"})
"""Attributes under which colours are composited as pixels, so they keep their sRGB view."""
SENTINEL_START: Final = 0x01FE03
SENTINEL_STEP: Final = 0x9E3779
"""The first stand-in colour (24-bit) and the odd stride to the next; an odd stride visits every value once."""
ICC_COLOR_RE: Final = re.compile(r"^(?P<head>url\([^)]*\)\s*)?(?P<color>.*?)\s*icc-color\((?P<args>[^)]*)\)\s*$",
                                 re.IGNORECASE)

DEFAULT_INTENT: Final = "perceptual"
OUTPUT_INTENT: Final = "relative"
"""Intent for writing output files: paper white stays unprinted, with black point compensation."""
OUTPUT_INTENTS: Final = {
    "relative-colorimetric": "relative",
    "perceptual": "perceptual",
    "saturation": "saturation",
    "absolute-colorimetric": "absolute",
}
"""The ``intent=`` names exports and proofs take, and the LittleCMS intent each names."""
BPC_INTENTS: Final = frozenset({"relative", "perceptual", "saturation"})
"""Intents that map the darkest source black to the darkest ink (black point compensation)."""
INTENTS: Final = {
    "auto": "perceptual",
    "perceptual": "perceptual",
    "relative-colorimetric": "relative",
    "saturation": "saturation",
    "absolute-colorimetric": "absolute",
}

GAMUT_TOLERANCE: Final = 2.0
"""CIEDE2000 difference above which a proof marks a colour as out of gamut: a just-visible difference."""
GAMUT_WARNING: Final = "magenta"
"""The colour ``gamut_warning=True`` paints over colours a printer cannot reproduce."""
LIGHTNESS_IGNORED: Final = 1e6
"""CIEDE2000 lightness weight that leaves lightness out of the gamut check."""
PROOF_LAB: Final = "Lab"
"""The LittleCMS built-in profile gamut checks compare colours in."""
PROFILE_CACHE: Final = 64
TRANSFORM_CACHE: Final = 64
"""How many LittleCMS transforms (one per pair of ends, intent and black handling) are kept built."""

PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
PNG_ICC_CHUNK: Final = b"iCCP"
PNG_IMAGE_DATA: Final = b"IDAT"
PNG_CHUNK_OVERHEAD: Final = 12

JPEG_SOI: Final = b"\xff\xd8"
JPEG_MARKER: Final = 0xFF
JPEG_APP0: Final = 0xE0
JPEG_APP2: Final = 0xE2
JPEG_START_OF_SCAN: Final = 0xDA
JPEG_SEGMENT_LENGTH: Final = 2
JPEG_ICC_PREFIX: Final = b"ICC_PROFILE\x00"
JPEG_ICC_HEADER: Final = len(JPEG_ICC_PREFIX) + 2
JPEG_ICC_CHUNK: Final = 0xFFFF - JPEG_SEGMENT_LENGTH - JPEG_ICC_HEADER
"""The most profile bytes one ``APP2`` segment holds."""
PNG_ICC_NAME: Final = b"ICC profile"
PNG_ICC_DEFLATE: Final = bytes(2)
"""The name's terminating zero and compression method 0 (deflate) of an ``iCCP`` chunk."""
PNG_COLOR_CHUNKS: Final = frozenset({b"iCCP", b"sRGB", b"gAMA", b"cHRM"})
"""Colour chunks an embedded profile replaces; PNG allows ``iCCP`` without the others."""

OUTPUT_PROFILES: Final = {"srgb": "sRGB", "display-p3": "Display P3"}
"""The profile keywords exports take, and the LittleCMS built-in profile each names."""
