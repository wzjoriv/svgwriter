"""
Constants for ``vecscript.library.gradients``: sampling, palettes and finishes.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "AURORA",
    "FIRE",
    "FOREST",
    "GLASS_BANDS",
    "NEON",
    "PASTEL_CHROMA",
    "PASTEL_LIGHTNESS",
    "SKY",
    "SUNRISE",
    "IRIDESCENT_CHROMA",
    "IRIDESCENT_LIGHTNESS",
    "IRIDESCENT_STEPS",
    "METAL_BANDS",
    "MESH_CORNERS",
    "MESH_REACH",
    "OCEAN",
    "SPACE",
    "SUNSET",
]

SPACE: Final = "oklch"
SUNSET: Final = ("#2b1055", "#d53369", "#ff7e5f", "#feb47b", "#ffe29f")
OCEAN: Final = ("#e0f7fa", "#4dd0e1", "#0288d1", "#01579b", "#0a1931")
METAL_BANDS: Final = ((0.0, 0.35), (0.22, -0.25), (0.45, 0.45), (0.5, -0.1), (0.72, 0.2), (1.0, -0.35))
IRIDESCENT_LIGHTNESS: Final = 0.82
IRIDESCENT_CHROMA: Final = 0.12
MESH_REACH: Final = 0.9
IRIDESCENT_STEPS: Final = 6
MESH_CORNERS: Final = ((0, 0), (1, 0), (1, 1), (0, 1))
SUNRISE: Final = ("#3a5c9e", "#8fa9d6", "#f4c6a5", "#ffb37a", "#ffd88a")
SKY: Final = ("#1f6fc2", "#5aa2e3", "#a8d1f2", "#e6f2fb")
AURORA: Final = ("#120b33", "#3d2a85", "#1f9e8f", "#6ff0b0", "#123a3f", "#071423")
FIRE: Final = ("#fff3b0", "#ffc23d", "#f6711f", "#c8250e", "#5a0a0a")
FOREST: Final = ("#d6e8a4", "#86b862", "#3f7d3c", "#1b3d26")
NEON: Final = ("#ff2bd6", "#7b2bff", "#00e5ff")
PASTEL_LIGHTNESS: Final = 0.9
PASTEL_CHROMA: Final = 0.07
GLASS_BANDS: Final = ((0.0, 0.6), (0.48, 0.25), (0.5, 0.06), (1.0, 0.16))
"""Offset and opacity of each stop of the glass highlight: bright above a sharp edge at the middle, clear below."""
