"""
Constants for ``svgwriter.ops``: defaults, tables and patterns.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "ALPHA_ONLY",
    "ARC_HANDLE",
    "ARITHMETIC_TERMS",
    "BACKGROUND_ALPHA",
    "BACKGROUND_IMAGE",
    "BLEND",
    "CAPS",
    "CHANNELS",
    "CHANNEL_MAX",
    "CHANNEL_SCALE",
    "COLOR_MIXING",
    "COMPOSITE",
    "CONCEALED",
    "CONIC_SUBDIVISION",
    "CONVOLVE_ORDER",
    "CSS_FILTER_FUNCTION_RE",
    "CSS_FILTER_PRESETS",
    "CSS_FILTER_WRAPPED",
    "CSS_SHADOW_SIGMA",
    "CORNER_TOLERANCE",
    "COVERAGE_WHITE",
    "DASH_INTERVALS",
    "DOT_RADIUS",
    "DOT_SPACING",
    "DEFAULT_FAMILY",
    "DEFAULT_FONT_SIZE",
    "DEFAULT_STROKE_WIDTH",
    "DISPLACEMENT",
    "DISPLAY",
    "EDGE_MODES",
    "ENABLE_BACKGROUND",
    "ENGINE_PRIMITIVES",
    "EVENODD",
    "FILL_PAINT",
    "FILTER_REGION_DEFAULT",
    "FORMATS",
    "FRACTAL_NOISE",
    "FRAMED",
    "GLYPH_CACHE",
    "JOINS",
    "LAYER_TEXT",
    "MATRIX_ATTRIBUTES",
    "LENGTH_SEARCH_STEPS",
    "LIGATURE_FORMS",
    "LIGHTING",
    "LIGHT_SOURCES",
    "LUMINANCE_TO_ALPHA",
    "MARKUP_PARSER",
    "MASK_CANVAS",
    "MEASURE_PRECISION",
    "MISSING_GLYPH",
    "NATIVE_BLEND_MODES",
    "NEW_BACKGROUND",
    "OFFSET_AREA_SAMPLES",
    "OFFSET_END_TOLERANCE",
    "OFFSET_INSIDE_STEP",
    "OFFSET_RESOLUTION",
    "OFFSET_STEPS_PER_DISTANCE",
    "OPACITY",
    "OPEN_BOOLEAN_WARNING",
    "UNION_TOLERANCE",
    "PAINT_INPUTS",
    "PICTURE_BOUNDS",
    "PIXEL_EPSILON",
    "POSITION_TOLERANCE",
    "ROUGHEN_DEVIATION",
    "SCALLOP_SIZE",
    "SILHOUETTE_HIDDEN",
    "SKETCH_DEVIATION",
    "SKETCH_PASSES",
    "SKETCH_SEGMENT",
    "ROUGHEN_FIT",
    "ROUGHEN_SEGMENT",
    "SEARCHABLE_ALPHA",
    "SERIAL_LIMIT",
    "SOURCE_ALPHA",
    "SPOT_CUTOFF",
    "STAMP_SAMPLE",
    "STAMP_SPACING",
    "ROUND_CORNERS_SAMPLE",
    "STAMP_STYLES",
    "SRGB_ONLY_PRIMITIVES",
    "STANDARD_INPUTS",
    "STROKE_PAINT",
    "SMOOTH_TENSION",
    "TAPER_SAMPLES",
    "TAPER_WIDTHS",
    "WAVE_SAMPLES",
    "WIGGLE_AMPLITUDE",
    "WIGGLE_WAVELENGTH",
    "ZIGZAG_AMPLITUDE",
    "ZIGZAG_WAVELENGTH",
    "TRANSFER_CHANNELS",
    "TRANSFER_SHADER",
    "TURBULENCE",
    "WIREFRAME_BOUNDS_DASH",
    "WIREFRAME_COLOR",
    "WIREFRAME_DROPPED",
    "WIREFRAME_WIDTH",
    "WIREFRAME_WIDTH_SHARE",
    "ENCODE_FEATURES",
    "SVGDOM_FEATURE",
]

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
LUMINANCE_TO_ALPHA: Final = (0.2125, 0.7154, 0.0721)
BLEND: Final = {"normal": "kSrcOver", "multiply": "kMultiply",
                "screen": "kScreen", "darken": "kDarken",
                "lighten": "kLighten", "overlay": "kOverlay",
                "color-dodge": "kColorDodge", "color-burn": "kColorBurn",
                "hard-light": "kHardLight", "soft-light": "kSoftLight",
                "difference": "kDifference", "exclusion": "kExclusion",
                "hue": "kHue", "saturation": "kSaturation", "color": "kColor",
                "luminosity": "kLuminosity"}
COMPOSITE: Final = {"over": "kSrcOver", "in": "kSrcIn", "out": "kSrcOut",
                    "atop": "kSrcATop", "xor": "kXor"}
"""The ``skia.BlendMode`` member of each ``feBlend`` mode (``BLEND``) and ``feComposite`` operator."""
MASK_CANVAS: Final = 1e6
PICTURE_BOUNDS: Final = 1e6
FILTER_REGION_DEFAULT: Final = (-0.1, 1.2)
ENGINE_PRIMITIVES: Final = frozenset({"feImage", "feTile", "feConvolveMatrix", "feDiffuseLighting", "feSpecularLighting"})
SRGB_ONLY_PRIMITIVES: Final = frozenset({"feFlood", "feDisplacementMap"})
"""Primitives skia's SVG renderer mixes in sRGB even in ``linearRGB``: it takes a flood color as linear and
reads a displacement map unconverted, so these run in svgwriter's filter engine then."""
NATIVE_BLEND_MODES: Final = frozenset({"normal", "multiply", "screen", "darken", "lighten"})
CHANNELS: Final = {"R": "kR", "G": "kG", "B": "kB", "A": "kA"}
"""The ``skia.ColorChannel`` member of each ``feDisplacementMap`` channel."""
CONVOLVE_ORDER: Final = 3
LAYER_TEXT: Final = "_layer_text"
MATRIX_ATTRIBUTES: Final = frozenset({"transform", "gradientTransform", "patternTransform"})
"""Attributes the markup handed to skia's SVG renderer writes as exact ``matrix(...)`` values."""
EDGE_MODES: Final = {"duplicate": "kClamp", "wrap": "kRepeat", "none": "kDecal"}
"""The ``skia.TileMode`` member of each ``feConvolveMatrix`` edge mode."""
LIGHT_SOURCES: Final = frozenset({"feDistantLight", "fePointLight", "feSpotLight"})
LIGHTING: Final = frozenset({"feDiffuseLighting", "feSpecularLighting"})
SPOT_CUTOFF: Final = 90.0
DISPLACEMENT: Final = "feDisplacementMap"
TURBULENCE: Final = "feTurbulence"
FRAMED: Final = frozenset({"feImage", "feTile", DISPLACEMENT, TURBULENCE})
COLOR_MIXING: Final = frozenset({"feBlend", "feComposite", "feMerge", "feGaussianBlur", "feColorMatrix",
                                 "feComponentTransfer", "feMorphology", "feConvolveMatrix",
                                 "feDiffuseLighting", "feSpecularLighting", TURBULENCE})
