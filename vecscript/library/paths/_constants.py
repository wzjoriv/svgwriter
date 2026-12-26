"""
Constants for ``vecscript.library.paths``: defaults, tables and patterns.
"""

from __future__ import annotations

import math
from typing import Final

__all__ = [
    "CLOUD_BUMPS",
    "CLOUD_HEIGHT",
    "CYLINDER_CAP",
    "PAGE_WAVE",
    "PARALLELOGRAM_SLANT",
    "RIBBON_NOTCH",
    "SEAL_BUMPS",
    "SEAL_DEPTH",
    "ARC_ATTRIBUTES",
    "ARC_KINDS",
    "DEGREE_PRECISION",
    "ARC_MAX_SEGMENTS",
    "ARC_MIN_RADIUS",
    "ARC_TURN_PARTS",
    "ARROW_HEAD_ANGLE",
    "CLOUD_BUMP",
    "ROUND_RADIUS",
    "SAME_POINT",
    "THOUGHT_DOTS",
    "THOUGHT_CLEARANCE",
    "BOX_SAMPLE",
    "CALLOUT_TAIL_RATIO",
    "POINTER_TAIL_RATIO",
    "WAVY_SWING",
    "CROSS_THICKNESS_RATIO",
    "DASH_PATTERN",
    "DEFAULT_HEAD_SIZE",
    "DEFAULT_INNER_RATIO",
    "DEFAULT_STAR_POINTS",
    "DEFAULT_TEETH",
    "DOT_RADIUS",
    "FALLBACK_INK",
    "HEART_CURVES",
    "HEART_MIDLINE",
    "HEART_NOTCH",
    "MIN_SIDES",
    "PARAMETER_PRECISION",
    "PARAMETRIC_TYPE",
    "QUARTER_TURN",
    "ROUNDING_EPSILON",
    "SINE_CONTROL_X",
    "SINE_CONTROL_Y",
    "SPIRAL_SEGMENTS_PER_TURN",
    "STAR_ATTRIBUTES",
    "STAR_FLATSIDED",
    "STAR_HANDLE_REACH",
    "STAR_RANDOMIZED",
    "STAR_ROUNDED",
    "TOOTH_DEPTH_PITCH",
    "TOOTH_DEPTH_RATIO",
    "TOOTH_ROOT",
    "TOOTH_TIP",
    "WAVE_CYCLES",
    "WAVE_KINDS",
    "XML_FALSE",
    "XML_TRUE",
]

MIN_SIDES: Final = 3

DASH_PATTERN: Final = (4, 2)
DOT_RADIUS: Final = 2
FALLBACK_INK: Final = "black"


QUARTER_TURN: Final = 90.0
DEFAULT_STAR_POINTS: Final = 5
DEFAULT_INNER_RATIO: Final = 0.5
DEFAULT_HEAD_SIZE: Final = 10.0
ARROW_HEAD_ANGLE: Final = 30.0
DEFAULT_TEETH: Final = 12
TOOTH_DEPTH_RATIO: Final = 0.25
TOOTH_DEPTH_PITCH: Final = 2.6
TOOTH_TIP: Final = 0.3
TOOTH_ROOT: Final = 0.3

CALLOUT_TAIL_RATIO: Final = 0.3
CROSS_THICKNESS_RATIO: Final = 1 / 3
ROUNDING_EPSILON: Final = 1e-9
SPIRAL_SEGMENTS_PER_TURN: Final = 4

HEART_NOTCH: Final = (0.0, -0.22)
HEART_CURVES: Final = (
    ((-0.03, -0.38), (-0.12, -0.45), (-0.25, -0.45)),
    ((-0.39, -0.45), (-0.5, -0.33), (-0.5, -0.2)),
    ((-0.5, 0.08), (-0.2, 0.28), (0.0, 0.5)),
)
HEART_MIDLINE: Final = 0.025

