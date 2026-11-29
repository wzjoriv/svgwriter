"""Geometry backed by skia: boolean operations, measurement, text outlines, path effects.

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

from ._path_effects import StampOrient, dash, roughen, stamp, taper
from ._skia import Geometry, from_skia, to_skia
from .along import distribute, frames, sample
from .boolean import BooleanOp, combine, difference, intersection, simplify, union, xor
from .composite import Operator, composite_rgba, resolve_operator
from .corners import Corner, CornerFilter, Fillet, corners, round_corners
from .interpolate import interpolate
from .measure import (
    Cap,
    Join,
    at,
    at_length,
    bbox_exact,
    contains,
    length,
    normal_at,
    normal_at_length,
    segment,
    stroked,
    tangent_at,
    tangent_at_length,
)
from .parallel import rasterize_many
from .plot import to_matplotlib
from .render import encode, rasterize, render_frame, render_png, render_svg
from .text import Anchor, FontWeight, text_outline, text_width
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
    "StampOrient",
    "Typeface",
    "dash",
    "roughen",
    "stamp",
    "taper",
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
    "at",
    "at_length",
    "encode",
    "rasterize",
    "rasterize_many",
    "render_png",
    "render_svg",
    "resolve_operator",
    "round_corners",
    "sample",
    "segment",
    "simplify",
    "render_frame",
    "stroked",
    "normal_at",
    "normal_at_length",
    "tangent_at",
    "tangent_at_length",
    "text_outline",
    "text_width",
    "to_matplotlib",
    "to_skia",
    "length",
    "union",
    "xor",
]


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
