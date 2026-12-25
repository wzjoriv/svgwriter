"""
Constants for ``vecscript.library.charts``: default sizes, spacing, tick choice and marks.
"""

from __future__ import annotations

import re
from typing import Final

__all__ = [
    "AREA_OPACITY",
    "BATCH_FROM",
    "CHART_HEIGHT",
    "CHART_WIDTH",
    "HELD",
    "COLORBAR_SIZE",
    "LEGEND_LINE",
    "MIN_PLOT",
    "NOTE_CLEAR",
    "NOTE_HEAD_ANGLE",
    "NOTE_OFFSET",
    "NICE_STEPS",
    "PLACED",
    "PLOT",
    "SCATTER_OPACITY",
    "SCATTER_SIZES",
    "SERIES",
    "STACKED_AREA_OPACITY",
    "TEXT_MIDDLE",
    "TICKS",
    "TICK_CLEARANCE",
    "TIME_PATTERN",
    "TITLE_ALIGNS",
    "VALUE_HEADROOM",
    "VALUE_ROOM",
    "WEEK_START",
]

CHART_WIDTH: Final = 360.0
CHART_HEIGHT: Final = 220.0
SERIES: Final = 8
"""Series roles in every theme (``chart.series.1`` ... ``chart.series.8``); later series reuse them in turn."""
TICKS: Final = 5
"""Tick count a value axis aims for; the nice step decides the exact count."""
TITLE_ALIGNS: Final = ("start", "center", "end")
"""Placements of a chart title's lines across its width, in the words every ``text_align`` takes."""
NICE_STEPS: Final = (1.0, 2.0, 2.5, 5.0, 10.0)
"""Step mantissas a value axis picks from: ticks fall on 1, 2, 2.5 or 5 times a power of ten."""
TEXT_MIDDLE: Final = 0.35
"""Baseline offset, as a fraction of the font size, that centers a line of text on a point."""
TICK_CLEARANCE: Final = 1.3
"""Room, in font sizes, between stacked or slanted tick labels; closer labels are thinned to every n-th."""
BATCH_FROM: Final = 64
"""Marks per series from which bars and markers are written as one numpy batch."""
AREA_OPACITY: Final = 0.22
STACKED_AREA_OPACITY: Final = 0.85
SCATTER_SIZES: Final = (4.0, 22.0)
"""Smallest and largest dot diameter when the size follows a value."""
SCATTER_OPACITY: Final = 0.75
COLORBAR_SIZE: Final = 200.0
"""Length of a color bar along its colormap."""
MIN_PLOT: Final = 10.0
"""Smallest plot area side, kept when labels leave no room."""
NOTE_OFFSET: Final = (0.0, -28.0)
"""Default offset of a note's text from its data point."""
VALUE_HEADROOM: Final = 0.12
"""Share of the value range added past the largest values when they are labeled, so no label meets the last
gridline."""
VALUE_ROOM: Final = 1.6
"""Space kept above the plot for value labels, in value font sizes."""
LEGEND_LINE: Final = 1.4
"""Length of a line swatch, in swatch sizes."""
NOTE_HEAD_ANGLE: Final = 26.0
"""Angle in degrees between a note's arrow and each stroke of its head."""
NOTE_CLEAR: Final = 0.8
"""Space kept clear around a note's text before its arrow starts, in note font sizes."""
TIME_UNITS: Final = {"second": 1.0, "minute": 60.0, "hour": 3600.0, "day": 86400.0, "month": 2629746.0,
                     "year": 31556952.0}
"""Length of each calendar unit in seconds (months and years on average), to pick a tick step."""
TIME_STEPS: Final = (("second", 1), ("second", 2), ("second", 5), ("second", 10), ("second", 15), ("second", 30),
                     ("minute", 1), ("minute", 2), ("minute", 5), ("minute", 10), ("minute", 15), ("minute", 30),
                     ("hour", 1), ("hour", 2), ("hour", 3), ("hour", 4), ("hour", 6), ("hour", 12),
                     ("day", 1), ("day", 2), ("day", 7), ("month", 1), ("month", 3), ("month", 6), ("year", 1))
"""Tick steps a time axis picks from, shortest first; each divides the next unit, so ticks fall on round
wall-clock times (08:00, 10:00, 12:00). Past a year it steps by nice numbers of years."""
WEEK_START: Final = 4
"""Days from 1970-01-01 (a Thursday) to the first Monday: weekly ticks fall on Mondays."""
TIME_FORMATS: Final = {"second": "%H:%M:%S", "minute": "%H:%M", "hour": "%H:%M", "day": "%b %d", "month": "%b %Y",
                       "year": "%Y"}
"""Tick label format (``strftime``) for each step unit."""
TIME_PATTERN: Final = re.compile(r"%[A-Za-z]")
"""A ``strftime`` directive, which marks a format as one for a time axis."""
PLOT: Final = "_chart_plot"
"""Instance field of a layer: a weak reference to the plot holding it, which redraws when the layer changes."""
PLACED: Final = "_chart_placed"
"""Instance field of a layer while its plot draws it: the shared plot area and its first color slot."""
HELD: Final = "_chart_held"
"""Instance field of a plot: the layers it drew last, released to stand alone when they leave it."""
