"""
Constants for ``svgwriter.library.filters``: regions, defaults, roles and kernels.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ABERRATION_SHIFT",
    "ALPHA_ROW",
    "BLOOM_RADIUS",
    "BLOOM_STRENGTH",
    "BLOOM_THRESHOLD",
    "BRIGHTNESS_AMOUNT",
    "CARTOON_EDGES",
    "CARTOON_LEVELS",
    "CONTRAST_AMOUNT",
    "DEFAULT_BLUR",
    "DEFAULT_OFFSET",
    "DISPLACE_FREQUENCY",
    "DISPLACE_SCALE",
    "ELEVATION_AMBIENT",
    "ELEVATION_KEY",
    "ELEVATION_REGION",
    "EMBOSS_KERNEL",
    "ENGRAVE_DEPTH",
    "ENGRAVE_HIGHLIGHT",
    "ENGRAVE_SHADE",
    "FADE_AMOUNT",
    "FALLBACK_GLOW",
    "FALLBACK_INK",
    "FALLBACK_SHADOW",
    "FILTER_EXTENT",
    "FILTER_MARGIN",
    "FROST_AMOUNT",
    "GLITCH_COLORS",
    "GLITCH_DURATION",
    "GLITCH_SHIFT",
    "GLITCH_STEPS",
    "GOO_BLUR",
    "GOO_CONTRAST",
    "GOO_CUTOFF",
    "GRAIN_AMOUNT",
    "GRAIN_FREQUENCY",
    "HALFTONE_EDGE",
    "HALFTONE_PAPER",
    "HALFTONE_SIZE",
    "HALFTONE_SOFTNESS",
    "HUE_ANGLE",
    "INK_ROLE",
    "INNER_GLOW_RADIUS",
    "LIGHT_AMBIENT",
    "LIGHT_AZIMUTH",
    "LIGHT_ELEVATION",
    "LIGHT_HEIGHT",
    "LONG_SHADOW_EXTENT",
    "LONG_SHADOW_LENGTH",
    "NIGHT_VISION_LIFT",
    "NIGHT_VISION_NOISE",
    "NIGHT_VISION_TINT",
    "PAPER_ELEVATION",
    "PAPER_FREQUENCY",
    "PAPER_ROUGHNESS",
    "REC709_LUMA",
    "MORPHOLOGY_RADIUS",
    "MOSAIC_DOT",
    "MOSAIC_SIZE",
    "MOTION_LENGTH",
    "NOISE_AMOUNT",
    "NOISE_FREQUENCY",
    "OPACITY_AMOUNT",
    "OUTLINE_WIDTH",
    "POSTERIZE_LEVELS",
    "RIPPLE_AMPLITUDE",
    "RIPPLE_FREQUENCY",
    "SATURATE_AMOUNT",
    "SCANLINE_GAP",
    "SCANLINE_OPACITY",
    "SHADOW_ROLE",
    "SHARPEN_AMOUNT",
    "SKETCH_STRENGTH",
    "SOFT_FOCUS_AMOUNT",
    "SOFT_FOCUS_RADIUS",
    "SPECULAR_CONSTANT",
    "SPECULAR_EXPONENT",
    "SPOT_CONE",
    "SPOT_FOCUS",
    "SRGB",
    "STEP_SAMPLES",
    "SURFACE_SCALE",
    "THERMAL_COLORS",
    "THRESHOLD_LEVEL",
    "TINT_AMOUNT",
    "VIGNETTE_AMOUNT",
    "VINTAGE_AMOUNT",
    "VIGNETTE_SPREAD",
    "WATERCOLOR_SCALE",
    "WAVE_AMPLITUDE",
    "WAVE_LENGTH",
    "WIDE_EXTENT",
    "WIDE_MARGIN",
    "XRAY_TINT",
]

FILTER_MARGIN: Final = "-20%"
FILTER_EXTENT: Final = "140%"
WIDE_MARGIN: Final = "-50%"
WIDE_EXTENT: Final = "200%"
LONG_SHADOW_EXTENT: Final = "400%"
SRGB: Final = "sRGB"

DEFAULT_BLUR: Final = 2.0
DEFAULT_OFFSET: Final = 2.0
SHADOW_ROLE: Final = "filter.shadow"
INK_ROLE: Final = "filter.ink"
FALLBACK_SHADOW: Final = "rgba(0,0,0,0.35)"
FALLBACK_INK: Final = "black"

LONG_SHADOW_LENGTH: Final = 24.0
ELEVATION_KEY: Final = (2.0, 2.5, 1.0)
"""Per elevation level: the key shadow's drop, blur and opacity (a soft light from above)."""
ELEVATION_AMBIENT: Final = (0.5, 0.75, 0.6)
"""Per elevation level: the ambient shadow's drop, blur and opacity (the tight contact shade)."""
ELEVATION_REGION: Final = {"x": "-50%", "y": "-50%", "width": "200%", "height": "300%"}
"""The elevation filter region: room below the element for the shadow to fall and spread."""
OUTLINE_WIDTH: Final = 2.0

EMBOSS_KERNEL: Final = (-2.0, -1.0, 0.0, -1.0, 1.0, 1.0, 0.0, 1.0, 2.0)

GOO_BLUR: Final = 8.0
GOO_CONTRAST: Final = 20.0
GOO_CUTOFF: Final = -7.0

GRAIN_AMOUNT: Final = 0.25
GRAIN_FREQUENCY: Final = 0.8

REC709_LUMA: Final = (0.2126, 0.7152, 0.0722)
ALPHA_ROW: Final = (0.0, 0.0, 0.0, 1.0, 0.0)

