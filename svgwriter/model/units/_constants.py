"""
Constants of lengths, angles and quantities: unit spellings, scales and parsing patterns.
"""

from __future__ import annotations

import math
import re
from typing import Final

__all__ = [
    "ANGLE_RE",
    "ANGLE_SPELLINGS",
    "ANGLE_UNITS",
    "BUILTIN_SIZES",
    "DEFAULT_ANGLE_UNIT",
    "DEFAULT_LENGTH_UNIT",
    "DEGREES_PER",
    "EQUAL_DIGITS",
    "FULL_TURN_DEGREES",
    "HALF_TURN_DEGREES",
    "IDENTIFIER_SEPARATORS",
    "LANDSCAPE_SUFFIX",
    "LENGTH_RE",
    "LENGTH_SPELLINGS",
    "LENGTH_UNITS",
    "PORTRAIT_SUFFIX",
    "SUPERSCRIPTS",
]

DEFAULT_LENGTH_UNIT: Final = ""
"""Unit of plain numbers next to lengths until `svg.units.default` changes it: user units."""
DEFAULT_ANGLE_UNIT: Final = "deg"
"""Unit of plain numbers next to angles until `svg.units.default` changes it: degrees."""
EQUAL_DIGITS: Final = 9
"""Decimal places at which lengths, angles and quantities in different units count as equal."""
FULL_TURN_DEGREES: Final = 360.0
HALF_TURN_DEGREES: Final = FULL_TURN_DEGREES / 2
DEGREES_PER: Final = {"deg": 1.0, "rad": 180.0 / math.pi, "grad": 0.9, "turn": FULL_TURN_DEGREES}
"""Degrees in one of each unit an angle keeps."""


def _metric(prefix: str) -> tuple[str, ...]:
    return tuple(f"{prefix}{base}{plural}" for base in ("meter", "metre") for plural in ("", "s"))


