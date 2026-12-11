"""
The colour space a :class:`~svgwriter.model.color.Color` is held in: a CSS space by name, or an ICC profile.
"""

from __future__ import annotations

from functools import cached_property
from typing import Any

from ._spaces import color_space

__all__ = ["SRGB", "ColorSpace", "css_space", "profile_space"]


class ColorSpace(str):
    """One colour space: its name, channel names, ICC profile and identity key; interned, so compare freely.

    A CSS space *is* its name (``space == "oklch"`` holds and it keys dicts as the plain string); a profile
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
    """The identity: the CSS name, or the profile's MD5 (its header ID, computed when blank)."""

    def __new__(cls, name: str, profile: Any = None, key: bytes | None = None) -> ColorSpace:
        made = super().__new__(cls, name)
        made.profile = profile
        made.key = name.encode() if key is None else key
        return made

    @cached_property
    def channels(self) -> tuple[str, ...]:
        """The short channel names, e.g. ``("l", "c", "h")``; a profile's own ink names for a profile space."""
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
        from lcms2 import spaces

        return spaces.get(str(self))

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
        return _from_bytes, (self.profile.to_bytes(),)


_INTERNED: dict[Any, ColorSpace] = {}


def css_space(name: str) -> ColorSpace:
    """The interned space of a CSS ``color-mix()`` space name (``-`` or ``_``); ValueError if unknown.

    Examples
    --------
    >>> from svgwriter.model.color._space import css_space
    >>> css_space("xyz") is css_space("xyz-d65")
    True
    """
    try:
        return _INTERNED[name]
    except KeyError:
        pass
    canonical = color_space(name)
    found = _INTERNED.get(canonical) or ColorSpace(canonical)
    _INTERNED[canonical] = _INTERNED[name] = found
    return found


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


def _from_bytes(data: bytes) -> ColorSpace:
    from ..._internal._color._icc import load_profile

    return profile_space(load_profile(data))


SRGB = css_space("srgb")
"""The sRGB space, where positional ``Color(r, g, b)`` lives."""
