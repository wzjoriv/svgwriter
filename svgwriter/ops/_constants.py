"""
Constants for ``svgwriter.ops``: defaults, tables and patterns.
"""

from __future__ import annotations

import re
from typing import Final

import skia

__all__ = [
    "TAPER_SAMPLES",
    "TAPER_WIDTHS",
    "DASH_INTERVALS",
    "ROUGHEN_DEVIATION",
    "ROUGHEN_FIT",
    "ROUGHEN_SEGMENT",
    "STAMP_SPACING",
    "STAMP_STYLES",
    "WIREFRAME_BOUNDS_DASH",
    "WIREFRAME_COLOR",
    "WIREFRAME_DROPPED",
    "WIREFRAME_WIDTH",
    "WIREFRAME_WIDTH_SHARE",
    "ALPHA_ONLY",
    "ARC_HANDLE",
    "ARITHMETIC_TERMS",
    "BLEND",
    "CAPS",
    "CHANNEL_MAX",
    "CHANNEL_SCALE",
    "COMPOSITE",
    "CONIC_SUBDIVISION",
    "DEFAULT_FAMILY",
    "FAMILY_IDENTIFIER",
    "DEFAULT_FONT_SIZE",
    "DEFAULT_QUALITY",
    "DEFAULT_STROKE_WIDTH",
    "DISPLAY",
    "EVENODD",
    "FORMATS",
    "GLYPH_CACHE",
    "JOINS",
    "LUMA",
    "MASK_CANVAS",
    "MEASURE_PRECISION",
    "LIGATURE_FORMS",
    "MISSING_GLYPH",
    "CORNER_TOLERANCE",
    "LENGTH_SEARCH_STEPS",
    "OPEN_BOOLEAN_WARNING",
    "PIXEL_EPSILON",
    "POSITION_TOLERANCE",
    "SEARCHABLE_ALPHA",
    "SERIAL_LIMIT",
    "SOURCE_ALPHA",
    "FILTER_REGION_DEFAULT",
    "ENGINE_PRIMITIVES",
    "NATIVE_BLEND_MODES",
    "CHANNELS",
    "LINEAR_RGB",
    "COLOR_MIXING",
    "FRAMED",
    "CONVOLVE_ORDER",
    "EDGE_MODES",
    "PICTURE_BOUNDS",
    "LAYER_TEXT",
    "BOX_BLUR_SIGMA",
    "GAUSSIAN_REACH",
    "SOURCE_GRAPHIC",
    "LIGHT_SOURCES",
    "SPOT_CUTOFF",
    "LIGHTING",
    "CONCEALED",
    "NEAREST_RENDERING",
    "TRANSFER_CHANNELS",
    "TRANSFER_SHADER",
    "BACKGROUND_IMAGE",
    "BACKGROUND_ALPHA",
    "FILL_PAINT",
    "STROKE_PAINT",
    "PAINT_INPUTS",
    "STANDARD_INPUTS",
    "ENABLE_BACKGROUND",
    "NEW_BACKGROUND",
    "OPACITY",
    "DISPLACEMENT",
    "COVERAGE_WHITE",
]