ANGLE_UNITS: Final[dict[str, tuple[str, float, tuple[str, ...]]]] = {
    "deg": ("deg", 1.0, ("degree", "degrees", "°")),
    "rad": ("rad", 1.0, ("radian", "radians", "㎭")),
    "grad": ("grad", 1.0, ("grade", "gradian", "gradians", "gon", "gons")),
    "turn": ("turn", 1.0, ("turns",)),
    "right": ("deg", 90.0, ("right angle", "right angles")),
    "arcmin": ("deg", 1 / 60, ("'", "′", "min", "minute", "minutes", "arcmins", "arcminute", "arcminutes")),
    "arcsec": ("deg", 1 / 3600, ('"', "″", "sec", "second", "seconds", "arcsecs", "arcsecond", "arcseconds")),
    "mrad": ("rad", 1e-3, ("milliradian", "milliradians")),
    "urad": ("rad", 1e-6, ("µrad", "μrad", "microradian", "microradians")),
    "nrad": ("rad", 1e-9, ("nanoradian", "nanoradians")),
}
"""Each angle unit: the unit an angle keeps it in, how many of that make one, and its other spellings."""
ANGLE_SPELLINGS: Final = {spelling: unit for unit, (_, _, more) in ANGLE_UNITS.items() for spelling in (unit, *more)}
ANGLE_RE: Final = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\s*([A-Za-zµμ㎭°′″'\"]+)?\s*$")
LENGTH_UNITS: Final[dict[str, tuple[str, float, tuple[str, ...]]]] = {
    "": ("", 1.0, ()),
    "px": ("px", 1.0, ("pixel", "pixels")),
    "pt": ("pt", 1.0, ("point", "points")),
    "pc": ("pc", 1.0, ("pi", "pica", "picas")),
    "in": ("in", 1.0, ("inch", "inches")),
    "em": ("em", 1.0, ()),
    "ex": ("ex", 1.0, ()),
    "%": ("%", 1.0, ()),
    "q": ("Q", 1.0, ("quarter millimeter", "quarter millimetre")),
    "mm": ("mm", 1.0, _metric("milli")),
    "cm": ("cm", 1.0, _metric("centi")),
    "dm": ("mm", 100.0, _metric("deci")),
    "m": ("mm", 1000.0, _metric("")),
    "dam": ("mm", 10_000.0, _metric("deca")),
    "hm": ("mm", 100_000.0, _metric("hecto")),
    "km": ("mm", 1_000_000.0, _metric("kilo")),
    "um": ("mm", 1e-3, ("µm", "μm", "µ", "μ", "micron", "microns", *_metric("micro"))),
    "nm": ("mm", 1e-6, _metric("nano")),
    "twip": ("pt", 0.05, ("twips",)),
    "mil": ("in", 0.001, ("mils", "thou")),
    "ft": ("in", 12.0, ("foot", "feet")),
    "yd": ("in", 36.0, ("yard", "yards")),
    "furlong": ("in", 7920.0, ("furlongs",)),
    "mi": ("in", 63_360.0, ("mile", "miles")),
    "nmi": ("mm", 1_852_000.0, ("nautical mile", "nautical miles")),
}
"""Each length unit: the SVG unit a length keeps it in, how many of that make one, and its other spellings."""
LENGTH_SPELLINGS: Final = {spelling: unit for unit, (_, _, more) in LENGTH_UNITS.items() for spelling in (unit, *more)}
SUPERSCRIPTS: Final = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
LENGTH_RE: Final = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\s*([A-Za-zµμ]+|%)?\s*$")

IDENTIFIER_SEPARATORS: Final = re.compile(r"\W+")

LANDSCAPE_SUFFIX: Final = "-landscape"
PORTRAIT_SUFFIX: Final = "-portrait"

BUILTIN_SIZES: Final = {
    "a0": ("841mm", "1189mm"),
    "a1": ("594mm", "841mm"),
    "a2": ("420mm", "594mm"),
    "a3": ("297mm", "420mm"),
    "a4": ("210mm", "297mm"),
    "a5": ("148mm", "210mm"),
    "a6": ("105mm", "148mm"),
    "a7": ("74mm", "105mm"),
    "b4": ("250mm", "353mm"),
    "b5": ("176mm", "250mm"),
    "letter": ("8.5in", "11in"),
    "legal": ("8.5in", "14in"),
    "tabloid": ("11in", "17in"),
    "executive": ("7.25in", "10.5in"),
    "half-letter": ("5.5in", "8.5in"),
    "business-card": ("3.5in", "2in"),
    "business-card-eu": ("85mm", "55mm"),
    "postcard": ("6in", "4in"),
    "photo-4x6": ("4in", "6in"),
    "photo-5x7": ("5in", "7in"),
    "photo-8x10": ("8in", "10in"),
    "poster-18x24": ("18in", "24in"),
    "poster-24x36": ("24in", "36in"),
    "envelope-dl": ("220mm", "110mm"),
    "envelope-c5": ("229mm", "162mm"),
    "envelope-10": ("9.5in", "4.125in"),
    "slide-16:9": (1280, 720),
    "slide-4:3": (960, 720),
    "video-480p": (854, 480),
    "video-720p": (1280, 720),
    "video-1080p": (1920, 1080),
    "video-1440p": (2560, 1440),
    "video-4k": (3840, 2160),
    "instagram-post": (1080, 1080),
    "instagram-portrait": (1080, 1350),
    "instagram-story": (1080, 1920),
    "og-image": (1200, 630),
    "youtube-thumbnail": (1280, 720),
    "youtube-banner": (2560, 1440),
    "facebook-cover": (851, 315),
    "x-post": (1600, 900),
    "x-header": (1500, 500),
    "linkedin-post": (1200, 627),
    "linkedin-banner": (1584, 396),
    "pinterest-pin": (1000, 1500),
    "ad-leaderboard": (728, 90),
    "ad-rectangle": (300, 250),
    "ad-skyscraper": (160, 600),
    "ad-mobile-banner": (320, 50),
    "favicon": (32, 32),
    "apple-touch-icon": (180, 180),
    "android-icon": (192, 192),
    "app-store-icon": (1024, 1024),
    "icon": (512, 512),
    "phone": (360, 760),
    "desktop": (1280, 800),
    "tablet": (820, 1180),
    "laptop": (1440, 900),
}
