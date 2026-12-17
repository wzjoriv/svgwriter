"""
The colour space a :class:`~svgwriter.model.color.Color` is held in: a CSS space by name, or an ICC profile.
"""

from __future__ import annotations

from functools import cached_property
from os import PathLike
from pathlib import Path
from typing import Any

from ._constants import CMYK_CHANNELS, COLOR_CHANNELS
from ._spaces import color_space

__all__ = ["CMYK", "SRGB", "ColorSpace", "css_space", "forget", "profile_space", "space_of"]


class ColorSpace(str):
    """One colour space: its name, channel names, ICC profile and identity key; interned, so compare freely.

    ``"cmyk"`` holds ink amounts ``0..1`` with no profile of its own: they preview through the built-in Coated
    CMYK press. A CSS space or ``"cmyk"`` *is* its name (``space == "oklch"`` holds and it keys dicts as the plain string); a profile
    space is named by the profile description and compared by the profile's MD5, so the same profile loaded
    twice is the same space and two profiles with one description are not.

    Examples
    --------
    >>> from svgwriter.model.color._space import css_space
    >>> space = css_space("oklch")
    >>> space, space == "oklch", space.channels, space.profile
    ('oklch', True, ('l', 'c', 'h'), None)
    """

    profile: Any
    """The ``lcms2.Profile`` the channels are device values of, or None for a CSS space."""
    key: bytes
    """The identity: the CSS name, or the MD5 of the profile's bytes."""
    device: bool
    """Whether the channels are device values LittleCMS converts (``"cmyk"`` and profile spaces), not CSS maths."""

    def __new__(cls, name: str, profile: Any = None, key: bytes | None = None, device: bool = False) -> ColorSpace:
        made = super().__new__(cls, name)
        made.profile = profile
        made.key = name.encode() if key is None else key
        made.device = device or profile is not None
        return made

    @cached_property
    def channels(self) -> tuple[str, ...]:
        """The short channel names, e.g. ``("l", "c", "h")``; a profile's own ink names for a profile space."""
        if self.profile is None and self.device:
            return CMYK_CHANNELS
        if self.profile is None:
            from ._space_info import space_channel_names

            return space_channel_names(self)
        from ..._internal._color._icc import channel_names

        return channel_names(self.profile)

    @property
    def lcms2(self) -> Any:
        """What LittleCMS converts from and to: the profile, or the ``lcms2.spaces`` colour space."""
        if self.profile is not None:
            return self.profile
        if self.device:
            from ..._internal._color._icc import coated_cmyk

            return coated_cmyk()
        from lcms2 import spaces

        return spaces.get(str(self))

    @property
    def size(self) -> int:
        """How many channels a colour in this space has (alpha aside)."""
        return len(self.channels) if self.device else COLOR_CHANNELS

    def __eq__(self, other: object) -> bool:
        if isinstance(other, ColorSpace):
            return self.key == other.key
        return self.profile is None and str.__eq__(self, other)

    def __ne__(self, other: object) -> bool:
        return not self.__eq__(other)

    def __hash__(self) -> int:
        return str.__hash__(self) if self.profile is None else hash(self.key)

    def __reduce__(self) -> Any:
        if self.profile is None:
            return css_space, (str(self),)
        from ..._internal._color._transforms import profile_bytes

        return _from_bytes, (profile_bytes(self.profile),)


_INTERNED: dict[Any, ColorSpace] = {}


def css_space(name: str) -> ColorSpace:
    """The interned space of a CSS ``color-mix()`` space name (``-`` or ``_``); ValueError if unknown.

    Examples
    --------
    >>> from svgwriter.model.color._space import css_space
    >>> css_space("xyz") is css_space("xyz-d65")
    True
    """
    if isinstance(name, ColorSpace):
        return name
    try:
        return _INTERNED[name]
    except KeyError:
        pass
    canonical = color_space(name)
    found = _INTERNED.get(canonical) or ColorSpace(canonical)
    _INTERNED[canonical] = _INTERNED[name] = found
    return found


def forget(name: str) -> None:
    """Drop the interned space *name* (a registered space that was replaced or removed)."""
    for key in [key for key, space in _INTERNED.items() if isinstance(key, str) and str(space) == name and space.profile is None]:
        del _INTERNED[key]


def profile_space(profile: Any) -> ColorSpace:
    """The interned space of an ``lcms2.Profile``: the same profile bytes always give the same space.

    Examples
    --------
    >>> from lcms2 import Profile
    >>> from svgwriter.model.color._space import profile_space
    >>> profile_space(Profile.srgb()) == profile_space(Profile.srgb()), str(profile_space(Profile.srgb()))
    (True, 'sRGB built-in')
    """
    from ..._internal._color._transforms import profile_key

    key = profile_key(profile)
    found = _INTERNED.get(key)
    if found is None:
        found = _INTERNED[key] = ColorSpace(str(profile.description or profile.color_space), profile, key)
    return found


def space_of(space: str | None = None, profile: Any = None) -> ColorSpace:
    """The space ``space=`` and ``profile=`` name together; *profile* is a name from ``svg.colors.profiles``,
    bytes, a path or an ``lcms2.Profile``.

    Raises
    ------
    ValueError
        If the space is unknown, the profile unreadable, or both are given and the profile's data space is not
        `space`.

    Examples
    --------
    >>> from lcms2 import Profile
    >>> from svgwriter.model.color._space import space_of
    >>> space_of("cmyk"), space_of(None), str(space_of("srgb", Profile.srgb()))
    ('cmyk', 'srgb', 'sRGB built-in')
    """
    if profile is None:
        return css_space("srgb" if space is None else space)
    found = profile_space(_profile(profile))
    if space is not None:
        wanted = css_space(space)
        kind = str(getattr(found.profile.color_space, "value", found.profile.color_space)).strip().lower()
        if kind != ("rgb" if wanted == "srgb" else str(wanted)):
            raise ValueError(f"space={str(space)!r} does not match profile {str(found)!r}, whose colours are {kind}")
    return found


def _profile(profile: Any) -> Any:
    from ..._internal._color._icc import load_profile

    if isinstance(profile, str):
        from ._registry import PROFILES

        found = PROFILES.find(profile)
        if found is not None:
            return found
        if not Path(profile).is_file():
            raise PROFILES.missing(profile)
    if isinstance(profile, (bytes, bytearray, memoryview)):
        data = bytes(profile)
    elif isinstance(profile, (str, PathLike)):
        data = Path(profile).read_bytes()
    else:
        return profile
    loaded = load_profile(data)
    if loaded is None:
        raise ValueError("profile= is not a readable ICC profile")
    return loaded


def _from_bytes(data: bytes) -> ColorSpace:
    from ..._internal._color._icc import load_profile

    return profile_space(load_profile(data))


SRGB = css_space("srgb")
"""The sRGB space, where positional ``Color(r, g, b)`` lives."""
CMYK = _INTERNED["cmyk"] = ColorSpace("cmyk", device=True)
"""Ink amounts with no profile of their own, previewed and converted through the built-in Coated CMYK."""