SOURCE_GRAPHIC: Final = "SourceGraphic"
SOURCE_ALPHA: Final = "SourceAlpha"
BACKGROUND_IMAGE: Final = "BackgroundImage"
BACKGROUND_ALPHA: Final = "BackgroundAlpha"
FILL_PAINT: Final = "FillPaint"
STROKE_PAINT: Final = "StrokePaint"
PAINT_INPUTS: Final = frozenset({FILL_PAINT, STROKE_PAINT})
STANDARD_INPUTS: Final = frozenset({BACKGROUND_IMAGE, BACKGROUND_ALPHA, FILL_PAINT, STROKE_PAINT})
ENABLE_BACKGROUND: Final = "enable-background"
NEW_BACKGROUND: Final = "new"
ALPHA_ONLY: Final = [0.0] * 15 + [0.0, 0.0, 0.0, 1.0, 0.0]
COVERAGE_WHITE: Final = [0.0, 0.0, 0.0, 0.0, 1.0] * 3 + [0.0, 0.0, 0.0, 1.0, 0.0]
LUMA: Final = (0.2125, 0.7154, 0.0721)
BLEND: Final = {"normal": skia.BlendMode.kSrcOver, "multiply": skia.BlendMode.kMultiply,
                "screen": skia.BlendMode.kScreen, "darken": skia.BlendMode.kDarken,
                "lighten": skia.BlendMode.kLighten, "overlay": skia.BlendMode.kOverlay,
                "color-dodge": skia.BlendMode.kColorDodge, "color-burn": skia.BlendMode.kColorBurn,
                "hard-light": skia.BlendMode.kHardLight, "soft-light": skia.BlendMode.kSoftLight,
                "difference": skia.BlendMode.kDifference, "exclusion": skia.BlendMode.kExclusion,
                "hue": skia.BlendMode.kHue, "saturation": skia.BlendMode.kSaturation, "color": skia.BlendMode.kColor,
                "luminosity": skia.BlendMode.kLuminosity}
COMPOSITE: Final = {"over": skia.BlendMode.kSrcOver, "in": skia.BlendMode.kSrcIn, "out": skia.BlendMode.kSrcOut,
                    "atop": skia.BlendMode.kSrcATop, "xor": skia.BlendMode.kXor}
MASK_CANVAS: Final = 1e6
PICTURE_BOUNDS: Final = 1e6
FILTER_REGION_DEFAULT: Final = (-0.1, 1.2)
ENGINE_PRIMITIVES: Final = frozenset({"feImage", "feTile", "feConvolveMatrix", "feDiffuseLighting", "feSpecularLighting"})
NATIVE_BLEND_MODES: Final = frozenset({"normal", "multiply", "screen", "darken", "lighten"})
CHANNELS: Final = {"R": skia.ColorChannel.kR, "G": skia.ColorChannel.kG, "B": skia.ColorChannel.kB,
                   "A": skia.ColorChannel.kA}
LINEAR_RGB: Final = "linearRGB"
CONVOLVE_ORDER: Final = 3
LAYER_TEXT: Final = "_layer_text"
BOX_BLUR_SIGMA: Final = 4.0
GAUSSIAN_REACH: Final = 3
EDGE_MODES: Final = {"duplicate": skia.TileMode.kClamp, "wrap": skia.TileMode.kRepeat, "none": skia.TileMode.kDecal}
LIGHT_SOURCES: Final = frozenset({"feDistantLight", "fePointLight", "feSpotLight"})
LIGHTING: Final = frozenset({"feDiffuseLighting", "feSpecularLighting"})
SPOT_CUTOFF: Final = 90.0
DISPLACEMENT: Final = "feDisplacementMap"
FRAMED: Final = frozenset({"feImage", "feTile", DISPLACEMENT})
COLOR_MIXING: Final = frozenset({"feBlend", "feComposite", "feMerge", "feGaussianBlur", "feColorMatrix",
                                 "feComponentTransfer", "feMorphology", "feConvolveMatrix",
                                 "feDiffuseLighting", "feSpecularLighting"})

CHANNEL_MAX: Final = 255

DEFAULT_FONT_SIZE: Final = 16.0
SEARCHABLE_ALPHA: Final = 1 / 255
LIGATURE_FORMS: Final = range(0xFB00, 0xFB07)
"""The Latin ligature presentation forms (``ﬀ`` to ``ﬆ``), which a PDF copies as the letters they join."""
MISSING_GLYPH: Final = 0
POSITION_TOLERANCE: Final = 0.01

CONIC_SUBDIVISION: Final = 3
EVENODD: Final = "evenodd"

ARITHMETIC_TERMS: Final = 4

