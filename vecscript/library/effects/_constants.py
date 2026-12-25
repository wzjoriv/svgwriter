"""
Constants for ``vecscript.library.effects``: palettes, strengths and animation timings.

Lengths and noise frequencies are tuned for glyphs ``REFERENCE_HEIGHT`` units tall and scale with the element.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "CRT_DURATION",
    "CRT_FLICKER",
    "CRT_GLOW",
    "CRT_LINES",
    "CRT_SHIFT",
    "CUTOUT_DURATION",
    "CUTOUT_FLUTTER",
    "CUTOUT_ROUGHNESS",
    "CUTOUT_SHADOW",
    "EMBOSS_DEPTH",
    "EMBOSS_DURATION",
    "EMBOSS_EDGE",
    "EMBOSS_GRAIN",
    "EMBOSS_SWEEP",
    "FIRE_COLORS",
    "FIRE_DURATION",
    "FIRE_FREQUENCIES",
    "FIRE_GLOW",
    "FIRE_HEAT",
    "GLASS_DURATION",
    "GLASS_RIM",
    "GLASS_SHADOW",
    "GLASS_TINT",
    "GRAIN_FREQUENCY",
    "HOLOGRAM_ANGLE",
    "HOLOGRAM_COLORS",
    "HOLOGRAM_DURATION",
    "HOLOGRAM_FLICKER",
    "HOLOGRAM_GLOW",
    "HOLOGRAM_LINES",
    "HOLOGRAM_RIM",
    "ICE_COLORS",
    "ICE_DURATION",
    "ICE_FROST",
    "ICE_GLINT",
    "ICE_SWEEP",
    "LIGHT_ELEVATION",
    "METAL_DURATION",
    "METAL_EDGE",
    "METAL_LIGHT",
    "METAL_ROUNDING",
    "METAL_SHADOW",
    "METAL_SWEEP",
    "NEON_DURATION",
    "NEON_FLICKER",
    "NEON_STROKE",
    "NEON_TUBE",
    "RAINBOW_COLORS",
    "RAINBOW_DURATION",
    "RAINBOW_GLOW",
    "REFERENCE_HEIGHT",
    "REGION_EXTENT",
    "REGION_MARGIN",
    "REGION_PAD",
    "RETRO_DOTS",
    "RETRO_DURATION",
    "RETRO_EDGE",
    "RETRO_GRAIN",
    "RETRO_LEVELS",
    "RETRO_PAPER",
    "RETRO_SEEDS",
    "SMOKE_COLOR",
    "SMOKE_DURATION",
    "SMOKE_FREQUENCIES",
    "SMOKE_HAZE",
    "SMOKE_SCALES",
    "SMOKE_SOFTEN",
    "SNOW_COLORS",
    "SNOW_DENSITY",
    "SNOW_DURATION",
    "SNOW_FALL",
    "SNOW_FLAKES",
    "SNOW_GLOW",
    "SNOW_RIM",
    "SPOTLIGHT_AMBIENT",
    "SPOTLIGHT_BEAM",
    "SPOTLIGHT_DURATION",
    "SPOTLIGHT_SWEEP",
    "SPOTLIGHT_TINT",
    "STICKER_BORDER",
    "STICKER_BORDER_WIDTH",
    "STICKER_DURATION",
    "STICKER_LIFT",
    "STICKER_SHADOW",
    "WIND_COLORS",
    "WIND_DURATION",
    "WIND_GUSTS",
    "WIND_STREAK",
]

REFERENCE_HEIGHT: Final = 32.0
REGION_PAD: Final = 0.9
REGION_MARGIN: Final = "-60%"
REGION_EXTENT: Final = "220%"
LIGHT_ELEVATION: Final = 35.0

FIRE_COLORS: Final = ("#fff3b0", "#ffb703", "#fb5607", "#c1121f", "#6a040f")
FIRE_FREQUENCIES: Final = ((0.02, 0.05), (0.024, 0.065), (0.018, 0.058), (0.02, 0.05))
FIRE_HEAT: Final = 3.0
FIRE_GLOW: Final = ("#ff7b00", 4.0)
FIRE_DURATION: Final = 1.2

ICE_COLORS: Final = ("#ffffff", "#caf0f8", "#90e0ef", "#0096c7", "#023e8a")
ICE_FROST: Final = ("#bde0fe", 2.5)
ICE_GLINT: Final = (1.5, 0.7, 24.0)
ICE_SWEEP: Final = (150.0, 330.0, 150.0)
ICE_DURATION: Final = 3.0

SMOKE_COLOR: Final = "#8d939b"
SMOKE_FREQUENCIES: Final = ((0.012, 0.05), (0.018, 0.07), (0.012, 0.05))
SMOKE_SCALES: Final = (5.0, 9.0, 5.0)
SMOKE_SOFTEN: Final = 0.6
SMOKE_HAZE: Final = (5.0, 0.45)
SMOKE_DURATION: Final = 4.0

METAL_EDGE: Final = ("#2f3338", 0.6)
METAL_LIGHT: Final = (40.0, 0.8, 18.0, 2.5)
METAL_ROUNDING: Final = 1.0
METAL_SHADOW: Final = (1.0, 0.4)
METAL_SWEEP: Final = (200.0, 250.0, 200.0)
METAL_DURATION: Final = 3.0

WIND_COLORS: Final = ("#e0fbfc", "#98c1d9", "#5c8fb0")
WIND_STREAK: Final = (8.0, 10.0, 0.55)
WIND_GUSTS: Final = (-6.0, -16.0, -6.0)
WIND_DURATION: Final = 1.6

SNOW_COLORS: Final = ("#ffffff", "#e8f1fb", "#bcd4ea")
SNOW_RIM: Final = 1.0
SNOW_FLAKES: Final = (0.18, 14.0)
SNOW_DENSITY: Final = -10.0
SNOW_GLOW: Final = (1.5, 0.6)
SNOW_FALL: Final = 60.0
SNOW_DURATION: Final = 3.0

NEON_TUBE: Final = 0.75
NEON_STROKE: Final = 1.0
NEON_FLICKER: Final = ("1", "1", "0.55", "1", "0.8", "1", "1")
NEON_DURATION: Final = 2.5

EMBOSS_DEPTH: Final = 2.5
EMBOSS_DURATION: Final = 6.0
EMBOSS_EDGE: Final = (0.25, 0.6)
EMBOSS_GRAIN: Final = 0.12
EMBOSS_SWEEP: Final = (200.0, 250.0, 200.0)
GLASS_DURATION: Final = 5.0
GLASS_RIM: Final = (0.7, 1.2)
GLASS_SHADOW: Final = (6.0, 10.0, 0.25)
GLASS_TINT: Final = (0.12, 0.45)
GRAIN_FREQUENCY: Final = 0.9
RETRO_DOTS: Final = (3.2, 1.1)
RETRO_DURATION: Final = 0.6
RETRO_EDGE: Final = 0.8
RETRO_GRAIN: Final = 0.3
RETRO_LEVELS: Final = 4
RETRO_PAPER: Final = "#f3e9d2"
RETRO_SEEDS: Final = (0, 1, 2, 3)
SPOTLIGHT_AMBIENT: Final = 0.2
SPOTLIGHT_BEAM: Final = (-0.6, 1.2, 12.0, 28.0)
SPOTLIGHT_DURATION: Final = 4.0
SPOTLIGHT_SWEEP: Final = (-0.1, 0.5, 1.1)
SPOTLIGHT_TINT: Final = 0.6
STICKER_BORDER: Final = "white"
STICKER_BORDER_WIDTH: Final = 4.0
STICKER_DURATION: Final = 3.0
STICKER_LIFT: Final = (2.0, 2.0, 4.0, 2.0, 2.0)
STICKER_SHADOW: Final = (2.0, 2.5, 0.35)
HOLOGRAM_COLORS: Final = ("#7df9ff", "#e0aaff", "#ffd6ff", "#b9fbc0", "#7df9ff")
"""The iridescent colors of a hologram foil, repeating."""
HOLOGRAM_ANGLE: Final = -30.0
"""Direction of the hologram's bands, in degrees."""
HOLOGRAM_GLOW: Final = 2.5
"""Blur of the hologram's glow, at reference size."""
HOLOGRAM_LINES: Final = (2.0, 0.22)
"""The hologram's scan lines: gap at reference size and darkness."""
HOLOGRAM_RIM: Final = (0.7, 0.8)
"""The hologram's rim: opacity and width at reference size."""
HOLOGRAM_FLICKER: Final = ("1", "1", "0.85", "1", "1", "0.92", "1")
"""Opacities the hologram flickers through."""
HOLOGRAM_DURATION: Final = 4.0
"""Seconds for the hologram's colors to drift across and back."""
CRT_SHIFT: Final = 0.8
"""How far red and blue part on a CRT screen, at reference size."""
CRT_LINES: Final = (1.6, 0.3)
"""A CRT screen's scan lines: gap at reference size and darkness."""
CRT_GLOW: Final = 1.6
"""Blur of a CRT screen's phosphor glow, at reference size."""
CRT_FLICKER: Final = ("1", "0.94", "1", "1", "0.97", "1")
"""Opacities a CRT screen flickers through."""
CRT_DURATION: Final = 0.4
"""Seconds of one CRT flicker cycle."""
CUTOUT_ROUGHNESS: Final = 0.6
"""Height of the paper fibers of a cutout; the fibers widen with the element, so it stays as gentle."""
CUTOUT_SHADOW: Final = (1.5, 2.0, 0.35)
"""A cutout's shadow: drop and blur at reference size, and opacity."""
CUTOUT_FLUTTER: Final = (1.5, 1.5, 2.5, 1.5, 1.5)
"""Drops a cutout's shadow passes through as the paper flutters, at reference size."""
CUTOUT_DURATION: Final = 3.0
"""Seconds of one flutter of a cutout."""
RAINBOW_COLORS: Final = ("#ff595e", "#ffca3a", "#8ac926", "#1982c4", "#6a4c93", "#ff595e")
"""The colors of the rainbow effect, repeating."""
RAINBOW_GLOW: Final = 1.5
"""Blur of the rainbow's glow, at reference size."""
RAINBOW_DURATION: Final = 3.0
"""Seconds for the rainbow to scroll once across."""
