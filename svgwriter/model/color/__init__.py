"""Color parsing and the ``<paint>`` type."""

from __future__ import annotations

from ._named import NAMED_COLORS, standard_name  # noqa: F401
from ._space import SRGB, ColorSpace, space_of  # noqa: F401
from ._space_arrays import convert_array
from ._space_info import space_channel, space_channel_names  # noqa: F401
from ._svg_text import profile_name  # noqa: F401
from ._vector import bound_colors  # noqa: F401
from .color import Color, as_color, clamp, parse_color
from .paint import Paint, PaintKeyword, PaintRef, parse_paint

__all__ = [
    "NAMED_COLORS",
    "Color",
    "as_color",
    "Paint",
    "PaintKeyword",
    "PaintRef",
    "clamp",
    "convert_array",
    "parse_color",
    "parse_paint",
]


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
