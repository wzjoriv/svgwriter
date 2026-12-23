"""
The ``[motion]`` defaults of the theme in effect: the duration, timing curve and stagger animation presets use when
the caller gives none. The values are typed keys (see ``_typed``), checked against ``[schema.motion]``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from ._constants import DOCUMENT_THEME_KEY

if TYPE_CHECKING:
    from ...types import EaseLike
    from ..elements.core import Element

__all__ = ["motion_defaults", "motion_of"]

_LINEAR = "linear"


def motion_of(element: Element) -> Mapping[str, Any]:
    """The ``[motion]`` defaults for *element*: its document theme's, else the current theme's."""
    from .theme import Theme

    theme = element.root.__dict__.get(DOCUMENT_THEME_KEY) or Theme.current()
    return theme.motion


def motion_defaults(element: Element, duration: float | None, ease: EaseLike | None,
                    scale: float = 1.0) -> tuple[float, EaseLike | None]:
    """*duration* and *ease*, or where None the motion defaults of *element*'s document theme (else the current theme).

    *scale* multiplies the default duration (a shake takes half of it). A ``linear`` default easing is None, the
    plain SMIL timing.
    """
    if duration is not None and ease is not None:
        return duration, ease
    motion = motion_of(element)
    seconds: float = motion["duration"] * scale if duration is None else duration
    if ease is None and motion["easing"] != _LINEAR:
        ease = motion["easing"]
    return seconds, ease