LIGHT_AZIMUTH: Final = 225.0
LIGHT_ELEVATION: Final = 45.0
SURFACE_SCALE: Final = 3.0
SPECULAR_EXPONENT: Final = 20.0
SPECULAR_CONSTANT: Final = 0.6

SATURATE_AMOUNT: Final = 2.0
HUE_ANGLE: Final = 90.0
BRIGHTNESS_AMOUNT: Final = 1.5
CONTRAST_AMOUNT: Final = 1.5
OPACITY_AMOUNT: Final = 0.5

SHARPEN_AMOUNT: Final = 1.0
POSTERIZE_LEVELS: Final = 4
MOSAIC_SIZE: Final = 8.0
MOSAIC_DOT: Final = 2.0
"""Side of the mosaic's sample square: 2 units still covers a whole pixel when the element is off the pixel grid."""
VIGNETTE_AMOUNT: Final = 0.6
VIGNETTE_SPREAD: Final = 0.35
NOISE_AMOUNT: Final = 0.35
NOISE_FREQUENCY: Final = 0.25

WAVE_AMPLITUDE: Final = 6.0
WAVE_LENGTH: Final = 40.0
RIPPLE_AMPLITUDE: Final = 3.0
RIPPLE_FREQUENCY: Final = 0.08
DISPLACE_SCALE: Final = 10.0
DISPLACE_FREQUENCY: Final = 0.03
MORPHOLOGY_RADIUS: Final = 1.0

LIGHT_AMBIENT: Final = 0.25
LIGHT_HEIGHT: Final = 0.4
SPOT_FOCUS: Final = 4.0
SPOT_CONE: Final = 35.0

FADE_AMOUNT: Final = 0.6
VINTAGE_AMOUNT: Final = 0.7
TINT_AMOUNT: Final = 0.5
THRESHOLD_LEVEL: Final = 0.5
ABERRATION_SHIFT: Final = 2.0
SKETCH_STRENGTH: Final = 2.0
FROST_AMOUNT: Final = 4.0
WATERCOLOR_SCALE: Final = 8.0
MOTION_LENGTH: Final = 6.0
GLITCH_SHIFT: Final = 3.0
GLITCH_STEPS: Final = (2 / 3, -1.0, 4 / 3, 0.0, -2 / 3, 1.0, 1 / 3)
GLITCH_COLORS: Final = ("#ff004d", "#00e5ff")
GLITCH_DURATION: Final = 1.4
STEP_SAMPLES: Final = 32
FALLBACK_GLOW: Final = "white"
"""The color of an inner glow left to its default."""
INNER_GLOW_RADIUS: Final = 4.0
"""How far an inner glow reaches in from the edge (its blur)."""
ENGRAVE_DEPTH: Final = 1.5
"""How far the shade and the highlight of an engraving are offset inside the shape, in user units."""
ENGRAVE_SHADE: Final = "rgba(0,0,0,0.55)"
"""The dark inner edge of an engraving, toward the light."""
ENGRAVE_HIGHLIGHT: Final = "rgba(255,255,255,0.6)"
"""The light inner edge of an engraving, away from the light."""
BLOOM_RADIUS: Final = 6.0
"""Blur of the light that blooms out of the bright parts."""
BLOOM_THRESHOLD: Final = 0.5
"""Brightness above which a part blooms, ``0..1``."""
BLOOM_STRENGTH: Final = 1.0
"""How much of the bloom is added back onto the element."""
SOFT_FOCUS_RADIUS: Final = 3.0
"""Blur of the soft copy laid over the element by soft focus."""
SOFT_FOCUS_AMOUNT: Final = 0.5
"""How much of the soft copy soft focus mixes in, ``0..1``."""
NIGHT_VISION_TINT: Final = (0.15, 1.15, 0.2)
"""Red, green and blue of night vision, each a factor of the brightness: a phosphor green."""
NIGHT_VISION_LIFT: Final = 0.04
"""How far night vision lifts its blacks toward green."""
NIGHT_VISION_NOISE: Final = 0.3
"""Strength of the sensor noise in night vision, ``0..1``."""
THERMAL_COLORS: Final = ("#000000", "#2b0a6b", "#b0177e", "#f2542d", "#fbb32f", "#ffffe0")
"""The heat ramp of the thermal look, cold to hot."""
XRAY_TINT: Final = (0.78, 0.9, 1.0)
"""Red, green and blue of the inverted brightness in an X-ray: a cold blue-white."""
SCANLINE_GAP: Final = 3.0
"""Distance between two scan lines, in user units; each line is half of it."""
SCANLINE_OPACITY: Final = 0.35
"""Darkness of the scan lines."""
HALFTONE_SIZE: Final = 6.0
"""Distance between two halftone dots, in user units."""
HALFTONE_SOFTNESS: Final = 0.35
"""Blur of a halftone dot's falloff, as a fraction of the cell: larger dots grow more evenly."""
HALFTONE_EDGE: Final = 40.0
"""Steepness of the cut that turns each dot's falloff into a crisp disc."""
PAPER_ROUGHNESS: Final = 0.8
"""Height of the fibers of the paper texture (the lighting's surface scale)."""
PAPER_FREQUENCY: Final = 0.9
"""Noise frequency of the paper fibers; higher is finer."""
PAPER_ELEVATION: Final = 60.0
"""Height of the light raking across the paper fibers, in degrees."""
HALFTONE_PAPER: Final = "white"
"""The paper between halftone dots."""
CARTOON_LEVELS: Final = 4
"""Color values per channel of the cartoon look."""
CARTOON_EDGES: Final = 1.5
"""Darkness of the cartoon look's ink lines; higher picks up fainter edges."""
