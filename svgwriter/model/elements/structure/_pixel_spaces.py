"""
Pixel arrays in other colour spaces: CSS spaces, naive CMYK and ICC profiles, to and from the sRGB core.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from ...color import convert_array
from ._constants import CHANNEL_MAX, CMYK_SPACE, SRGB_SPACE, UNIT_SPACES

if TYPE_CHECKING:
    from ....types import ColorSpaceName

__all__ = ["from_srgb", "split_space", "to_srgb"]


def _space(space: str) -> str:
    key = str(space).strip().lower().replace("_", "-")
    if key == CMYK_SPACE:
        return key
    convert_array(np.zeros(3), key, SRGB_SPACE)  # type: ignore[arg-type]
    return key


def _profile(profile: bytes) -> Any:
    from ...._internal._color._icc import load_profile

    parsed = load_profile(bytes(profile))
    if parsed is None:
        raise ValueError("profile is not a readable ICC profile")
    return parsed


def _channels(space: str, profile: Any) -> int:
    if profile is not None:
        return int(profile.channels)
    return 4 if space == CMYK_SPACE else 3


def _unit(space: str, profile: Any) -> bool:
    if profile is not None:
        return profile.color_space not in ("Lab", "XYZ")
    return space in UNIT_SPACES


def split_space(data: np.ndarray, space: str, profile: bytes | None) -> tuple[np.ndarray, np.ndarray | None, str, Any]:
    """Split a ``(H, W, C)`` array given in *space* or *profile* into its channels and alpha.

    Parameters
    ----------
    data : numpy.ndarray
        ``(H, W, C)``: the space's channels, optionally followed by alpha.
    space : str
        The colour space name.
    profile : bytes or None
        ICC profile bytes describing the channels instead.

    Returns
    -------
    tuple
        ``(channels, alpha, space, parsed_profile)``: ``float64`` channels in their natural units
        (``uint8`` read as ``0..255`` for spaces measured ``0..1``), the alpha plane in ``0..1``
        or None, the normalised space name and the parsed profile or None.

    Raises
    ------
    ValueError
        If the space or profile is unknown or the channel count does not fit.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.model.elements.structure._pixel_spaces import split_space
    >>> values, alpha, space, _ = split_space(np.zeros((1, 2, 5), np.uint8), "cmyk", None)
    >>> values.shape, alpha.shape, space
    ((1, 2, 4), (1, 2, 1), 'cmyk')
    """
    key = _space(space)
    parsed = _profile(profile) if profile is not None else None
    count = _channels(key, parsed)
    if data.ndim != 3 or data.shape[2] not in (count, count + 1):
        raise ValueError(f"{'the profile' if parsed is not None else repr(key)} takes (H, W, {count}) or "
                         f"(H, W, {count + 1}) with alpha last, got shape {data.shape}")
    values = data.astype(np.float64)
    if data.dtype == np.uint8:
        values = values / CHANNEL_MAX
        if not _unit(key, parsed):
            raise ValueError(f"{key!r} values have their own units; pass floats, not uint8")
    alpha = values[..., count:] if data.shape[2] > count else None
    return values[..., :count], alpha, key, parsed


def to_srgb(values: np.ndarray, space: str, profile: Any = None) -> np.ndarray:
    """Convert channels in *space* (or *profile*) to unbounded ``float32`` sRGB.

    Parameters
    ----------
    values : numpy.ndarray
        ``(H, W, C)`` channels from :func:`split_space`.
    space : str
        The normalised space name.
    profile : lcms2.Profile, optional
        The parsed profile, which takes over from `space`. Defaults to None.

    Returns
    -------
    numpy.ndarray
        ``float32`` ``(H, W, 3)`` sRGB; colours outside its gamut leave ``0..1``.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.model.elements.structure._pixel_spaces import to_srgb
    >>> to_srgb(np.array([[[0.0, 1.0, 1.0, 0.0]]]), "cmyk").tolist()
    [[[1.0, 0.0, 0.0]]]
    """
    if profile is not None:
        from ...._internal._color._icc import values_to_srgb

        converted = values_to_srgb(profile, values)
        if converted is None:
            raise ValueError(f"LittleCMS cannot convert {profile.color_space} values to sRGB")
        return converted
    if space == CMYK_SPACE:
        black = values[..., 3:]
        return (1 - np.minimum(1.0, values[..., :3] * (1 - black) + black)).astype(np.float32)
    return convert_array(values, space, SRGB_SPACE).astype(np.float32)  # type: ignore[arg-type]


def from_srgb(rgb: np.ndarray, space: ColorSpaceName | str, profile: bytes | None = None) -> np.ndarray:
    """Convert ``(H, W, 3)`` sRGB to *space* (or *profile*); the inverse of :func:`to_srgb`.

    Parameters
    ----------
    rgb : numpy.ndarray
        Unbounded sRGB.
    space : str
        A CSS colour space name or ``"cmyk"``.
    profile : bytes, optional
        ICC profile bytes, which take over from `space`. Defaults to None.

    Returns
    -------
    numpy.ndarray
        ``float32`` ``(H, W, C)`` in the space's units.

    Raises
    ------
    ValueError
        If the space or profile is unknown.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.model.elements.structure._pixel_spaces import from_srgb
    >>> from_srgb(np.array([[[1.0, 0.0, 0.0]]]), "cmyk").tolist()
    [[[0.0, 1.0, 1.0, 0.0]]]
    """
    key = _space(space)
    if profile is not None:
        from ...._internal._color._icc import srgb_to_values

        converted = srgb_to_values(_profile(profile), rgb)
        if converted is None:
            raise ValueError("LittleCMS cannot convert sRGB to this profile")
        return converted
    if key == CMYK_SPACE:
        clipped = np.clip(rgb, 0.0, 1.0)
        black = 1 - clipped.max(axis=-1, keepdims=True)
        ink = np.divide(1 - clipped - black, 1 - black, out=np.zeros_like(clipped), where=black < 1)
        return np.concatenate([ink, black], axis=-1).astype(np.float32)
    return convert_array(rgb, SRGB_SPACE, key).astype(np.float32)  # type: ignore[arg-type]
