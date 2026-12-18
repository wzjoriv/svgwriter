"""
Conversions between any two colour spaces: CSS maths between CSS spaces, LittleCMS when an end is device values.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import numpy as np

from ..._internal._color._icc_constants import OUTPUT_INTENT
from ..._internal._color._transforms import apply
from ._constants import INK_TOLERANCE
from ._space import SRGB, ColorSpace
from ._space_arrays import convert_array

__all__ = ["convert_channels"]


@lru_cache(maxsize=1)
def _srgb_profile() -> Any:
    from lcms2 import Profile

    return Profile.srgb()


def _is_cmyk(space: ColorSpace) -> bool:
    return str(getattr(space.lcms2.color_space, "value", space.lcms2.color_space)).strip().upper() == "CMYK"


def convert_channels(values: np.ndarray, source: ColorSpace, target: ColorSpace) -> np.ndarray:
    """*values* ``(..., source channels)`` in *target*, unclipped between CSS spaces.

    A device end (``"cmyk"`` or a profile) converts through LittleCMS with relative colorimetric intent, the
    intent print exports use: colours the press can print stay exact and the rest clip to the edge of its gamut,
    so saturated colours stay saturated. Device values to sRGB keep colours outside sRGB, and sRGB to device
    values is clipped first. Into a CMYK target pure black stays black ink only and white stays unprinted paper;
    from another CMYK space, black ink alone keeps its amount.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.model.color._device import convert_channels
    >>> from svgwriter.model.color._space import CMYK, SRGB
    >>> convert_channels(np.array([0.0, 0.0, 0.0, 0.0]), CMYK, SRGB).round(2).tolist()
    [1.0, 1.0, 1.0]
    """
    if source == target:
        return values
    if not source.device and not target.device:
        return convert_array(values, source, target)
    from lcms2 import spaces

    black = target.device and _is_cmyk(target)
    if source.device and target.device:
        if not (black and _is_cmyk(source)):
            return apply(source.lcms2, target.lcms2, values, intent=OUTPUT_INTENT, black=black)
        converted = np.array(apply(source.lcms2, target.lcms2, values, intent=OUTPUT_INTENT))
        alone = (np.abs(values[..., :3]) <= INK_TOLERANCE).all(axis=-1)
        converted[alone] = 0.0
        converted[..., 3] = np.where(alone, values[..., 3], converted[..., 3])
        return converted
    if source.device:
        rgb = apply(source.lcms2, spaces.srgb, values, intent=OUTPUT_INTENT)
        return rgb if target is SRGB else convert_array(rgb, SRGB, target)
    rgb = np.clip(convert_array(values, source, SRGB), 0.0, 1.0)
    converted = apply(_srgb_profile(), target.lcms2, rgb, intent=OUTPUT_INTENT, black=black)
    if black:
        converted[(rgb >= 1.0 - INK_TOLERANCE).all(axis=-1)] = 0.0
    return converted
