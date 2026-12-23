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
    "HOVER_STROKE_WIDTH",
    "PRESS_OPACITY",
    "PRESS_SECONDS",
    "REVEAL_SECONDS",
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