DEFAULT_STROKE_WIDTH: Final = 1.0
MEASURE_PRECISION: Final = 16.0
CORNER_TOLERANCE: Final = 0.01
ARC_HANDLE: Final = 4 / 3
LENGTH_SEARCH_STEPS: Final = 48
OPEN_BOOLEAN_WARNING: Final = (
    "the {name} is empty: boolean operations combine filled areas, and an open path (no Z) "
    "such as a line encloses none; close it with Z, or call .stroked() to turn the line into an area"
)
CAPS: Final = {"butt": "kButt_Cap", "round": "kRound_Cap", "square": "kSquare_Cap"}
JOINS: Final = {"miter": "kMiter_Join", "round": "kRound_Join", "bevel": "kBevel_Join"}

SERIAL_LIMIT: Final = 2
CHANNEL_SCALE: Final = 255.0

DEFAULT_QUALITY: Final = 90
DISPLAY: Final = "display"
OPACITY: Final = "opacity"
TRANSFER_CHANNELS: Final = (("feFuncR", "r"), ("feFuncG", "g"), ("feFuncB", "b"), ("feFuncA", "a"))
TRANSFER_SHADER: Final = """{helpers}
half4 main(half4 color) {{
    float4 c = float4(unpremul(color));
    float4 r = clamp(float4(f_r(c.r), f_g(c.g), f_b(c.b), f_a(c.a)), 0.0, 1.0);
    return half4(r.rgb * r.a, r.a);
}}"""
"""The SkSL colour filter of ``feComponentTransfer``: per-channel functions on unpremultiplied colour."""
NEAREST_RENDERING: Final = frozenset({"pixelated", "crisp-edges", "optimizeSpeed"})
"""``image-rendering`` values that draw each image pixel as a hard square instead of blending neighbours."""
CONCEALED: Final = (DISPLAY, "filter")
PIXEL_EPSILON: Final = 1e-6
FORMATS: Final = {"png": skia.kPNG, "jpeg": skia.kJPEG, "jpg": skia.kJPEG, "webp": skia.kWEBP}

DEFAULT_FAMILY: Final = "sans-serif"
GLYPH_CACHE: Final = 8192
FAMILY_IDENTIFIER: Final = re.compile(r"[A-Za-z_][\w-]*(?: [A-Za-z_][\w-]*)*")

WIREFRAME_COLOR: Final = "#0ea5e9"
"""Outline colour of a wireframe."""
WIREFRAME_WIDTH: Final = 1.0
"""Outline width of a wireframe whose size is unknown, in user units."""
WIREFRAME_WIDTH_SHARE: Final = 600
"""A wireframe's default outline is the drawing's larger side divided by this."""
WIREFRAME_BOUNDS_DASH: Final = "4 3"
"""Dash pattern of the bounding boxes a wireframe can draw."""
WIREFRAME_DROPPED: Final = ("filter", "mask", "clip-path", "opacity", "fill-opacity", "stroke-opacity", "marker-start",
                            "marker-mid", "marker-end", "stroke-dasharray")
"""Attributes and style properties a wireframe leaves out, so only the geometry shows."""
STAMP_STYLES: Final = {"rotate": "kRotate_Style", "translate": "kTranslate_Style", "morph": "kMorph_Style"}
"""How a stamped shape follows its path, and the skia style for each."""
TAPER_SAMPLES: Final = 64
"""Points a tapered stroke takes along each part of its line."""
TAPER_WIDTHS: Final = (1.0, 6.0, 1.0)
"""Default ``taper`` widths, in CSS pixels: thin at both ends, full in the middle."""
DASH_INTERVALS: Final = (6.0, 4.0)
"""Default ``dash`` pattern, in CSS pixels."""
ROUGHEN_SEGMENT: Final = 4.0
"""Default ``roughen`` piece length, in CSS pixels."""
ROUGHEN_DEVIATION: Final = 1.5
"""Default largest ``roughen`` wobble, in CSS pixels."""
ROUGHEN_FIT: Final = (8.0, 24.0)
"""Fractions of an outline's size that cap ``roughen``'s piece and wobble: at most 1/8 and 1/24 of it."""
STAMP_SPACING: Final = 10.0
"""Default distance between ``stamp`` copies, in CSS pixels."""
