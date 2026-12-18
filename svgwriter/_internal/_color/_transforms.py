"""
The one table of LittleCMS transforms: each pair of profiles or spaces, intent and black handling is built once.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from typing import TYPE_CHECKING, Any
from weakref import WeakKeyDictionary

from ..._internal._lazy import lazy_numpy
from ._icc_constants import TRANSFORM_CACHE

if TYPE_CHECKING:
    import numpy as np
else:
    np = lazy_numpy(globals())

__all__ = ["apply", "profile_key", "srgb_profile", "transform"]


@lru_cache(maxsize=TRANSFORM_CACHE)
def transform(source: Any, target: Any, intent: str = "relative", black: bool = False, bpc: bool = False) -> Any:
    """The LittleCMS transform from *source* to *target*, built on first use and kept.

    Building a transform takes milliseconds while applying it to one colour takes microseconds, so every
    profile conversion asks this table instead of building its own.

    Parameters
    ----------
    source, target : lcms2.Profile or lcms2.spaces.ColorSpace
        The two ends; profiles are compared by identity, so pass the cached objects of
        :func:`~svgwriter._internal._color._icc.load_profile`.
    intent : str, optional
        The LittleCMS intent name. Defaults to ``"relative"``.
    black : bool, optional
        Keep pure black as black ink only when the target is CMYK. Defaults to False.
    bpc : bool, optional
        Black point compensation. Defaults to False.

    Returns
    -------
    lcms2.Transform
        A transform with channels normalized to ``0..1`` (inks included).

    Examples
    --------
    >>> from lcms2 import Profile, spaces
    >>> from svgwriter._internal._color._transforms import transform
    >>> srgb = Profile.srgb()
    >>> transform(srgb, spaces.srgb) is transform(srgb, spaces.srgb)
    True
    """
    from lcms2 import Transform

    options: dict[str, Any] = {"preserve_black": True} if black else {}
    return Transform(source, target, intent=intent, bpc=bpc, normalized=True, **options)


def apply(source: Any, target: Any, values: np.ndarray, *, intent: str = "relative", black: bool = False,
          bpc: bool = False, dtype: Any = None) -> np.ndarray:
    """*values* ``(..., source channels)`` converted to ``(..., target channels)``, channels normalized to ``0..1``.

    Between two profiles this applies the cached :func:`transform`. When an end is a colour space (``lcms2.spaces``)
    the conversion runs through XYZ with that space's own unbounded maths, so values outside ``0..1`` survive.
    Integer values are read over their type's full range (``uint8`` 255 is 1). `dtype` defaults to ``float64``.

    Examples
    --------
    >>> import numpy as np
    >>> from lcms2 import Profile, spaces
    >>> from svgwriter._internal._color._transforms import apply
    >>> apply(Profile.srgb(), spaces.srgb, np.array([1.0, 0.5, 0.0])).round(3).tolist()[:2]
    [1.0, 0.5]
    """
    from lcms2 import Profile, convert

    dtype = np.float64 if dtype is None else dtype
    data = np.ascontiguousarray(values)
    data = data if data.dtype.kind in "uf" else data.astype(np.float64)
    if isinstance(source, Profile) and isinstance(target, Profile):
        out = transform(source, target, intent, black, bpc).apply(data, out_dtype=dtype)
    else:
        out = convert(data, source, target, intent=intent, bpc=bpc, out_dtype=dtype, normalized=True)
    return np.asarray(out, dtype=dtype).reshape(data.shape[:-1] + (-1,))


def profile_bytes(profile: Any) -> bytes:
    """The bytes of *profile*: those it was read from, or its own the first time it is seen.

    Examples
    --------
    >>> from lcms2 import Profile
    >>> from svgwriter._internal._color._transforms import profile_bytes
    >>> profile = Profile.srgb()
    >>> profile_bytes(profile) is profile_bytes(profile)
    True
    """
    return _held(profile)[1]


def _held(profile: Any) -> tuple[bytes, bytes]:
    held = _HELD.get(profile)
    if held is None:
        data = profile.to_bytes()
        held = _HELD[profile] = (hashlib.md5(data, usedforsecurity=False).digest(), data)
    return held


def profile_key(profile: Any) -> bytes:
    """A profile's identity: the MD5 of its bytes, worked out once per profile object.

    The header's profile ID is not trusted: a profile edited after it was made keeps a stale one.

    Examples
    --------
    >>> from lcms2 import Profile
    >>> from svgwriter._internal._color._transforms import profile_key
    >>> profile_key(Profile.srgb()) == profile_key(Profile.srgb())
    True
    """
    return _held(profile)[0]


_HELD: WeakKeyDictionary[Any, tuple[bytes, bytes]] = WeakKeyDictionary()
"""Each profile object seen with its key and its bytes as first seen.

A profile read from bytes writes back exactly those bytes, but LittleCMS rewrites a built-in one once it has been
used, so the first bytes are kept to identify and embed it."""


@lru_cache(maxsize=1)
def srgb_profile() -> Any:
    """The built-in LittleCMS sRGB profile."""
    from lcms2 import Profile

    return Profile.srgb()
