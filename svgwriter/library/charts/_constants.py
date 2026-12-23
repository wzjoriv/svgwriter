"""
Constants for ``svgwriter.library.charts``: default sizes, spacing, tick choice and marks.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "AREA_OPACITY",
    "AXIS_GAP",
    "BAR_GAP",
    "BAR_RADIUS",
    "BATCH_FROM",
    "CHART_HEIGHT",
    "CHART_WIDTH",
    "DONUT_HOLE",
    "GROUP_GAP",
    "HELD",
    "LABEL_GAP",
    "COLORBAR_SIZE",
    "COLORBAR_THICKNESS",
    "LEGEND_GAP",
    "LEGEND_LINE",
    "LEGEND_SWATCH",
    "LINE_MARKER",
    "MIN_PLOT",
    "NOTE_ARROW",
    "NOTE_CLEAR",
    "NOTE_HEAD",
    "NOTE_HEAD_ANGLE",
    "NOTE_OFFSET",
    "NICE_STEPS",
    "PLACED",
    "PLOT",
    "PIE_LABEL_GAP",
    "SCATTER_OPACITY",
    "SCATTER_SIZE",
    "SCATTER_SIZES",
    "SERIES",
    "STACKED_AREA_OPACITY",
    "TEXT_MIDDLE",
    "TICKS",
    "TICK_CLEARANCE",
    "TICK_ROTATION",
    "TITLE_GAP",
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
NICE_STEPS: Final = (1.0, 2.0, 2.5, 5.0, 10.0)
"""Step mantissas a value axis picks from: ticks fall on 1, 2, 2.5 or 5 times a power of ten."""
AXIS_GAP: Final = 6.0
"""Space between the plot and its tick labels."""
LABEL_GAP: Final = 8.0
"""Space between tick labels and the axis title."""
TEXT_MIDDLE: Final = 0.35
"""Baseline offset, as a fraction of the font size, that centers a line of text on a point."""
TICK_ROTATION: Final = -40.0
"""Angle of category labels too wide to sit side by side."""
TICK_CLEARANCE: Final = 1.3
"""Room, in font sizes, between stacked or slanted tick labels; closer labels are thinned to every n-th."""
BAR_GAP: Final = 0.25
"""Share of each category's band left empty between bars."""
GROUP_GAP: Final = 0.06
"""Share of a bar's slot left empty between grouped bars."""
BAR_RADIUS: Final = 2.0
BATCH_FROM: Final = 64
"""Marks per series from which bars and markers are written as one numpy batch."""
LINE_MARKER: Final = 3.5
AREA_OPACITY: Final = 0.22
STACKED_AREA_OPACITY: Final = 0.85
SCATTER_SIZE: Final = 6.0
SCATTER_SIZES: Final = (4.0, 22.0)
"""Smallest and largest dot diameter when the size follows a value."""
SCATTER_OPACITY: Final = 0.75
DONUT_HOLE: Final = 0.6
PIE_LABEL_GAP: Final = 10.0
LEGEND_SWATCH: Final = 10.0
COLORBAR_SIZE: Final = 200.0
"""Length of a color bar along its colormap."""
COLORBAR_THICKNESS: Final = 10.0
"""Thickness of a color bar across its colormap."""
LEGEND_GAP: Final = 16.0
"""Space between legend entries side by side."""
TITLE_GAP: Final = 4.0
MIN_PLOT: Final = 10.0
"""Smallest plot area side, kept when labels leave no room."""
NOTE_OFFSET: Final = (0.0, -28.0)
"""Default offset of a note's text from its data point."""
NOTE_HEAD: Final = 5.0
"""Length of the arrowhead strokes of a note."""
NOTE_ARROW: Final = 4.0
"""Gap left between a note's arrow and its text and point."""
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
PLOT: Final = "_chart_plot"
"""Instance field of a layer: a weak reference to the plot holding it, which redraws when the layer changes."""
PLACED: Final = "_chart_placed"
"""Instance field of a layer while its plot draws it: the shared plot area and its first color slot."""
HELD: Final = "_chart_held"
"""Instance field of a plot: the layers it drew last, released to stand alone when they leave it."""
