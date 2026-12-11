"""
Constants for the shared element behaviour: attributes left out of copies and the default stroke width and the
non-box pivot names.
"""

from __future__ import annotations

from typing import Final

__all__ = ["ACROSS_COLUMNS", "ACROSS_ROWS", "BASELINE", "BASELINE_POINTS", "DEFAULT_STROKE_WIDTH", "NOT_COPIED", "ORIGIN"]

NOT_COPIED: Final = frozenset({"id", "transform", "clip-path"})
DEFAULT_STROKE_WIDTH: Final = 1.0
ORIGIN: Final = "origin"
"""Pivot name for the local ``(0, 0)``."""
BASELINE: Final = "baseline"
"""Pivot name for the start of a text's first baseline."""
ACROSS_COLUMNS: Final = ("center", "left", "right")
"""``align=`` choices of ``below`` and ``above``: which vertical lines meet."""
ACROSS_ROWS: Final = ("center", "top", "bottom", "baseline")
"""``align=`` choices of ``right_of`` and ``left_of``: which horizontal lines meet."""
BASELINE_POINTS: Final = {"baseline_left": 0.0, "baseline_center": 0.5, "baseline_right": 1.0}
"""Points on a text's first baseline, as fractions of its box width from the left."""
