"""
Constants for ``svgwriter.tools.cli``: defaults, tables and patterns.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "COMMON_SIZES",
    "CUSTOM_SIZE",
    "DEFAULT_CANVAS",
    "DEFAULT_FONT",
    "DEFAULT_TEXT_SIZE",
    "DOCTOR_BACKEND_IN_USE",
    "DOCTOR_BACKEND_MISSING",
    "DOCTOR_COLUMNS",
    "DOCTOR_FEW_FAMILIES",
    "DOCTOR_MARKS",
    "EXIT_ERROR",
    "EXIT_FAILURE",
    "DEFAULT_PRESET",
    "FRAME_FORMAT",
    "JSON_INDENT",
    "KEEP_CHOICE",
    "PRESET_COLUMN",
    "RUN_DRAWING",
    "RUN_FORMAT",
    "RUN_NAME",
    "RUN_POLL_SECONDS",
    "RUN_SCHEMA",
    "RUN_STDIN_NAME",
    "STANDARD_STREAM",
    "SIZE_COLUMN",
    "SIZE_SEPARATOR",
    "STROKE_WIDTH",
    "TEXT_MARGIN",
]

DEFAULT_CANVAS: Final = 200.0
STROKE_WIDTH: Final = 2

FRAME_FORMAT: Final = "png"
EXIT_FAILURE: Final = 1
EXIT_ERROR: Final = 2
DEFAULT_TEXT_SIZE: Final = 48.0
DEFAULT_FONT: Final = "sans-serif"
TEXT_MARGIN: Final = 4.0
SIZE_COLUMN: Final = 20
PRESET_COLUMN: Final = 12
DEFAULT_PRESET: Final = "blank"
SIZE_SEPARATOR: Final = ","
DOCTOR_COLUMNS: Final = (12, 60)
"""Width of the capability name column and the longest version shown by ``doctor``."""
DOCTOR_MARKS: Final = {True: "ok  ", False: "--  "}
DOCTOR_BACKEND_IN_USE: Final = "in use"
"""How ``doctor`` marks the backend a call would use now."""
DOCTOR_BACKEND_MISSING: Final = "not here"
"""How ``doctor`` marks a backend that cannot run on this machine."""
DOCTOR_FEW_FAMILIES: Final = 10
"""Below this many installed families, ``doctor`` suggests the distribution's font packages."""
JSON_INDENT: Final = 2
RUN_SCHEMA: Final = 1
"""Version of the ``svgwriter run --json`` report; it grows only by new keys until this number changes."""
RUN_NAME: Final = "__svgwriter_run__"
"""``__name__`` of a script under ``svgwriter run``, so code guarded by ``if __name__ == "__main__":`` stays out."""
RUN_DRAWING: Final = "doc"
"""The module-level name ``svgwriter run`` takes the drawing from, unless ``SCRIPT:NAME`` names another."""
RUN_FORMAT: Final = "svg"
RUN_STDIN_NAME: Final = "<stdin>"
RUN_POLL_SECONDS: Final = 0.3
"""How often ``svgwriter run --watch`` checks the script for a save."""
STANDARD_STREAM: Final = "-"
KEEP_CHOICE: Final = "the preset's own"
CUSTOM_SIZE: Final = "custom width and height"
COMMON_SIZES: Final = ("a4", "a3", "a5", "letter", "slide-16:9", "slide-4:3", "video-1080p", "instagram-post",
                       "og-image", "icon")
"""Named sizes the arrow-key prompt lists first; ``svgwriter sizes`` has them all."""