FRACTAL_NOISE: Final = "fractalNoise"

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
OFFSET_AREA_SAMPLES: Final = 9
"""Points taken on each segment to find which way a closed contour turns."""
OFFSET_END_TOLERANCE: Final = 1e-9
"""Share of an open line's length within which a piece of stroke outline counts as nearest to an end (its cap)."""
OFFSET_INSIDE_STEP: Final = 1e-3
"""How far inside a contour, as a share of its size, the point that tells which contours it lies in sits."""
OFFSET_RESOLUTION: Final = 16.0
"""Stroker resolution scale for offsets: curves are fitted this many times closer than for drawing."""
OFFSET_STEPS_PER_DISTANCE: Final = 16
"""Polyline steps per offset distance when telling which side of an open line a piece of outline lies on."""
CORNER_TOLERANCE: Final = 0.01
ARC_HANDLE: Final = 4 / 3
LENGTH_SEARCH_STEPS: Final = 48
OPEN_BOOLEAN_WARNING: Final = (
    "the {name} is empty: boolean operations combine filled areas, and an open path (no Z) "
    "such as a line encloses none; close it with Z, or call .stroked() to turn the line into an area"
)
UNION_TOLERANCE: Final = 1e-4
"""How far, as a share of the operands' size, a union may fall short of their bounds before it is redone."""
CAPS: Final = {"butt": "kButt_Cap", "round": "kRound_Cap", "square": "kSquare_Cap"}
JOINS: Final = {"miter": "kMiter_Join", "round": "kRound_Join", "bevel": "kBevel_Join"}
SILHOUETTE_HIDDEN: Final = frozenset({"hidden", "collapse"})
"""``visibility`` values that leave a shape out of a silhouette."""

SERIAL_LIMIT: Final = 2
CHANNEL_SCALE: Final = 255.0

