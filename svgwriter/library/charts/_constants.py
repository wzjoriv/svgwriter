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
    "LABEL_GAP",
    "LEGEND_GAP",
    "LEGEND_SWATCH",
    "LINE_MARKER",
    "NICE_STEPS",
    "PIE_LABEL_GAP",
    "SCATTER_OPACITY",
    "SCATTER_SIZE",
    "SCATTER_SIZES",
    "SERIES",
    "STACKED_AREA_OPACITY",
    "TEXT_MIDDLE",
    "TICKS",
    "TICK_ROTATION",
    "TITLE_GAP",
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
"""Baseline offset, as a fraction of the font size, that centres a line of text on a point."""
TICK_ROTATION: Final = -40.0
"""Angle of category labels too wide to sit side by side."""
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
LEGEND_GAP: Final = 16.0
"""Space between legend entries side by side."""
TITLE_GAP: Final = 4.0
