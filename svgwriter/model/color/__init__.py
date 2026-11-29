"""Color parsing and the ``<paint>`` type."""

from __future__ import annotations

from ._named import NAMED_COLORS
from .color import Color, as_color, clamp, parse_color
from .paint import Paint, PaintKeyword, PaintRef, PaintValue, parse_paint

__all__ = [
    "NAMED_COLORS",
    "Color",
    "as_color",
    "Paint",
    "PaintKeyword",
    "PaintRef",
    "PaintValue",
    "clamp",
    "parse_color",
    "parse_paint",
]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
