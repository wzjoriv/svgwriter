"""
Defaults of the ready-made interactions.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BRIGHTEN_AMOUNT",
    "ELEVATE_LEVEL",
    "HALO_RADIUS",
    "HOVER_OPACITY",
    "HOVER_SECONDS",
    "HOVER_STROKE_WIDTH",
    "LIFT_HEIGHT",
    "LIFT_LEVEL",
    "PRESS_OPACITY",
    "PRESS_SECONDS",
    "REVEAL_SECONDS",
    "TILT_ANGLE",
    "ZOOM_FACTOR",
]

HOVER_OPACITY: Final = 0.85
"""Opacity of a button under the pointer."""
PRESS_OPACITY: Final = 0.6
"""Opacity at the bottom of a button's press flash."""
PRESS_SECONDS: Final = 0.15
"""Length of a button's press flash."""
HOVER_STROKE_WIDTH: Final = 3.0
"""Outline width of a highlighted element."""
ELEVATE_LEVEL: Final = 2.0
"""How high an elevated element seems to float under the pointer (the ``elevation`` filter's level)."""
BRIGHTEN_AMOUNT: Final = 1.15
"""Brightness factor of a brightened element under the pointer."""
HALO_RADIUS: Final = 4.0
"""Blur radius of the halo round an element under the pointer."""
REVEAL_SECONDS: Final = 0.15
"""How long a revealed element takes to fade in, and to fade out."""
HOVER_SECONDS: Final = 0.15
"""How long a lifted, zoomed or tilted element takes to move under the pointer, and to move back."""
LIFT_HEIGHT: Final = 3.0
"""How far a lifted element rises under the pointer, in user units."""
LIFT_LEVEL: Final = 2.0
"""How high the shadow under a lifted element makes it seem (the ``elevation`` filter's level)."""
ZOOM_FACTOR: Final = 1.08
"""How much a zoomed element grows under the pointer."""
TILT_ANGLE: Final = 4.0
"""Degrees a tilted element turns under the pointer."""
