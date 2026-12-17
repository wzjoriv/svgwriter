"""
Constants for ``svgwriter.library.filters``: regions, defaults, roles and kernels.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "ABERRATION_SHIFT",
    "ALPHA_ROW",
    "BRIGHTNESS_AMOUNT",
    "CONTRAST_AMOUNT",
    "DEFAULT_BLUR",
    "DEFAULT_OFFSET",
    "DISPLACE_FREQUENCY",
    "DISPLACE_SCALE",
    "ELEVATION_AMBIENT",
    "ELEVATION_KEY",
    "ELEVATION_REGION",
    "EMBOSS_KERNEL",
    "FADE_AMOUNT",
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
    "HUE_ANGLE",
    "INK_ROLE",
    "LIGHT_AMBIENT",
    "LIGHT_AZIMUTH",
    "LIGHT_ELEVATION",
    "LIGHT_HEIGHT",
    "LONG_SHADOW_EXTENT",
    "LONG_SHADOW_LENGTH",
    "LUMA",
    "MORPHOLOGY_RADIUS",
    "MOSAIC_DOT",
    "MOSAIC_SIZE",
    "MOTION_LENGTH",
    "NEON_BLUR",
    "NOISE_AMOUNT",
    "NOISE_FREQUENCY",
    "OPACITY_AMOUNT",
    "OUTLINE_WIDTH",
    "POSTERIZE_LEVELS",
    "RIPPLE_AMPLITUDE",
    "RIPPLE_FREQUENCY",
    "SATURATE_AMOUNT",
    "SHADOW_ROLE",
    "SHARPEN_AMOUNT",
    "SKETCH_STRENGTH",
    "SPECULAR_CONSTANT",
    "SPECULAR_EXPONENT",
    "SPOT_CONE",
    "SPOT_FOCUS",
    "SRGB",
    "STEP_SAMPLES",
    "SURFACE_SCALE",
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

LUMA: Final = (0.2126, 0.7152, 0.0722)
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
NEON_BLUR: Final = 3.0
WATERCOLOR_SCALE: Final = 8.0
MOTION_LENGTH: Final = 6.0
GLITCH_SHIFT: Final = 3.0
GLITCH_STEPS: Final = (2 / 3, -1.0, 4 / 3, 0.0, -2 / 3, 1.0, 1 / 3)
GLITCH_COLORS: Final = ("#ff004d", "#00e5ff")
GLITCH_DURATION: Final = 1.4
STEP_SAMPLES: Final = 32
