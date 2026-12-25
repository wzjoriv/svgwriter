"""
Constants for ``vecscript.library.patterns``: default spacings, sizes and sampling.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BRICK_HEIGHT",
    "BRICK_WIDTH",
    "CLOUDS",
    "GRAIN_AMOUNT",
    "MARBLE",
    "PAPER",
    "PAPER_BLOTCH",
    "PAPER_FIBER",
    "PLAID_BANDS",
    "SHADE_OPACITY",
    "TEXTURE_TILE",
    "TILE_GAP",
    "TURBULENCE_CONTRAST",
    "TURBULENCE_SCALE",
    "WOOD",
    "WOOD_RINGS",
    "DEFAULT_ANGLE",
    "DEFAULT_GAP",
    "DOT_RADIUS",
    "FALLBACK_INK",
    "LINE_WIDTH",
    "NOISE_CELL",
    "NOISE_DENSITY",
    "NOISE_FAINTEST",
    "NOISE_TILE",
    "ROLE",
    "WAVE_AMPLITUDE",
    "WAVE_LENGTH",
    "WAVE_SAMPLES",
]

ROLE: Final = "pattern"
FALLBACK_INK: Final = "black"
DEFAULT_ANGLE: Final = 45.0
DEFAULT_GAP: Final = 6.0
LINE_WIDTH: Final = 1.0
DOT_RADIUS: Final = 1.5
WAVE_LENGTH: Final = 16.0
WAVE_AMPLITUDE: Final = 3.0
WAVE_SAMPLES: Final = 24
NOISE_TILE: Final = 32
NOISE_CELL: Final = 2.0
NOISE_DENSITY: Final = 0.5
NOISE_FAINTEST: Final = 0.2
TILE_GAP: Final = 1.0
"""Space left between the pieces of a tiling (bricks, hexagons, triangles), showing the background."""
SHADE_OPACITY: Final = 0.55
"""Opacity of the second tone of two-tone tilings (the downward triangles, every other diamond)."""
BRICK_WIDTH: Final = 16.0
BRICK_HEIGHT: Final = 8.0
PLAID_BANDS: Final = ((0.0, 0.34, 0.45), (0.42, 0.06, 0.6), (0.56, 0.06, 0.6), (0.74, 0.12, 0.3))
"""Each band of a plaid as its start and width, shares of the tile, and its opacity; drawn across and down."""
TEXTURE_TILE: Final = 512.0
"""Side of the tile of noise and textures: large, so most shapes hold one tile and show no seam."""
TURBULENCE_SCALE: Final = 24.0
TURBULENCE_CONTRAST: Final = 1.5
GRAIN_AMOUNT: Final = 0.35
PAPER: Final = "#f5f0e4"
PAPER_FIBER: Final = 3.0
PAPER_BLOTCH: Final = 40.0
CLOUDS: Final = ("#ffffff", "#4a8fd8")
MARBLE: Final = ("#6b6f7a", "#f2f0ec")
WOOD: Final = ("#5a3417", "#c8965a")
WOOD_RINGS: Final = (0.0, 1.0, 0.0, 0.8, 0.0, 1.0, 0.0, 0.7, 0.0, 1.0, 0.0)
"""Grain lines of wood: the noise's level mapped to opacity, rising and falling into separate lines."""
