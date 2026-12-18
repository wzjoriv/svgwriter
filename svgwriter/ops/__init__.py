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

from ._path_effects import dash, roughen, stamp, taper
from ._render import encode, rasterize, render_frame, render_png, render_svg
from ._skia import from_skia, to_skia
from ._text_ops import text_outline, text_width
from .along import distribute, frames, sample
from .boolean import BooleanOp, combine, difference, intersection, simplify, union, xor
from .composite import composite_rgba
from .corners import Corner, corners, round_corners
from .interpolate import interpolate
from .measure import (
    at,
    at_length,
    contains,
    exact_bbox,
    length,
    normal_at,
    normal_at_length,
    segment,
    stroked,
    tangent_at,
    tangent_at_length,
)
from .parallel import rasterize_many
from .typeface import Face, FaceMetrics
from .wireframe import wireframe

__all__ = [
    "wireframe",
    "BooleanOp",
    "Face",
    "FaceMetrics",
    "Corner",
    "dash",
    "roughen",
    "stamp",
    "taper",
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
    "exact_bbox",
    "rasterize",
    "rasterize_many",
    "render_png",
    "render_svg",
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
    "to_skia",
    "length",
    "union",
    "xor",
]


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
