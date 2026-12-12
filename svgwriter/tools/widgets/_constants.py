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
    "NUMBER_TYPES",
    "PAINT_NAMES",
    "TEXT_CONTROL",
    "OPACITY_NAMES",
    "REQUIRED_START",
    "FRACTION_SPAN",
    "ZERO_SPAN",
    "ERROR_STYLE",
    "GIF_SUFFIX",
    "HEADLESS_NOTE",
    "IMAGE_SHEET",
    "IMAGE_STYLE",
    "CONTROLS_WIDTH",
    "GRID_COLUMNS",
    "GRID_GAP",
    "LABEL_WIDTH",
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
REQUIRED_START: Final = 50
"""Where a numeric parameter without a default starts, on a slider from 0 to twice that."""
ZERO_SPAN: Final = 100
"""The least reach of an inferred slider from 0, so linked edits of a value fit."""
FRACTION_SPAN: Final = 1
"""The least reach of an inferred slider for a float below 1 in size."""
NUMBER_TYPES: Final = frozenset({"int", "float", "Real", "Number", "Length", "LengthLike"})
"""Annotation names that make a parameter without a default numeric, so it gets a starting value."""
PAINT_NAMES: Final = frozenset({"fill", "stroke", "color", "stop-color", "flood-color", "lighting-color"})
"""Attributes that get a colour picker in ``element.explore()``."""
TEXT_CONTROL: Final = "text"
"""The control ``element.explore()`` gives the text an element holds."""
OPACITY_NAMES: Final = frozenset({"opacity", "fill-opacity", "stroke-opacity", "stop-opacity", "flood-opacity"})

DEBOUNCE_SECONDS: Final = 0.08
HEADLESS_NOTE: Final = ("svgwriter: no display here, so explore shows no controls; run it in a notebook or on a "
                         "desktop, or read .values and .code() from the returned view")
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
IMAGE_SHEET: Final = "drawing.css"
"""The style sheet, in ``assets/``, that keeps a drawing inside the notebook panel."""
IMAGE_STYLE: Final = "width:100%;overflow:auto"
ERROR_STYLE: Final = "color:#b91c1c;white-space:pre-wrap;font-size:12px;margin:4px 0"
