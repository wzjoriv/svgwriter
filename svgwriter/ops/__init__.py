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

import importlib
import sys
import types
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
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

_LAZY = {
    "dash": "_path_effects",
    "roughen": "_path_effects",
    "stamp": "_path_effects",
    "taper": "_path_effects",
    "encode": "_render",
    "rasterize": "_render",
    "render_frame": "_render",
    "render_png": "_render",
    "render_svg": "_render",
    "from_skia": "_skia",
    "to_skia": "_skia",
    "text_outline": "_text_ops",
    "text_width": "_text_ops",
    "distribute": "along",
    "frames": "along",
    "sample": "along",
    "BooleanOp": "boolean",
    "combine": "boolean",
    "difference": "boolean",
    "intersection": "boolean",
    "simplify": "boolean",
    "union": "boolean",
    "xor": "boolean",
    "composite_rgba": "composite",
    "Corner": "corners",
    "corners": "corners",
    "round_corners": "corners",
    "interpolate": "interpolate",
    "at": "measure",
    "at_length": "measure",
    "contains": "measure",
    "exact_bbox": "measure",
    "length": "measure",
    "normal_at": "measure",
    "normal_at_length": "measure",
    "segment": "measure",
    "stroked": "measure",
    "tangent_at": "measure",
    "tangent_at_length": "measure",
    "rasterize_many": "parallel",
    "Face": "typeface",
    "FaceMetrics": "typeface",
    "wireframe": "wireframe",
}


def __getattr__(name: str) -> Any:
    """Import the submodule holding *name* on first use, so ``import svgwriter`` skips skia."""
    module = _LAZY.get(name)
    if module is None:
        try:
            return importlib.import_module(f".{name}", __name__)
        except ModuleNotFoundError:
            raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
    value = getattr(importlib.import_module(f".{module}", __name__), name)
    globals()[name] = value
    return value


class _Ops(types.ModuleType):
    def __setattr__(self, name: str, value: Any) -> None:
        # a submodule named like its function (wireframe, interpolate) must not replace the function when imported
        if isinstance(value, types.ModuleType) and _LAZY.get(name) == name:
            value = getattr(value, name)
        super().__setattr__(name, value)


sys.modules[__name__].__class__ = _Ops

from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals(), _LAZY)
