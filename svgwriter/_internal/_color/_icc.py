"""
ICC colour management through the ``lcms2`` package: profiles, colours and pixels to sRGB.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from typing import Any

import numpy as np

from ._icc_constants import DEFAULT_INTENT, INTENTS, PROFILE_CACHE

__all__ = ["channel_index", "channel_names", "coated_cmyk", "color_to_srgb", "colorant_names", "load_profile",
           "normalized_domain", "pixels_to_srgb", "srgb_to_values", "values_to_srgb"]

INK_PERCENT = 100.0
"""lcms2 measures ink channels (CMY, CMYK, nCLR) in percent; svgwriter's ``normalized=True`` runs them 0 to 1."""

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


@lru_cache(maxsize=1)
def coated_cmyk() -> Any:
    """The ``"Coated CMYK"`` built-in (an ISO 12647-2 coated press), built once: its first use takes seconds.

    Returns
    -------
    lcms2.Profile
        The press profile that profile-less ``"cmyk"`` pixels are read and written in.

    Examples
    --------
    >>> from svgwriter._internal._color._icc import coated_cmyk
    >>> coated_cmyk().channels
    4
    """
    from lcms2 import Profile

    return Profile.builtin("Coated CMYK")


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
    values = np.asarray(components, dtype=np.float64)
    try:
        out = profile.transform(values, _srgb(), intent=_intent(intent), out_dtype=np.float64, normalized=True)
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
    return _unbounded_srgb(profile, np.ascontiguousarray(data), intent)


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
    from lcms2 import convert

    data = np.asarray(rgb, dtype=np.float64)
    source = _srgb()
    options: dict[str, Any] = {}
    if profile.color_space == "CMYK":
        # Pure black prints as black ink only; that needs profiles at both ends, so colours outside sRGB are clipped.
        source, data = _srgb_profile(), np.clip(data, 0.0, 1.0)
        options["preserve_black"] = True
    try:
        out = convert(np.ascontiguousarray(data), source, profile, intent=_intent(intent), out_dtype=np.float32,
                      normalized=True, **options)
    except Exception:
        return None
    return np.asarray(out, dtype=np.float32).reshape(data.shape[:-1] + (profile.channels,))


@lru_cache(maxsize=1)
def _srgb() -> Any:
    """The sRGB colour space: LittleCMS mirrors negative values like CSS, so out-of-gamut colours stay smooth."""
    from lcms2 import spaces

    return spaces.srgb


@lru_cache(maxsize=1)
def _srgb_profile() -> Any:
    from lcms2 import Profile

    return Profile.srgb()


def _unbounded_srgb(profile: Any, device: np.ndarray, intent: str | None) -> np.ndarray | None:
    """LittleCMS to float sRGB that may leave ``0..1`` for colours outside its gamut."""
    try:
        rgb = profile.transform(device, _srgb(), intent=_intent(intent), out_dtype=np.float32, normalized=True)
    except Exception:
        return None
    return np.asarray(rgb, np.float32).reshape(device.shape[:-1] + (3,))


def channel_names(source: Any) -> tuple[str, ...]:
    """The channel names of an lcms2 colour space or profile, lowercase for spaces, as the profile spells inks.

    Parameters
    ----------
    source : lcms2.Profile or lcms2.spaces.ColorSpace
        A parsed profile (an nCLR profile with a colorant table gives its ink names) or a colour space.

    Returns
    -------
    tuple of str
        One name per channel: ``("c", "m", "y", "k")`` for CMYK, ``("r", "g", "b")`` for RGB, ``("ch1", ...)`` for
        an nCLR profile without ink names.

    Examples
    --------
    >>> from svgwriter._internal._color._icc import channel_names
    >>> from lcms2 import spaces
    >>> channel_names(spaces.cmyk)
    ('c', 'm', 'y', 'k')
    """
    return tuple(source.channel_names)


def colorant_names(source: Any) -> tuple[str, ...]:
    """The ink names a profile's colorant table lists, or an empty tuple when it has none.

    Examples
    --------
    >>> from lcms2 import Profile
    >>> from svgwriter._internal._color._icc import colorant_names
    >>> colorant_names(Profile.srgb())
    ()
    """
    table = source.colorant_table() if hasattr(source, "colorant_table") else None
    return tuple(name for name, _ in table) if table else ()


def channel_index(names: Sequence[str], name: str, *, what: str = "this colour") -> int:
    """The index of the channel called *name* among *names*, matched case-insensitively.

    Parameters
    ----------
    names : sequence of str
        The channel names, such as :func:`channel_names` gives.
    name : str
        The name to find, e.g. ``"k"`` or ``"PANTONE 185 C"``.
    what : str, optional
        What the names belong to, for the error. Defaults to ``"this colour"``.

    Returns
    -------
    int
        The channel's position.

    Raises
    ------
    KeyError
        If no channel has that name; the message lists the names to write instead.

    Examples
    --------
    >>> from svgwriter._internal._color._icc import channel_index
    >>> channel_index(["Cyan", "PANTONE 185 C"], "pantone 185 c")
    1
    """
    key = str(name).strip().casefold()
    for index, candidate in enumerate(names):
        if candidate.casefold() == key:
            return index
    raise KeyError(f"{what} has no channel {name!r}; it has {list(names)}")


def normalized_domain(source: Any) -> list[tuple[float, float]]:
    """The nominal range of each channel in svgwriter's units: inks ``0..1`` instead of lcms2's percent.

    Parameters
    ----------
    source : lcms2.Profile or lcms2.spaces.ColorSpace
        What to read ``device_domain`` from.

    Returns
    -------
    list of tuple of float
        One ``(low, high)`` per channel; every other space keeps lcms2's values (Lab L* ``0..100``, XYZ ``0..1.99997``).

    Examples
    --------
    >>> from lcms2 import spaces
    >>> from svgwriter._internal._color._icc import normalized_domain
    >>> normalized_domain(spaces.cmyk)[3]
    (0.0, 1.0)
    """
    return [(low / INK_PERCENT, high / INK_PERCENT) if _is_ink(source) else (low, high)
            for low, high in source.device_domain]


def _is_ink(source: Any) -> bool:
    """Whether the channels are ink amounts: CMY(K) and nCLR profiles (a colour space's ``3CLR`` is LCh, not ink)."""
    signature = getattr(source, "color_space", None)
    if signature is None:  # a ColorSpace object
        raw = source.icc_colour_space_signature
        return raw in (b"CMYK", b"CMY ")
    text = str(getattr(signature, "value", signature)).strip().upper()
    return text in ("CMY", "CMYK") or text.endswith("CLR")
