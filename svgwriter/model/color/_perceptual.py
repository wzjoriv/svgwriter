"""
Perceptual operations on device colours (``"cmyk"``, profiles): worked in Oklab, brought back into the colour's own
space, with black-ink-only colours kept on the black plate.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from ._constants import BLACK_NAMES, INK_TOLERANCE
from ._device import convert_channels
from ._space import ColorSpace, css_space

if TYPE_CHECKING:
    from .color import Color

__all__ = ["black_index", "device_lighten", "device_mix"]


def black_index(space: ColorSpace) -> int | None:
    """The channel of *space* that is black ink (``k`` or ``black``, any case), or None."""
    for index, name in enumerate(space.channels):
        if name.casefold() in BLACK_NAMES:
            return index
    return None


def _black_only(channels: np.ndarray, black: int) -> np.ndarray:
    """Whether each colour has ink on its black channel only."""
    others = np.delete(channels, black, axis=-1)
    return (np.abs(others) <= INK_TOLERANCE).all(axis=-1)


def device_lighten(colors: Color, amount: Any) -> Color:
    """*colors* with Oklab lightness raised by *amount*, in their own device space.

    A colour with black ink only changes its black ink by *amount* instead, so grey ramps stay one plate.
    """
    from ._vector import vector

    own = colors._space
    change = np.asarray(amount, dtype=float)
    lab = np.array(np.broadcast_to(colors._in("oklab"), np.broadcast_shapes(colors.shape, change.shape) + (3,)))
    lab[..., 0] = np.clip(lab[..., 0] + change, 0.0, 1.0)
    result = convert_channels(lab, css_space("oklab"), own)
    black = black_index(own)
    if black is not None:
        ink = np.array(np.broadcast_to(colors._channels, result.shape), dtype=float)
        shortcut = ink.copy()
        shortcut[..., black] = np.clip(ink[..., black] - change, 0.0, 1.0)
        result = np.where(_black_only(ink, black)[..., None], shortcut, result)
    return vector(np.array(result, dtype=float), colors._alpha, own)


def device_mix(colors: Color, other: Any, weight: Any, space: str, hue: Any) -> Color:
    """*colors* mixed with *other* in *space*, the result in *colors*' own device space.

    *other* is converted into that space first. Where both colours have black ink only, their inks blend
    linearly, so the result stays on the black plate.
    """
    from ._vector import as_vector, mix, vector

    own = colors._space
    partner = as_vector(other)
    ink = partner._in(own)
    theirs = vector(np.array(ink, dtype=float), partner._alpha, own)
    mixed = mix(colors, theirs, weight, space, hue)
    result = mixed._in(own)
    black = black_index(own)
    if black is not None:
        share = np.asarray(weight, dtype=float)[..., None]
        linear = colors._channels + (ink - colors._channels) * share
        both = _black_only(np.broadcast_to(colors._channels, linear.shape), black) & _black_only(
            np.broadcast_to(ink, linear.shape), black)
        result = np.where(both[..., None], linear, np.broadcast_to(result, linear.shape))
    return vector(np.array(result, dtype=float), mixed._alpha, own)
