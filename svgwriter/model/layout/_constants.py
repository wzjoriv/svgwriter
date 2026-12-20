"""
Constants for layout groups: alignment and distribution names, track keywords and resizable tags.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from ...types import SizingMode

__all__ = [
    "ALIGNMENTS",
    "BASELINE",
    "STACK_ALIGNMENTS",
    "ALIGN_SHARE",
    "AUTO",
    "CENTER",
    "DISTRIBUTIONS",
    "ELLIPSIS",
    "END",
    "FR",
    "GRID_ALIGN",
    "GEOMETRY",
    "IMPLICIT_TRACK",
    "LINE_HEIGHT",
    "MEASURES",
    "OVERFLOW_TOLERANCE",
    "OVERFLOW_NEED",
    "OVERFLOW_WARNED",
    "BOX_ALIGN",
    "CALLOUT_PADDING",
    "CALLOUT_RADIUS",
    "CALLOUT_TAIL",
    "CALLOUT_TAIL_OFFSET",
    "CALLOUT_TARGET_GAP",
    "CASCADE_OFFSET",
    "DEBUG_CLASS",
    "DEBUG_COLORS",
    "DEBUG_FONT_SIZE",
    "DEBUG_OPACITY",
    "TIMED_VISIBILITY",
    "TRACKS",
    "SEED_RANGE",
    "POINTS",
    "RESIZABLE_TAGS",
    "SPACE_AROUND",
    "SPACE_BETWEEN",
    "SPACE_EVENLY",
    "SPACER_GROW",
    "STACK_ALIGN",
    "START",
    "STRETCH",
    "TEXT_ALIGN",
    "TEXT_ALIGNS",
    "TOLERANCE",
    "VISUAL",
]

VISUAL: Final = "visual"
"""Layouts measure children by their visual box unless told otherwise."""
GEOMETRY: Final = "geometry"
MEASURES: Final[tuple[SizingMode, ...]] = (VISUAL, GEOMETRY)
"""The boxes a layout can measure children by."""

START: Final = "start"
CENTER: Final = "center"
END: Final = "end"
STRETCH: Final = "stretch"
BASELINE: Final = "baseline"
SPACE_BETWEEN: Final = "space_between"
SPACE_AROUND: Final = "space_around"
SPACE_EVENLY: Final = "space_evenly"

ALIGNMENTS: Final = (START, CENTER, END, STRETCH)
"""Placement of a child across its slot (the cross axis of a stack, either axis of a grid cell)."""
STACK_ALIGNMENTS: Final = (*ALIGNMENTS, BASELINE)
"""The alignments a stack takes: those of a grid cell, and ``"baseline"`` (rows only)."""
DISTRIBUTIONS: Final = (START, CENTER, END, SPACE_BETWEEN, SPACE_AROUND, SPACE_EVENLY)
"""Distribution of free space along a stack's main axis."""

ALIGN_SHARE: Final = {START: 0.0, CENTER: 0.5, END: 1.0, STRETCH: 0.0, BASELINE: 0.0}
"""Fraction of the free space placed before a child for each alignment."""

STACK_ALIGN: Final = START
"""Default cross-axis alignment of a stack."""
GRID_ALIGN: Final = STRETCH
"""Default alignment of a child in its grid cell."""

AUTO: Final = "auto"
"""Track sized to its largest child."""
FR: Final = "fr"
"""Suffix of a flexible track (``"1fr"``, ``"2fr"``)."""
IMPLICIT_TRACK: Final = "1fr"
"""Size of tracks given only by a count, or created for children past the explicit rows."""

SPACER_GROW: Final = 1.0
"""Default share of the free space a spacer takes."""

RESIZABLE_TAGS: Final = frozenset({"rect", "image"})
"""Tags whose ``width`` and ``height`` a layout may set to stretch them."""

TOLERANCE: Final = 1e-9
"""Moves and resizes smaller than this are skipped, so laying out twice changes nothing."""

POINTS: Final[dict[str, tuple[float, float]]] = {
    "center": (0.5, 0.5),
    "top_left": (0.0, 0.0), "top": (0.5, 0.0), "top_right": (1.0, 0.0),
    "left": (0.0, 0.5), "right": (1.0, 0.5),
    "bottom_left": (0.0, 1.0), "bottom": (0.5, 1.0), "bottom_right": (1.0, 1.0),
}
"""Points of a box as fractions of its width and height: where a box aligns or pins a child."""
BOX_ALIGN: Final = "center"
"""Default alignment of the children of a box."""

CALLOUT_TAIL: Final = "bottom-left"
"""Default point of a callout's box its tail starts from."""
CALLOUT_TAIL_OFFSET: Final = (16, 14)
CALLOUT_TARGET_GAP: Final = 4
"""Space between a callout's tail tip and the element it points at."""
"""Default place of a callout's tail tip from that point, right and down."""
CALLOUT_PADDING: Final = 8
"""Default space between a callout's outline and its content."""
CALLOUT_RADIUS: Final = 8
"""Default corner radius of a callout's box."""

CASCADE_OFFSET: Final = (8, 8)
"""Default step from one child of a cascade to the next, right and down."""
SEED_RANGE: Final = 2**32
"""Seeds a cascade picks for itself (to keep its random angles across arrangements) lie below this."""

LINE_HEIGHT: Final = 1.2
"""Default distance between the baselines of wrapped lines, as a multiple of the font size."""
ELLIPSIS: Final = "…"
"""Default mark ending text cut short by ``max_lines``."""
TEXT_ALIGN: Final = START
TEXT_ALIGNS: Final = (START, CENTER, END)
"""Horizontal placement of wrapped lines."""


ROUND_RADIUS: Final = 0.4
"""A ``"round"`` callout's corner radius, as a fraction of its box's shorter side."""

DEBUG_COLORS: Final = {"content": "#60a5fa", "padding": "#4ade80", "gap": "#f472b6", "outline": "#ef4444"}
"""Colors of a layout's debug overlay: its content box, padding, gaps, and outline and labels."""
DEBUG_OPACITY: Final = 0.3
"""Fill opacity of the debug overlay's areas, so the drawing shows through."""
DEBUG_FONT_SIZE: Final = 7.0
"""Font size of the debug overlay's size labels, in CSS pixels."""
DEBUG_CLASS: Final = "svgwriter-debug"
"""Class of the debug overlay's group, to find or style it."""
OVERFLOW_TOLERANCE: Final = 1e-6
"""Children wider or taller than a fixed layout size by more than this share of it overflow it."""
OVERFLOW_NEED: Final = "_overflow_need"
"""Instance field of a layout: the content size its last arrangement needed and the size it had."""
OVERFLOW_WARNED: Final = "_overflow_warned"
"""Instance field of a layout that has warned it overflows, so it warns once."""

TIMED_VISIBILITY: Final = frozenset({"visibility", "display"})
"""Properties a ``<set>`` switches to show a child only part of the time (frames of a baked animation)."""

TRACKS: Final = "_drawn_tracks"
"""Instance field of a grid: the start and size of each column and row it last drew, for the debug overlay."""
