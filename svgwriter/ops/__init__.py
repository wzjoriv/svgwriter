"""Geometry backed by skia: boolean operations, measurement, text outlines.

The same features are reachable from elements: ``a | b``,
``a & b``, ``a - b``, ``a ^ b``, ``shape.length``,
``shape.contains(x, y)`` and so on.

Example
-------
>>> import svgwriter as svg
>>> from svgwriter import ops
>>> ring = svg.Circle(50, 50, 40) - svg.Circle(50, 50, 20)
>>> ops.contains(ring, 50, 50)
False
"""

from __future__ import annotations

from ._skia import Geometry, from_skia, to_skia
from .along import distribute, frames, sample
from .boolean import BooleanOp, combine, difference, intersection, simplified, union, xor
from .composite import Operator, composite_rgba, resolve_operator
from .corners import Corner, CornerFilter, Fillet, corners, rounded
from .interpolate import interpolate
from .measure import (
    Cap,
    Join,
    at_length,
    bbox_exact,
    contains,
    length,
    segment,
    stroked,
    tangent_at_length,
)
from .parallel import rasterize_many
from .plot import to_matplotlib
from .render import encode, rasterize, render_frame, render_png, render_svg
from .text import Anchor, FontWeight, text_outline, text_to_path, text_width
from .typeface import Face, FaceMetrics, FontSource, Typeface
from .wireframe import wireframe

__all__ = [
    "wireframe",
    "Anchor",
    "BooleanOp",
    "Cap",
    "Face",
    "FaceMetrics",
    "FontSource",
    "Corner",
    "CornerFilter",
    "Fillet",
    "FontWeight",
    "Geometry",
    "Join",
    "Operator",
    "Typeface",
    "bbox_exact",
    "combine",
    "composite_rgba",
    "contains",
    "corners",
    "distribute",
    "frames",
    "difference",
    "from_skia",
    "interpolate",
    "intersection",
    "at_length",
    "encode",
    "rasterize",
    "rasterize_many",
    "render_png",
    "render_svg",
    "resolve_operator",
    "rounded",
    "sample",
    "segment",
    "simplified",
    "render_frame",
    "stroked",
    "tangent_at_length",
    "text_outline",
    "text_to_path",
    "text_width",
    "to_matplotlib",
    "to_skia",
    "length",
    "union",
    "xor",
]
