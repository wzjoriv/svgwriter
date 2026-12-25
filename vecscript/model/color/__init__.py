"""Color parsing and the ``<paint>`` type."""

from __future__ import annotations

from ._lut import LookLike, cube_text, grade_rgb  # noqa: F401
from ._named import NAMED_COLORS, standard_name  # noqa: F401
from ._registry import PROFILES, SPACES, ColorSpaceDefinition  # noqa: F401
from ._space import SRGB, ColorSpace, space_of  # noqa: F401
from ._space_arrays import convert_array
from ._space_info import space_channel, space_channel_names  # noqa: F401
from ._svg_text import device_text, profile_name  # noqa: F401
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


from ..._internal._constants import DEFAULT_PRECISION as _PRECISION  # noqa: E402
from ..._internal._namespace import public_dir as _public_dir  # noqa: E402
from ..attributes.values import format_value as _format_value  # noqa: E402


@_format_value.register(Color)
def _format_color(value: Color, precision: int = _PRECISION) -> str:
    return value.svg_value(precision, plain=True)


__dir__ = _public_dir(globals())