SINE_CONTROL_X: Final = 4 / (3 * math.pi)
SINE_CONTROL_Y: Final = 4 / 3

WAVE_KINDS: Final = {
    "triangle": ((0.0, 0.0), (0.25, 1.0), (0.75, -1.0)),
    "square": ((0.0, 1.0), (0.5, 1.0), (0.5, -1.0), (1.0, -1.0)),
    "sawtooth": ((0.0, -1.0), (1.0, 1.0)),
}
WAVE_CYCLES: Final = ("sine", *WAVE_KINDS)

PARAMETRIC_TYPE: Final = "sodipodi:type"
PARAMETER_PRECISION: Final = 9
DEGREE_PRECISION: Final = 6
"""Decimals of the angles a parametric shape saves (its radians keep nine)."""
XML_TRUE: Final = "true"
XML_FALSE: Final = "false"
STAR_FLATSIDED: Final = "inkscape:flatsided"
STAR_ROUNDED: Final = "inkscape:rounded"
STAR_RANDOMIZED: Final = "inkscape:randomized"
STAR_ATTRIBUTES: Final = {
    "cx": "sodipodi:cx",
    "cy": "sodipodi:cy",
    "r1": "sodipodi:r1",
    "r2": "sodipodi:r2",
    "arg1": "sodipodi:arg1",
    "arg2": "sodipodi:arg2",
    "sides": "sodipodi:sides",
}
STAR_HANDLE_REACH: Final = 100000.0
ARC_ATTRIBUTES: Final = {
    "cx": "sodipodi:cx",
    "cy": "sodipodi:cy",
    "rx": "sodipodi:rx",
    "ry": "sodipodi:ry",
    "start": "sodipodi:start",
    "end": "sodipodi:end",
    "kind": "sodipodi:arc-type",
}
ARC_KINDS: Final = ("slice", "arc", "chord")
ARC_TURN_PARTS: Final = 4
ARC_MAX_SEGMENTS: Final = 4
ARC_MIN_RADIUS: Final = 1e-8

CLOUD_BUMP: Final = 14.0
"""About how far apart the bumps of a ``"thought"`` cloud are, in user units."""
THOUGHT_DOTS: Final = (0.45, 0.3, 0.18)
"""The radii of a ``"thought"`` trail's circles, as fractions of the cloud bump, largest first."""
THOUGHT_CLEARANCE: Final = 0.15
"""The gap between a ``"thought"`` cloud and its trail's first circle, as a fraction of the cloud bump."""
ROUND_RADIUS: Final = 0.4
"""A ``"round"`` callout's corner radius, as a fraction of its box's shorter side."""
POINTER_TAIL_RATIO: Final = 0.08
"""Base of a ``"pointer"`` callout's needle tail, as a fraction of its box's shorter side."""
WAVY_SWING: Final = (16.0, 1.5)
"""Wave length and swing of a ``"wavy"`` callout's edge, in user units."""
SAME_POINT: Final = 1e-9
"""Outline points closer than this are one point (a tail wing on a square corner)."""
CLOUD_BUMPS: Final = 5
CLOUD_HEIGHT: Final = 0.6
"""Height of a cloud as a share of its width."""
SEAL_BUMPS: Final = 16
SEAL_DEPTH: Final = 0.12
"""Share of a seal's radius its scallops take."""
RIBBON_NOTCH: Final = 0.4
"""Depth of a ribbon's end notches as a share of its height."""
BOX_SAMPLE: Final = {"x": 10, "y": 25, "width": 80, "height": 50}
"""Preview arguments of the flowchart boxes, inside the 100-unit sample square."""
PAGE_WAVE: Final = 0.1
"""Swing of the wavy bottom of a flowchart page as a share of its height."""
CYLINDER_CAP: Final = 0.3
"""Height of a cylinder's elliptical ends as a share of its height."""
PARALLELOGRAM_SLANT: Final = 0.4
"""Lean of a parallelogram's top edge as a share of its height."""
