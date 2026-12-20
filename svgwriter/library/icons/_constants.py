"""
Constants for ``svgwriter.library.icons``: the drawing grid, the stroke and the trimming accuracy.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "GAP",
    "GRID",
    "INK",
    "NAME",
    "PART",
    "PREVIEW_COLOR",
    "PREVIEW_SIZE",
    "SAMPLES",
    "STROKE",
    "STYLE",
]

GRID: Final = 24.0
"""Width and height of the square every icon is drawn in, in grid units."""
STROKE: Final = 2.0
"""Stroke width of every line, in grid units."""
INK: Final = "currentColor"
"""The paint of every line and filled shape: the inherited ``color``."""
STYLE: Final = {"fill": "none", "stroke": INK, "stroke_width": STROKE, "stroke_linecap": "round",
                "stroke_linejoin": "round"}
"""The presentation attributes an icon's group starts with."""
GAP: Final = 1.5
"""Clear space kept around a shape that sits in front of another, in grid units."""
SAMPLES: Final = 96
"""Points tested along each curve when trimming it where a front shape hides it."""
NAME: Final = "_icon_name"
"""Instance field holding the full name of the icon an :class:`Icon` draws."""
PART: Final = "_icon_part"
"""Instance field naming the part an element of an icon is."""
PREVIEW_SIZE: Final = 48.0
"""Width of an icon on the catalog sheet."""
PREVIEW_COLOR: Final = "#334155"
"""Color of the icons on the catalog sheet."""
