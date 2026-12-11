"""
Pixel arrays in other colour spaces: CSS spaces, coated CMYK and ICC profiles, to and from the sRGB core.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from ...color import convert_array
from ._constants import CHANNEL_MAX, CMYK_SPACE, COATED_INTENT, SRGB_SPACE, UNIT_SPACES

if TYPE_CHECKING:
    from ....types import ColorSpaceName

__all__ = ["channel_of", "from_srgb", "names_of", "split_space", "to_srgb"]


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


def _coated() -> Any:
    from ...._internal._color._icc import coated_cmyk

    return coated_cmyk()


def _channels(space: str, profile: Any) -> int:
    if profile is not None:
        return int(profile.channels)
    return 4 if space == CMYK_SPACE else 3


def _unit(space: str, profile: Any) -> bool:
    if profile is not None:
        return profile.color_space not in ("Lab", "XYZ")
    return space in UNIT_SPACES


def names_of(space: str, profile: bytes | None = None) -> tuple[str, ...]:
    """The channel names of pixels in *space* or *profile*: ``c, m, y, k``, ``r, g, b`` or a profile's ink names.

    Parameters
    ----------
    space : str
        A CSS colour space or ``"cmyk"``.
    profile : bytes, optional
        ICC profile bytes whose channels (an nCLR profile's colorant names) replace the space's. Defaults to None.

    Returns
    -------
    tuple of str
        One name per channel, without alpha.

    Raises
    ------
    ValueError
        If the space or profile is unknown.

    Examples
    --------
    >>> from svgwriter.model.elements.structure._pixel_spaces import names_of
    >>> names_of("cmyk")
    ('c', 'm', 'y', 'k')
    >>> names_of("oklch")
    ('l', 'c', 'h')
    """
    if profile is not None:
        return tuple(_profile(profile).channel_names or ())
    key = _space(space)
    if key == CMYK_SPACE:
        from lcms2 import spaces

        return tuple(spaces.cmyk.channel_names or ())
    from ...color import space_channel_names

    return space_channel_names(key)


def channel_of(values: np.ndarray, name: str, space: str, profile: bytes | None = None) -> np.ndarray:
    """The plane of *values* (``(H, W, C)``) for the channel called *name* (any case, short or long spelling).

    Raises
    ------
    KeyError
        If the space has no such channel; the message lists the names to write instead.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.model.elements.structure._pixel_spaces import channel_of
    >>> channel_of(np.arange(4.0).reshape(1, 1, 4), "K", "cmyk").tolist()
    [[3.0]]
    """
    names = names_of(space, profile)
    if profile is None and _space(space) != CMYK_SPACE:
        from ...color import space_channel

        return values[..., space_channel(_space(space), name)]
    from ...._internal._color._icc import channel_index

    what = "the profile" if profile is not None else repr(_space(space))
    return values[..., channel_index(names, name, what=what)]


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
        names = ", ".join(names_of(key, profile))
        raise ValueError(f"{'the profile' if parsed is not None else repr(key)} takes (H, W, {count}) or "
                         f"(H, W, {count + 1}) with alpha last (channels {names}), got shape {data.shape}")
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
    >>> print(to_srgb(np.array([[[0.0, 1.0, 1.0, 0.0]]]), "cmyk").round(2))
    [[[0.89 0.12 0.15]]]
    """
    coated = space == CMYK_SPACE and profile is None
    if coated:
        profile = _coated()
    if profile is not None:
        from ...._internal._color._icc import values_to_srgb

        converted = values_to_srgb(profile, values, COATED_INTENT if coated else None)
        if converted is None:
            raise ValueError(f"LittleCMS cannot convert {profile.color_space} values to sRGB")
        return converted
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
    >>> print(from_srgb(np.array([[[1.0, 0.0, 0.0]]]), "cmyk").round(2))
    [[[0.   0.99 1.   0.  ]]]
    """
    key = _space(space)
    if profile is not None or key == CMYK_SPACE:
        from ...._internal._color._icc import srgb_to_values

        converted = srgb_to_values(_profile(profile) if profile is not None else _coated(), rgb,
                                   COATED_INTENT if profile is None else None)
        if converted is None:
            raise ValueError("LittleCMS cannot convert sRGB to this profile")
        return converted
    return convert_array(rgb, SRGB_SPACE, key).astype(np.float32)  # type: ignore[arg-type]
