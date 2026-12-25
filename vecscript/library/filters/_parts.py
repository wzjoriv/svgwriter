"""
Shared filter parts: the enlarged filter region, a flood in a color or a theme role, and a staircase table.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..._internal._roles import with_role
from ..._internal._typing import Opacity
from ...model.elements import FeFlood, Filter
from ...model.elements.core import Element
from ._constants import FILTER_EXTENT, FILTER_MARGIN, SRGB, STEP_SAMPLES

if TYPE_CHECKING:
    from ...types import ColorLike, RoleLike

__all__ = ["flood", "region", "staircase"]


def region(*primitives: Element, margin: str = FILTER_MARGIN, extent: str = FILTER_EXTENT, **kwargs: Any) -> Filter:
    """A filter of *primitives* whose region reaches *margin* beyond the element, computed in sRGB."""
    kwargs.setdefault("x", margin)
    kwargs.setdefault("y", margin)
    kwargs.setdefault("width", extent)
    kwargs.setdefault("height", extent)
    kwargs.setdefault("color_interpolation_filters", SRGB)
    return Filter(*primitives, **kwargs)


def flood(color: ColorLike | None, opacity: Opacity, role: RoleLike | None, fallback: str) -> FeFlood:
    """A flood of *color*, or of the theme *role*'s ``flood-color`` (*fallback* without a theme) when it is None."""
    if color is not None or role is None:
        return FeFlood(color if color is not None else fallback, opacity)
    return with_role(FeFlood(None, opacity), role, (), {"flood-color": fallback})


def staircase(levels: int) -> list[float]:
    """A lookup table that is a staircase of *levels* flat steps, drawn with steep risers."""
    levels = max(int(levels), 2)
    samples = STEP_SAMPLES * levels
    return [min(int(i / samples * levels), levels - 1) / (levels - 1) for i in range(samples + 1)]
