"""
Constants for ``svgwriter.tools.widgets``: control defaults, inference rules, redraw timing and the notebook panel.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BOUNDS_SAMPLES",
    "CONTROLS_ATTRIBUTE",
    "DEBOUNCE_SECONDS",
    "DEFAULT_COLOR",
    "ERROR_STYLE",
    "GIF_SUFFIX",
    "IMAGE_RULE",
    "IMAGE_STYLE",
    "CONTROLS_WIDTH",
    "GRID_COLUMNS",
    "GRID_GAP",
    "LABEL_WIDTH",
    "MULTI_ROWS",
    "PANEL_SUMMARY",
    "READOUT_WIDTH",
    "RENDER_CACHE",
    "SEGMENTED_MAX",
    "SEGMENTED_WRAP",
    "SLIDER_SPAN",
    "SLIDER_STEPS",
    "SWATCH_BLANK",
    "SWATCH_CHECK",
    "SWATCH_SIZE",
    "SWEEP_DURATION",
]

CONTROLS_ATTRIBUTE: Final = "__svgwriter_controls__"

SLIDER_STEPS: Final = 100
SLIDER_SPAN: Final = 2
SEGMENTED_MAX: Final = 4
SEGMENTED_WRAP: Final = 6
DEFAULT_COLOR: Final = "#000000"

DEBOUNCE_SECONDS: Final = 0.08
RENDER_CACHE: Final = 64

SWEEP_DURATION: Final = 2.0
BOUNDS_SAMPLES: Final = 9
GIF_SUFFIX: Final = ".gif"

GRID_COLUMNS: Final = "1fr"
"""One column of controls beside the drawing, as in the preview page."""
CONTROLS_WIDTH: Final = "340px"
"""Width of the controls column; narrower cells wrap it under the drawing."""
GRID_GAP: Final = "4px 24px"
LABEL_WIDTH: Final = "96px"
READOUT_WIDTH: Final = "64px"
PANEL_SUMMARY: Final = "Controls for {names}; they appear while the notebook runs."
SWATCH_CHECK: Final = "✓"
"""The mark on the chosen swatch, drawn as the button text in black or white by the chip's lightness."""
SWATCH_BLANK: Final = " "
"""The text of the other swatches: not empty, as the notebook's button keeps its old text when given ``""``."""
SWATCH_SIZE: Final = "28px"
MULTI_ROWS: Final = 8
"""The most rows a several-option list shows before it scrolls."""
IMAGE_STYLE: Final = "width:100%;overflow:auto"
IMAGE_RULE: Final = "<style>.svgwriter-drawing svg{max-width:100%;height:auto}</style>"
ERROR_STYLE: Final = "color:#b91c1c;white-space:pre-wrap;font-size:12px;margin:4px 0"