DISPLAY: Final = "display"
OPACITY: Final = "opacity"
TRANSFER_CHANNELS: Final = (("feFuncR", "r"), ("feFuncG", "g"), ("feFuncB", "b"), ("feFuncA", "a"))
TRANSFER_SHADER: Final = """{helpers}
half4 main(half4 color) {{
    float4 c = float4(unpremul(color));
    float4 r = clamp(float4(f_r(c.r), f_g(c.g), f_b(c.b), f_a(c.a)), 0.0, 1.0);
    return half4(r.rgb * r.a, r.a);
}}"""
"""The SkSL color filter of ``feComponentTransfer``: per-channel functions on unpremultiplied color."""
CONCEALED: Final = (DISPLAY, "filter")
PIXEL_EPSILON: Final = 1e-6
FORMATS: Final = {"png": "kPNG", "jpeg": "kJPEG", "jpg": "kJPEG", "webp": "kWEBP"}
"""The ``skia.EncodedImageFormat`` member of each raster format name."""
ENCODE_FEATURES: Final = {"kJPEG": "jpeg", "kWEBP": "webp"}
"""The backend feature (``Backend.features``) each optional encoder needs."""
SVGDOM_FEATURE: Final = "svgdom"
"""The backend feature drawing SVG text with skia's own SVG renderer needs."""

DEFAULT_FAMILY: Final = "sans-serif"
GLYPH_CACHE: Final = 8192

WIREFRAME_COLOR: Final = "#0ea5e9"
"""Outline color of a wireframe."""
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
SMOOTH_TENSION: Final = 0.0
"""Tension of a smoothed outline: the loosest curve through its vertices."""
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
STAMP_SAMPLE: Final = {"shape": "M-3 -3 L3 0 L-3 3 Z"}
"""Preview arguments of ``stamp``: small arrowheads along the outline."""
ROUND_CORNERS_SAMPLE: Final = {"radius": 8}
"""Preview arguments of ``round_corners``, which needs a radius."""
"""Default distance between ``stamp`` copies, in CSS pixels."""
WIGGLE_WAVELENGTH: Final = 12.0
WIGGLE_AMPLITUDE: Final = 2.0
"""Default ``wiggle`` wave length and swing, in CSS pixels."""
ZIGZAG_WAVELENGTH: Final = 8.0
ZIGZAG_AMPLITUDE: Final = 3.0
"""Default ``zigzag`` length of a zig and zag, and reach to each side, in CSS pixels."""
WAVE_SAMPLES: Final = 16
"""Points a ``wiggle`` takes along each wave."""
SCALLOP_SIZE: Final = 8.0
"""Default width of a ``scallop``, in CSS pixels."""
SKETCH_PASSES: Final = 2
SKETCH_SEGMENT: Final = 10.0
SKETCH_DEVIATION: Final = 1.5
"""Default ``sketch`` strokes, their piece length and largest wobble, in CSS pixels."""
DOT_SPACING: Final = 6.0
DOT_RADIUS: Final = 1.5
"""Default ``dotted`` spacing and dot radius, in CSS pixels."""
MARKUP_PARSER: Final = "svgwriter.formats.io.parser"
"""The module whose ``parse`` reads SVG markup into elements (the drawings of OpenType ``SVG `` glyphs)."""
CSS_FILTER_FUNCTION_RE: Final = re.compile(r"\s*([a-zA-Z-]+)\(((?:[^()]|\([^()]*\))*)\)\s*")
"""One function of a CSS ``filter`` list (``blur(2px)``, ``drop-shadow(1px 2px rgba(0, 0, 0, .5))``)."""
CSS_FILTER_PRESETS: Final = {
    "blur": ("blur", "0"), "brightness": ("brightness", "1"), "contrast": ("contrast", "1"),
    "drop-shadow": ("drop_shadow", ""), "grayscale": ("grayscale", "1"), "hue-rotate": ("hue_rotate", "0deg"),
    "invert": ("invert", "1"), "opacity": ("opacity", "1"), "saturate": ("saturate", "1"), "sepia": ("sepia", "1"),
}
"""Each CSS filter function: the filter preset with its meaning and the argument an empty call takes."""
CSS_SHADOW_SIGMA: Final = 0.5
"""The Gaussian standard deviation per unit of a CSS ``drop-shadow()`` blur radius, as for ``box-shadow``."""
CSS_FILTER_WRAPPED: Final = ("transform", "clip-path", "mask", "opacity")
"""Properties that act outside the whole filter list, so they move to the outermost group when the list nests."""
