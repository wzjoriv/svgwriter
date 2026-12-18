"""
The ``[motion]`` table: the duration, timing curve and stagger animation presets use when the caller gives none.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from ...errors import ThemeError
from ._constants import DOCUMENT_THEME_KEY, MAX_MAGNITUDE, MOTION_DEFAULTS
from ._validate import suggest

if TYPE_CHECKING:
    from ...types import EaseLike
    from ..elements.core import Element

__all__ = ["check_motion", "motion_defaults", "motion_of"]

_LINEAR = "linear"


def _seconds(where: str, value: object, *, positive: bool) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ThemeError(f"{where}: expected a number of seconds, got {value!r}")
    if value < 0 or (positive and value == 0) or value > MAX_MAGNITUDE:
        bound = "greater than 0" if positive else "0 or more"
        raise ThemeError(f"{where}: {value:g} is out of range; use a number of seconds {bound}")
    return float(value)


def _easing(where: str, value: object) -> str:
    from ..._internal._constants import EASE_CURVES

    names = [*EASE_CURVES, "step-start", "step-end"]
    if not isinstance(value, str):
        raise ThemeError(f"{where}: expected an easing name, got {value!r}")
    if value.replace("_", "-") not in names:
        raise ThemeError(f"{where}: unknown easing {value!r}{suggest(value, names) or f'; use one of {names}'}")
    return value


def check_motion(values: Mapping[str, Any], where: str = "motion") -> dict[str, Any]:
    """The checked ``[motion]`` entries: ``duration`` (seconds, above 0), ``easing`` (a name), ``stagger`` (seconds).

    Raises ThemeError for an unknown key (suggesting the closest) or a value out of range.
    """
    checked: dict[str, Any] = {}
    for key, value in values.items():
        if key not in MOTION_DEFAULTS:
            raise ThemeError(f"{where}: unknown key {key!r}{suggest(key, MOTION_DEFAULTS)}")
        if key == "easing":
            checked[key] = _easing(f"{where}.{key}", value)
        else:
            checked[key] = _seconds(f"{where}.{key}", value, positive=key == "duration")
    return checked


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
