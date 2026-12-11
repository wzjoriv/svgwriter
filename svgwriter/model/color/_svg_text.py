"""
How ink and profile colours are written as SVG text: an sRGB fallback, then ``device-cmyk(...)`` or
``icc-color(name, ...)``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import TYPE_CHECKING

from ..._internal._numbers import format_number

if TYPE_CHECKING:
    from ._space import ColorSpace
    from .color import Color

__all__ = ["device_text", "profile_name"]


def profile_name(space: ColorSpace) -> str:
    """The name ``icc-color()`` gives *space*'s profile unless a document names it: description and key.

    Examples
    --------
    >>> from lcms2 import Profile
    >>> from svgwriter.model.color._space import profile_space
    >>> from svgwriter.model.color._svg_text import profile_name
    >>> profile_name(profile_space(Profile.srgb())).startswith("srgb-built-in-")
    True
    """
    slug = re.sub(r"[^a-z0-9]+", "-", str(space).lower()).strip("-") or "profile"
    return f"{slug}-{space.key.hex()[:6]}"


def device_text(color: Color, precision: int, names: Mapping[bytes, str] | None = None) -> str | None:
    """``device-cmyk(c m y k)`` or ``icc-color(name, v, ...)`` for one ink or profile colour; None for CSS colours.

    *names* gives a document's own name for a profile, by profile key.
    """
    space = color._space
    if not space.device:
        return None
    values = [format_number(value, precision) for value in color._channels.tolist()]
    if space.profile is None:
        return f"device-cmyk({' '.join(values)})"
    name = (names or {}).get(space.key) or profile_name(space)
    return f"icc-color({', '.join([name, *values])})"
