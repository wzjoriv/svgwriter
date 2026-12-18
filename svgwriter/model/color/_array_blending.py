"""
Vectorised colour arithmetic behind :class:`~svgwriter.model.color.Color` arrays, matching single colours.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._lazy import lazy_numpy
from ._blending import ACHROMATIC
from ._constants import DEGREES, HUE_METHODS
from ._space_arrays import convert_array
from ._space_info import SPACE_INFO
from ._spaces import color_space

if TYPE_CHECKING:
    import numpy as np
else:
    np = lazy_numpy(globals())

__all__ = ["lighten_array", "mix_arrays"]

LCH_CHROMA_SCALE = 100.0
"""CIE LCH chroma runs to about 150, so its powerless threshold is scaled up from OKLCH's."""


def lighten_array(srgb: np.ndarray, amount: np.ndarray | float) -> np.ndarray:
    """sRGB channels with HSL lightness raised by *amount* and clamped, as :meth:`Color.lighten` does."""
    amount = np.asarray(amount, dtype=float)
    shape = np.broadcast_shapes(srgb.shape[:-1], amount.shape) + srgb.shape[-1:]
    hsl = convert_array(np.clip(np.broadcast_to(srgb, shape), 0.0, 1.0), "srgb", "hsl")
    hsl[..., 2] = np.clip(hsl[..., 2] + amount, 0.0, 1.0)
    return np.clip(convert_array(hsl, "hsl", "srgb"), 0.0, 1.0)


def _powerless(space: str, coords: np.ndarray) -> np.ndarray:
    if space == "hsl":
        return (coords[..., 1] <= ACHROMATIC) | ~((coords[..., 2] > ACHROMATIC) & (coords[..., 2] < 1 - ACHROMATIC))
    if space == "hwb":
        return coords[..., 1] + coords[..., 2] >= 1 - ACHROMATIC
    return coords[..., 1] <= ACHROMATIC * (LCH_CHROMA_SCALE if space == "lch" else 1)


def _hue_pair(start: np.ndarray, end: np.ndarray, method: str) -> tuple[np.ndarray, np.ndarray]:
    start, end = start % DEGREES, end % DEGREES
    turn = end - start
    half = DEGREES / 2
    if method == "shorter":
        start = np.where(turn > half, start + DEGREES, start)
        end = np.where(turn < -half, end + DEGREES, end)
    elif method == "longer":
        start = np.where((turn > 0) & (turn < half), start + DEGREES, start)
        end = np.where((turn > -half) & (turn <= 0), end + DEGREES, end)
    elif method == "increasing":
        end = np.where(end < start, end + DEGREES, end)
    else:
        start = np.where(start < end, start + DEGREES, start)
    return start, end


def _premultiply(coords: np.ndarray, alpha: np.ndarray, hue_at: int | None, *, inverse: bool = False) -> np.ndarray:
    weight = alpha[..., None]
    if inverse:
        weight = np.where(weight == 0, 1.0, weight)
        scaled = coords / weight
    else:
        scaled = coords * weight
    if hue_at is not None:
        scaled[..., hue_at] = coords[..., hue_at]
    return scaled


def mix_arrays(start: np.ndarray, start_alpha: np.ndarray, end: np.ndarray, end_alpha: np.ndarray,
               weight: np.ndarray | float, space: str, hue: str) -> tuple[np.ndarray, np.ndarray, str]:
    """Blend channel arrays already in *space* as :meth:`Color.mix` does: premultiplied, hues per CSS Color 4.

    Returns the mixed channels, their alpha and the canonical space name.
    """
    target = color_space(space)
    method = hue.replace("_", "-")
    if method not in HUE_METHODS:
        raise ValueError(f"unknown hue method {hue!r}; expected one of {sorted(HUE_METHODS)}")
    hue_at = SPACE_INFO[target].hue
    if method != "shorter" and hue_at is None:
        raise ValueError(f"hue={hue!r} needs a space with a hue (hsl, hwb, lch or oklch), not {space!r}")
    weight = np.asarray(weight, dtype=float)
    alpha = start_alpha + (end_alpha - start_alpha) * weight
    first = _premultiply(start, start_alpha, hue_at)
    second = _premultiply(end, end_alpha, hue_at)
    mixed = _premultiply(first + (second - first) * weight[..., None], alpha, hue_at, inverse=True)
    if hue_at is not None:
        lost_start, lost_end = _powerless(target, start), _powerless(target, end)
        low = np.where(lost_start & ~lost_end, end[..., hue_at], start[..., hue_at])
        high = np.where(lost_end & ~lost_start, start[..., hue_at], end[..., hue_at])
        low, high = _hue_pair(low, high, method)
        mixed[..., hue_at] = (low + (high - low) * weight) % DEGREES
    return mixed, alpha, target
