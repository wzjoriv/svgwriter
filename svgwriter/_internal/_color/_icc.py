"""
ICC colour management through the ``lcms2`` package: profiles, colours and pixels to sRGB.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import numpy as np

from ._icc_constants import DEFAULT_INTENT, INTENTS, PROFILE_CACHE, SPACE_SCALES

__all__ = ["color_to_srgb", "load_profile", "pixels_to_srgb", "srgb_to_values", "values_to_srgb"]

@lru_cache(maxsize=PROFILE_CACHE)
def load_profile(data: bytes) -> Any:
    """Parse ICC profile bytes once; the same object (and its cached transforms) is reused.

    Parameters
    ----------
    data : bytes
        The ICC profile contents.

    Returns
    -------
    lcms2.Profile or None
        The profile, or None when the data is not a valid profile.

    Examples
    --------
    >>> from svgwriter._internal._color._icc import load_profile
    >>> load_profile(b"not a profile") is None
    True
    """
    from lcms2 import Profile

    try:
        return Profile.from_bytes(data)
    except Exception:
        return None


def _intent(name: str | None) -> str:
    return INTENTS.get(str(name or "").strip().lower(), DEFAULT_INTENT)


def color_to_srgb(profile: Any, components: list[float], intent: str | None = None) -> tuple[float, float, float] | None:
    """Convert one colour given in *profile*'s space to sRGB.

    Parameters
    ----------
    profile : lcms2.Profile
        The source profile.
    components : list of float
        The colour components, ``0..1`` per channel (Lab and XYZ in their natural units).
    intent : str, optional
        SVG rendering intent such as ``"relative-colorimetric"``. Defaults to perceptual.

    Returns
    -------
    tuple of float or None
        sRGB in ``0..1``, or None when the component count does not match the profile.

    Examples
    --------
    >>> from lcms2 import Profile
    >>> from svgwriter._internal._color._icc import color_to_srgb
    >>> print([round(c, 2) for c in color_to_srgb(Profile.srgb(), [1, 0, 0])])
    [1.0, 0.0, 0.0]
    """
    if len(components) != profile.channels:
        return None
    scale = SPACE_SCALES.get(profile.color_space, 1.0)
    values = np.asarray(components, dtype=np.float64) * scale
    try:
        out = profile.transform(values, "sRGB", intent=_intent(intent), out_dtype=np.float64)
    except Exception:
        return None
    r, g, b = (min(max(float(c), 0.0), 1.0) for c in np.ravel(out)[:3])
    return r, g, b


def pixels_to_srgb(profile: Any, rgba: np.ndarray, intent: str | None = None) -> np.ndarray | None:
    """Convert decoded ``uint8`` RGBA pixels from *profile* to unbounded float sRGB, keeping alpha.

    Parameters
    ----------
    profile : lcms2.Profile
        The pixels' profile (RGB or gray; gray reads the first channel).
    rgba : numpy.ndarray
        ``uint8`` ``(H, W, 4)`` device values.
    intent : str, optional
        SVG rendering intent. Defaults to perceptual.

    Returns
    -------
    numpy.ndarray or None
        ``float32`` ``(H, W, 4)``: sRGB that may leave ``0..1`` for colours outside its gamut,
        then alpha in ``0..1``; None when the profile cannot describe these pixels.

    Examples
    --------
    >>> import numpy as np
    >>> from lcms2 import Profile
    >>> from svgwriter._internal._color._icc import pixels_to_srgb
    >>> print(pixels_to_srgb(Profile.srgb(), np.full((1, 1, 4), 255, np.uint8)).round(3).tolist())
    [[[1.0, 1.0, 1.0, 1.0]]]
    >>> red = np.array([[[255, 0, 0, 255]]], np.uint8)
    >>> bool(pixels_to_srgb(Profile.builtin("Display P3"), red)[0, 0, 0] > 1)
    True
    """
    if profile.color_space not in ("RGB", "GRAY"):
        return None
    device = np.ascontiguousarray(rgba[..., :3] if profile.color_space == "RGB" else rgba[..., :1])
    rgb = _unbounded_srgb(profile, device, intent)
    if rgb is None:
        return None
    return np.concatenate([rgb, rgba[..., 3:] / np.float32(255.0)], axis=2)


def values_to_srgb(profile: Any, values: np.ndarray, intent: str | None = None) -> np.ndarray | None:
    """Convert device values in *profile*'s space to unbounded sRGB.

    Parameters
    ----------
    profile : lcms2.Profile
        The profile the values are in.
    values : numpy.ndarray
        ``(..., channels)`` floats: ``0..1`` per channel (CMYK ``1`` is full ink), Lab and XYZ
        in their natural units.
    intent : str, optional
        SVG rendering intent. Defaults to perceptual.

    Returns
    -------
    numpy.ndarray or None
        ``float32`` ``(..., 3)`` sRGB, unclipped; None when the channel count does not match the
        profile or LittleCMS refuses the conversion.

    Examples
    --------
    >>> import numpy as np
    >>> from lcms2 import Profile, spaces
    >>> from svgwriter._internal._color._icc import values_to_srgb
    >>> print(values_to_srgb(Profile.from_space(spaces.cmyk), np.array([0.0, 0.0, 0.0, 0.0])).round(2))
    [1. 1. 1.]
    """
    data = np.asarray(values, dtype=np.float64)
    if data.shape[-1] != profile.channels:
        return None
    return _unbounded_srgb(profile, np.ascontiguousarray(data * SPACE_SCALES.get(profile.color_space, 1.0)), intent)


def srgb_to_values(profile: Any, rgb: np.ndarray, intent: str | None = None) -> np.ndarray | None:
    """Convert unbounded sRGB to device values in *profile*'s space; the inverse of :func:`values_to_srgb`.

    Parameters
    ----------
    profile : lcms2.Profile
        The target profile.
    rgb : numpy.ndarray
        ``(..., 3)`` sRGB floats.
    intent : str, optional
        SVG rendering intent. Defaults to perceptual.

    Returns
    -------
    numpy.ndarray or None
        ``float32`` ``(..., channels)`` in the units :func:`values_to_srgb` takes; None when
        LittleCMS refuses the conversion.

    Examples
    --------
    >>> import numpy as np
    >>> from lcms2 import Profile
    >>> from svgwriter._internal._color._icc import srgb_to_values
    >>> print(srgb_to_values(Profile.srgb(), np.array([0.25, 0.5, 1.0])).round(3).tolist())
    [0.25, 0.5, 1.0]
    """
    from ...model.color import convert_array

    data = np.asarray(rgb, dtype=np.float64)
    scale = SPACE_SCALES.get(profile.color_space, 1.0)
    linear = np.ascontiguousarray(convert_array(data, "srgb", "srgb-linear"))
    try:
        out = _linear_profile().transform(linear, profile, intent=_intent(intent), out_dtype=np.float64)
    except Exception:
        return None
    return (np.asarray(out, dtype=np.float32) / np.float32(scale)).reshape(data.shape[:-1] + (profile.channels,))


@lru_cache(maxsize=1)
def _linear_profile() -> Any:
    from lcms2 import Profile, spaces

    return Profile.from_space(spaces.srgb_linear)


def _unbounded_srgb(profile: Any, device: np.ndarray, intent: str | None) -> np.ndarray | None:
    """LittleCMS to float sRGB, re-encoding negative channels with the mirrored CSS curve.

    LittleCMS extends the sRGB curve below zero by its linear toe, which blows small negative
    linear values up to large negative ones; those pixels go through linear sRGB instead.
    """
    from ...model.color import convert_array

    try:
        rgb = np.asarray(profile.transform(device, "sRGB", intent=_intent(intent), out_dtype=np.float32), np.float32)
        rgb = rgb.reshape(device.shape[:-1] + (3,))
        outside = (rgb < 0).any(axis=-1)
        if outside.any():
            linear = profile.transform(np.ascontiguousarray(device[outside]), _linear_profile(),
                                       intent=_intent(intent), out_dtype=np.float32)
            rgb[outside] = convert_array(np.asarray(linear, np.float32).reshape(-1, 3), "srgb-linear", "srgb")
    except Exception:
        return None
    return rgb
