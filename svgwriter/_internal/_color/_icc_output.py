"""
Output colour profiles for exports: resolving ``icc=`` options and converting rendered sRGB pixels.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal, TypeAlias

import numpy as np

from ._icc_constants import (
    BPC_INTENTS,
    INK_PRECISION,
    OUTPUT_INTENT,
    OUTPUT_INTENTS,
    OUTPUT_PROFILES,
    PROFILE_CACHE,
)
from ._transforms import remember_profile

__all__ = ["press_values", "IccLike", "OutputProfile", "RenderingIntent", "colors_to_profile", "keep_black", "output_profile",
           "print_intent", "to_profile"]

IccLike: TypeAlias = "Literal['srgb', 'display-p3'] | bytes"
"""An output profile: ``"srgb"``, ``"display-p3"`` or the bytes of an ICC profile."""

RenderingIntent: TypeAlias = Literal["relative-colorimetric", "perceptual", "saturation", "absolute-colorimetric",
                                     "relative_colorimetric", "absolute_colorimetric"]
"""How colours outside the output gamut are brought in: ``"relative-colorimetric"`` keeps in-gamut
colours exact and clips the rest, ``"perceptual"`` compresses the whole gamut smoothly,
``"saturation"`` keeps colours vivid for charts, ``"absolute-colorimetric"`` also simulates the
paper colour (for proofs)."""


@dataclass(frozen=True)
class OutputProfile:
    """A resolved output profile.

    Parameters
    ----------
    profile : lcms2.Profile
        The parsed profile.
    data : bytes
        The profile bytes to embed.
    space : str
        Its data colour space: ``"RGB"``, ``"CMYK"`` or ``"GRAY"``.
    srgb : bool
        Whether it is the sRGB keyword, so rendered pixels need no conversion.
    name : str
        Its description, used as the PDF output condition.
    """

    profile: Any
    data: bytes
    space: str
    srgb: bool
    name: str


@lru_cache(maxsize=PROFILE_CACHE)
def output_profile(icc: str | bytes) -> OutputProfile:
    """Resolve an ``icc=`` export option once; the result and its transforms are reused.

    Parameters
    ----------
    icc : {"srgb", "display-p3"} or bytes
        A built-in profile keyword or the contents of an ICC profile.

    Returns
    -------
    OutputProfile
        The parsed profile with the bytes to embed.

    Raises
    ------
    ValueError
        For an unknown keyword or bytes that are not an ICC profile.

    Examples
    --------
    >>> from svgwriter._internal._color._icc_output import output_profile
    >>> output_profile("display-p3").space
    'RGB'
    """
    from lcms2 import Profile

    if isinstance(icc, str):
        key = icc.strip().lower()
        if key not in OUTPUT_PROFILES:
            raise ValueError(f"unknown ICC profile {icc!r}; expected one of {sorted(OUTPUT_PROFILES)} or profile bytes")
        profile = Profile.srgb() if key == "srgb" else Profile.builtin(OUTPUT_PROFILES[key])
        data = profile.to_bytes()
        remember_profile(profile, data)
    else:
        key = None
        data = bytes(icc)
        try:
            profile = remember_profile(Profile.from_bytes(data), data)
        except Exception as error:
            raise ValueError(f"the icc bytes are not a readable ICC profile: {error}") from None
    space = str(getattr(profile.color_space, "value", profile.color_space)).upper()
    description = profile.description  # type: ignore[attr-defined]
    return OutputProfile(profile, data, space, key == "srgb", str(description or space))


def print_intent(intent: str | None) -> tuple[str, bool]:
    """The LittleCMS intent and black point compensation for an ``intent=`` export option.

    Parameters
    ----------
    intent : str, optional
        A :data:`RenderingIntent`; ``_`` may replace ``-``. Defaults to None, relative colorimetric.

    Returns
    -------
    (str, bool)
        The LittleCMS intent name and whether black point compensation applies: on for every
        intent but absolute colorimetric, so the darkest black maps to the darkest ink.

    Raises
    ------
    ValueError
        For an unknown intent.

    Examples
    --------
    >>> from svgwriter._internal._color._icc_output import print_intent
    >>> print_intent(None), print_intent("absolute_colorimetric")
    (('relative', True), ('absolute', False))
    """
    if intent is None:
        return OUTPUT_INTENT, True
    key = str(intent).strip().lower().replace("_", "-")
    if key not in OUTPUT_INTENTS:
        raise ValueError(f"unknown rendering intent {intent!r}; expected one of {sorted(OUTPUT_INTENTS)}")
    name = OUTPUT_INTENTS[key]
    return name, name in BPC_INTENTS


def keep_black(target: OutputProfile) -> dict[str, Any]:
    """Options that keep pure black as black ink only (0/0/0/100) when printing to CMYK."""
    return {"preserve_black": True} if target.space == "CMYK" else {}


def colors_to_profile(rgb: np.ndarray, target: OutputProfile, intent: str | None = None) -> np.ndarray:
    """Convert float sRGB colours to the target profile's values, in ``0..1`` per channel.

    Parameters
    ----------
    rgb : numpy.ndarray
        ``(..., 3)`` sRGB in ``0..1``.
    target : OutputProfile
        An RGB, CMYK or gray profile.
    intent : str, optional
        A :data:`RenderingIntent`. Defaults to relative colorimetric.

    Returns
    -------
    numpy.ndarray
        ``float64`` ``(..., channels)``: for CMYK, ink from 0 (none) to 1 (full).

    Examples
    --------
    >>> import numpy as np
    >>> from lcms2 import Profile, spaces
    >>> from svgwriter._internal._color._icc_output import colors_to_profile, output_profile
    >>> cmyk = output_profile(Profile.from_space(spaces.cmyk).to_bytes())
    >>> colors_to_profile(np.array([1.0, 1.0, 1.0]), cmyk).round(2).tolist()
    [0.0, 0.0, 0.0, 0.0]
    """
    from lcms2 import convert

    name, bpc = print_intent(intent)
    source = output_profile("srgb").profile
    values = np.asarray(convert(np.ascontiguousarray(rgb, dtype=np.float64), source, target.profile, intent=name,
                                bpc=bpc, normalized=True, **keep_black(target)), dtype=np.float64)
    return np.clip(values, 0.0, 1.0)


def to_profile(rgba: np.ndarray, target: OutputProfile, intent: str | None = None) -> np.ndarray:
    """Convert rendered ``uint8`` sRGB pixels to the target profile in one LittleCMS pass.

    Parameters
    ----------
    rgba : numpy.ndarray
        Straight ``uint8`` ``(H, W, 4)`` sRGB pixels.
    target : OutputProfile
        An RGB or CMYK profile.
    intent : str, optional
        A :data:`RenderingIntent`. Defaults to relative colorimetric with black point compensation.

    Returns
    -------
    numpy.ndarray
        ``uint8`` ``(H, W, 4)``: RGBA with alpha kept for an RGB profile (unchanged for sRGB), or
        CMYK ink (255 is full ink) for a CMYK profile.

    Raises
    ------
    ValueError
        If the profile is neither RGB nor CMYK.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter._internal._color._icc_output import output_profile, to_profile
    >>> red = np.array([[[255, 0, 0, 255]]], np.uint8)
    >>> to_profile(red, output_profile("display-p3")).tolist()
    [[[234, 51, 35, 255]]]
    """
    if target.srgb:
        return rgba
    if target.space not in ("RGB", "CMYK"):
        raise ValueError(f"cannot write pixels in a {target.space} profile; use an RGB or CMYK profile")
    from lcms2 import convert

    name, bpc = print_intent(intent)
    source = output_profile("srgb").profile
    converted = np.asarray(convert(np.ascontiguousarray(rgba[..., :3]), source, target.profile, intent=name,
                                   bpc=bpc, **keep_black(target)), dtype=np.uint8)
    if target.space == "CMYK":
        return converted
    return np.concatenate([converted, rgba[..., 3:]], axis=2)


def press_values(color: Any, target: OutputProfile) -> list[float]:
    """*color* as ink of the press profile *target*: its own values when it is already that ink.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from lcms2 import Profile, spaces
    >>> from svgwriter._internal._color._icc_output import output_profile
    >>> from svgwriter._internal._color._icc_output import press_values
    >>> press = output_profile(Profile.from_space(spaces.cmyk).to_bytes())
    >>> press_values(svg.Color([0, 0.6, 0.9, 0], space="cmyk"), press)
    [0.0, 0.6, 0.9, 0.0]
    """
    from ._transforms import profile_key

    space = color.space
    if space.profile is None or space.key == profile_key(target.profile):
        values = color._channels
    else:
        values = color.to(profile=target.profile)._channels
    return [round(float(v), INK_PRECISION) for v in values]
