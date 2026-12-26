"""
Constants for ``vecscript.library.icons``: the drawing grid, the stroke and the trimming accuracy.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BOARD",
    "GAP",
    "GRID",
    "INK",
    "LINK",
    "NAME",
    "PART",
    "PREVIEW_COLOR",
    "PREVIEW_SIZE",
    "SAMPLES",
    "SHAPES_SET",
    "SIDE",
    "STROKE",
    "STYLE",
    "SYMBOL_PREFIX",
    "VARIANT_SUFFIX",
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
SHAPES_SET: Final = "shapes"
"""The set of the ``vs.paths`` shapes; a short name finds one of them only when no other set has it."""
NAME: Final = "_icon_name"
"""Instance field holding the full name of the icon an :class:`Icon` draws."""
PART: Final = "_icon_part"
"""Instance field naming the part an element of an icon is."""
BOARD: Final = "_icon_board"
"""Instance field keeping the drawing an :class:`Icon` measures in place of its ``<use>``."""
SIDE: Final = "_icon_side"
"""Instance field holding an :class:`Icon`'s width and height in user units: the square layouts measure it by."""
LINK: Final = "_icon_link"
"""Instance field marking the ``<use>`` through which an :class:`Icon` shows its symbol."""
SYMBOL_PREFIX: Final = "icon-"
"""Start of the id of an icon's symbol, followed by its full name with dashes for dots (``icon-weather-rain``)."""
VARIANT_SUFFIX: Final = "-filled"
"""End of the id of the symbol of an icon's solid variant."""
PREVIEW_SIZE: Final = 48.0
"""Width of an icon on the catalog sheet."""
PREVIEW_COLOR: Final = "#334155"
"""Color of the icons on the catalog sheet."""
