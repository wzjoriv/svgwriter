"""
The color-space and ICC-profile registries, ``svg.registry.color_space`` and ``svg.registry.profile``, browsed as
``svg.colors.spaces`` and ``svg.colors.profiles``.

A registered space joins the conversion tree under CIE XYZ (D65), so every place that takes a space name
(``Color.to``, ``mix``, ``tint``, ``shade``, ``convert_array``, ``to_css``) takes it. A registered profile is a
name for an ICC profile, loaded on first use, that every ``profile=`` and ``icc=`` option takes.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..._internal._color._icc_constants import CUBE_SUFFIX
from ..._internal._lazy import lazy_numpy
from ..._internal._messages import count
from ..._internal._pictured import Pictured
from ..._internal._registry import Registry
from ._constants import (
    BUILTIN_PROFILES,
    CMYK_CHANNELS,
    COLOR_CHANNELS,
    COLOR_SPACE_NAMES,
    CSS_FALLBACK_SPACE,
    PROFILE_SPACE_INTENT,
    SPACE_PREVIEW_CELL,
    SPACE_PREVIEW_STEPS,
    WHITE_POINT_ROOT,
)

__all__ = ["PROFILES", "SPACES", "ProfileRegistry", "ColorSpaceDefinition", "SpaceRegistry"]

if TYPE_CHECKING:
    import numpy as np

    from ...types import ProfileLike
else:
    np = lazy_numpy(globals())

ArrayConvert = Callable[["np.ndarray"], Any]
Range = tuple[float | None, float | None]


@dataclass(frozen=True)
class ColorSpaceDefinition(Pictured):
    """A color space: how its three channels convert to and from CIE XYZ (D65), and what they are called.

    Parameters
    ----------
    name : str
        The name every ``space=`` takes once registered.
    to_xyz, from_xyz : callable
        Convert a numpy array of shape ``(..., 3)`` (channels on the last axis) to CIE XYZ with the D65
        white (Y of white is 1) and back. Both are vectorized: one call converts a whole image.
    channels : sequence of str
        The three channel names, as ``color.space.channels`` lists them and image channel lookups take them.
    ranges : sequence of (float or None, float or None), optional
        Each channel's nominal ``(low, high)`` for ``clamp``; None leaves an end open. Defaults to None, all
        open.
    hue : int, optional
        The index of a hue channel in degrees, which mixing interpolates round the wheel. Defaults to None.
    css : str, optional
        The CSS space ``to_css()`` writes a color of this space in, since CSS cannot name it. Defaults to
        ``"oklch"``, which keeps every color (it has no gamut).

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> scale = np.array([2.0, 2.0, 2.0])
    >>> double = svg.types.ColorSpaceDefinition("double-xyz", to_xyz=lambda v: v / scale, from_xyz=lambda v: v * scale,
    ...                           channels=("x", "y", "z"))
    >>> double.channels
    ('x', 'y', 'z')
    """

    name: str
    to_xyz: ArrayConvert = field(repr=False)
    from_xyz: ArrayConvert = field(repr=False)
    channels: tuple[str, ...]
    ranges: tuple[Range, ...] | None = None
    hue: int | None = None
    css: str = CSS_FALLBACK_SPACE

    def __svgwriter__(self) -> Any:
        """A strip per channel: the channel swept across its range, the others at their middle, in sRGB."""
        from ..elements import Group
        from ._space_arrays import convert_array

        ranges = [(0.0 if low is None else low, 1.0 if high is None else high)
                  for low, high in (self.ranges or ((None, None),) * len(self.channels))]
        steps = np.linspace(0.0, 1.0, SPACE_PREVIEW_STEPS)
        middle = np.array([(low + high) / 2 for low, high in ranges])
        group = Group()
        for row, (low, high) in enumerate(ranges):
            values = np.tile(middle, (SPACE_PREVIEW_STEPS, 1))
            values[:, row] = low + (high - low) * steps
            rgb = np.clip(convert_array(np.asarray(self.to_xyz(values), dtype=float), WHITE_POINT_ROOT, "srgb"), 0, 1)
            for column, color in enumerate(rgb):
                group.rect(column * SPACE_PREVIEW_CELL, row * SPACE_PREVIEW_CELL, SPACE_PREVIEW_CELL,
                           SPACE_PREVIEW_CELL, fill=tuple(color.tolist()))
        return group

    def __post_init__(self) -> None:
        object.__setattr__(self, "channels", tuple(str(c).lower() for c in self.channels))
        if self.ranges is not None:
            object.__setattr__(self, "ranges", tuple((low, high) for low, high in self.ranges))


class SpaceRegistry(Registry[ColorSpaceDefinition]):
    """Color spaces by name: the CSS ones built in, and your own, defined by their conversion to XYZ.

    Register a space with a call, ``svg.registry.color_space(name, to_xyz=, from_xyz=, channels=, ranges=, hue=,
    css=)``, or with ``add(name, space)`` for a :class:`ColorSpaceDefinition` you made. Its name then works everywhere a
    space is taken: ``Color(values, space=name)``, ``color.to(name)``, ``mix``/``tint``/``shade``
    ``space=``, :func:`~svgwriter.colors.convert_array` and gradients of colors in it. ``to_css()`` writes
    such a color in its ``css`` fallback space; ``svg.colors.spaces`` browses them. Built-in spaces cannot be replaced or removed. Packages add
    spaces through the ``svgwriter.color_space`` entry-point group, whose object is a :class:`ColorSpaceDefinition`.

    Examples
    --------
    >>> import numpy as np
    >>> import svgwriter as svg
    >>> scale = np.array([2.0, 2.0, 2.0])
    >>> _ = svg.registry.color_space("double-xyz", to_xyz=lambda v: v / scale, from_xyz=lambda v: v * scale,
    ...                       channels=("x", "y", "z"))
    >>> [round(float(c), 3) for c in svg.Color("white").to("double-xyz").channels]
    [1.901, 2.0, 2.178]
    >>> svg.Color([1.0, 1.0, 1.0], space="double-xyz").to_css(precision=2)
    'oklch(0.8 0.02 29.05)'
    >>> _ = svg.registry.color_space.unregister("double-xyz")
    """

    def __call__(self, name: str, *, to_xyz: ArrayConvert | None = None,  # type: ignore[override]
                 from_xyz: ArrayConvert | None = None, channels: Sequence[str] | None = None,
                 ranges: Sequence[Range] | None = None, hue: int | None = None, css: str = CSS_FALLBACK_SPACE,
                 profile: ProfileLike | None = None, replace: bool = False) -> ColorSpaceDefinition:
        """Register the space *name* and return it: from its conversions, or from a 3-channel ICC profile.

        Parameters
        ----------
        name : str
            The name ``space=`` takes.
        to_xyz, from_xyz : callable, optional
            The vectorized conversions to and from CIE XYZ (D65) on ``(..., 3)`` arrays. Required unless
            `profile` is given.
        channels : sequence of str, optional
            The three channel names. Required unless `profile` is given, which names them itself.
        ranges : sequence of (float or None, float or None), optional
            Each channel's ``(low, high)`` for ``clamp``. Defaults to None: all open, or the profile's ranges.
        profile : str, os.PathLike, bytes or lcms2.Profile, optional
            A 3-channel ICC profile (RGB, Lab, ...) whose values the space holds: a path, its bytes, a loaded
            profile or a name from ``svg.colors.profiles``. LittleCMS converts through the profile's D50
            connection space, adapted to D65, with transforms cached. Defaults to None.
        hue : int, optional
            The index of a hue channel in degrees. Defaults to None.
        css : str, optional
            The CSS space ``to_css()`` falls back to. Defaults to ``"oklch"``.
        replace : bool, optional
            Replace a space you registered under the name. Defaults to False.

        Returns
        -------
        ColorSpaceDefinition
            The registered space.

        Raises
        ------
        ValueError
            If the name is taken (always for a built-in space), the channels, ranges, hue or css are wrong, or
            the profile does not have three channels (CMYK and other ink profiles register with
            ``svg.registry.profile``).

        Examples
        --------
        >>> import svgwriter as svg
        >>> _ = svg.registry.color_space("p3-icc", profile="display-p3")
        >>> svg.Color("red").to("p3-icc").space.channels
        ('r', 'g', 'b')
        >>> _ = svg.registry.color_space.unregister("p3-icc")
        """
        if profile is not None:
            if to_xyz is not None or from_xyz is not None:
                raise ValueError("give profile= or to_xyz=/from_xyz=, not both")
            space = profile_space(name, profile, channels, ranges, hue, css)
        elif to_xyz is None or from_xyz is None or channels is None:
            raise TypeError("a color space needs to_xyz=, from_xyz= and channels=, or profile=")
        else:
            space = ColorSpaceDefinition(name, to_xyz, from_xyz, tuple(channels), None if ranges is None else tuple(ranges), hue, css)
        return self._add(name, space, replace=replace)

    def _name_of(self, item: object) -> str:
        if isinstance(item, ColorSpaceDefinition):
            return item.name
        raise TypeError("color spaces register as svg.registry.color_space(name, to_xyz=, from_xyz=, channels=)")

    def _add(self, name: str, item: ColorSpaceDefinition, *, replace: bool = False) -> ColorSpaceDefinition:
        """Store the :class:`ColorSpaceDefinition` *item* as *name* and make every ``space=`` take it."""
        if not isinstance(item, ColorSpaceDefinition):
            raise TypeError(f"a color space is a svg.types.ColorSpaceDefinition, not {type(item).__name__}")
        key = name.replace("_", "-").lower()
        self._builtins()
        if key in self.builtins or key in COLOR_SPACE_NAMES:
            raise ValueError(f"color space {key!r} is built in and cannot be replaced")
        _check(key, item)
        if item.name != key:
            item = dataclasses.replace(item, name=key)
        stored = super()._add(key, item, replace=replace)
        from ._spaces import install

        install(key, stored)
        return stored

    def unregister(self, name: str) -> ColorSpaceDefinition:
        key = name.replace("_", "-").lower()
        removed = super().unregister(key)
        from ._spaces import uninstall

        uninstall(key)
        return removed

    def restore(self, state: dict[str, ColorSpaceDefinition]) -> None:
        from ._spaces import install, uninstall

        for name in self.user:
            uninstall(name)
        super().restore(state)
        for name, space in self.user.items():
            install(name, space)


def profile_space(name: str, profile: Any, channels: Sequence[str] | None = None,
                  ranges: Sequence[Range] | None = None, hue: int | None = None,
                  css: str = CSS_FALLBACK_SPACE) -> ColorSpaceDefinition:
    """The :class:`ColorSpaceDefinition` of the values of a 3-channel ICC *profile*, converted by LittleCMS.

    Examples
    --------
    >>> from lcms2 import Profile
    >>> from svgwriter.model.color._registry import profile_space
    >>> space = profile_space("srgb-icc", Profile.srgb())
    >>> space.channels, space.ranges
    (('r', 'g', 'b'), ((0.0, 1.0), (0.0, 1.0), (0.0, 1.0)))
    >>> space.to_xyz([1.0, 1.0, 1.0]).round(3).tolist()
    [0.95, 1.0, 1.089]
    """
    from lcms2 import spaces

    from ..._internal._color._icc import channel_names, normalized_domain
    from ..._internal._color._transforms import apply

    if isinstance(profile, str) and PROFILES.find(profile) is not None:
        loaded = PROFILES.get(profile)
    else:
        loaded = _read(profile)
    names = channel_names(loaded)
    if len(names) != COLOR_CHANNELS:
        kind = str(getattr(loaded.color_space, "value", loaded.color_space)).strip()
        raise ValueError(f"profile {str(loaded.description or kind)!r} has {count(len(names), 'channel')} ({kind}); only "
                         f"{COLOR_CHANNELS}-channel profiles become color spaces. Register it with "
                         "svg.registry.profile and use profile= instead")
    xyz = spaces.xyz_d65

    def to_xyz(values: Any) -> np.ndarray:
        return apply(loaded, xyz, np.asarray(values, dtype=float), intent=PROFILE_SPACE_INTENT)

    def from_xyz(values: Any) -> np.ndarray:
        return apply(xyz, loaded, np.asarray(values, dtype=float), intent=PROFILE_SPACE_INTENT)

    domain = tuple((float(low), float(high)) for low, high in normalized_domain(loaded))
    return ColorSpaceDefinition(name, to_xyz, from_xyz, tuple(channels or names), tuple(ranges) if ranges is not None else domain,
                 hue, css)


def _check(name: str, space: ColorSpaceDefinition) -> None:
    if len(space.channels) != COLOR_CHANNELS:
        raise ValueError(f"color space {name!r} needs {COLOR_CHANNELS} channel names, got {len(space.channels)}")
    if space.ranges is not None and len(space.ranges) != COLOR_CHANNELS:
        raise ValueError(f"color space {name!r} needs one range per channel, got {len(space.ranges)}")
    if space.hue is not None and space.hue not in range(COLOR_CHANNELS):
        raise ValueError(f"hue= is a channel index 0..{COLOR_CHANNELS - 1}, got {space.hue!r}")
    if space.css.replace("_", "-") not in COLOR_SPACE_NAMES:
        raise ValueError(f"css={space.css!r} is not a CSS color space; expected one of {sorted(COLOR_SPACE_NAMES)}")
    if not (callable(space.to_xyz) and callable(space.from_xyz)):
        raise TypeError("to_xyz and from_xyz must be functions of a (..., 3) array")


def _css_entry(name: str) -> ColorSpaceDefinition:
    from ._space_arrays import convert_array
    from ._space_info import SPACE_INFO

    info = SPACE_INFO[name]
    return ColorSpaceDefinition(name, lambda values: convert_array(values, name, WHITE_POINT_ROOT),
                 lambda values: convert_array(values, WHITE_POINT_ROOT, name),
                 tuple(names[0] for names in info.names), info.ranges, info.hue, name)


def _cmyk_entry() -> ColorSpaceDefinition:
    from ._device import convert_channels
    from ._space import CMYK, css_space

    xyz = css_space(WHITE_POINT_ROOT)
    return ColorSpaceDefinition("cmyk", lambda values: convert_channels(np.asarray(values, dtype=float), CMYK, xyz),
                 lambda values: convert_channels(np.asarray(values, dtype=float), xyz, CMYK),
                 CMYK_CHANNELS, ((0.0, 1.0),) * len(CMYK_CHANNELS), None, CSS_FALLBACK_SPACE)


def _space_builtins() -> None:
    for name in dict.fromkeys(COLOR_SPACE_NAMES.values()):
        SPACES._add_builtin(name, _css_entry(name))
    SPACES._add_builtin("cmyk", _cmyk_entry())


SPACES = SpaceRegistry("color space", _space_builtins, group="svgwriter.color_space", adds="svg.registry.color_space")
"""Every color space by name (``svg.registry.color_space``; browsed as ``svg.colors.spaces``)."""


ProfileSource = Any
"""What a profile registers from: its bytes, a path to the file, or an ``lcms2.Profile``."""


class _Lazy:
    """A registered profile, read and parsed the first time it is used."""

    __slots__ = ("load_profile", "loaded", "source")

    def __init__(self, source: ProfileSource, load: Callable[[], Any] | None = None) -> None:
        self.source = source
        self.load_profile = load
        self.loaded: Any = None

    def load(self) -> Any:
        if self.loaded is None:
            self.loaded = self.load_profile() if self.load_profile is not None else _read(self.source)
        return self.loaded


def _read(source: ProfileSource) -> Any:
    from ..._internal._color._icc import load_profile

    if isinstance(source, (bytes, bytearray, memoryview)):
        data = bytes(source)
    elif isinstance(source, (str, PathLike)) and Path(source).suffix.lower() == CUBE_SUFFIX:
        from lcms2 import Profile

        return Profile.from_cube(Path(source))
    elif isinstance(source, (str, PathLike)):
        data = Path(source).read_bytes()
    else:
        return source
    loaded = load_profile(data)
    if loaded is None:
        raise ValueError(f"{source if isinstance(source, (str, PathLike)) else 'the bytes'} is not a readable ICC profile")
    return loaded


class ProfileRegistry(Registry[Any]):
    """ICC profiles by name: ``"srgb"``, ``"display-p3"`` and ``"coated-cmyk"`` built in, and your own.

    Register a profile with a call, ``svg.registry.profile(name, profile, replace=False)``, where *profile* is a path, the profile bytes or an
    ``lcms2.Profile``; a file is read the first time the name is used. A ``.cube`` 3D LUT registers as a look
    for ``image.grade(name)``. The name then works everywhere a
    profile is taken: ``Color(values, profile=name)``, ``color.to(profile=name)``, ``doc.save(..., icc=name)``
    (PNG, JPEG, TIFF and the PDF/X output intent) and ``doc.proof(name)``. :meth:`get` answers with the loaded
    ``lcms2.Profile``; ``svg.colors.profiles`` browses them. Packages add profiles through the ``svgwriter.profile`` entry-point group, whose object
    is a path, bytes or profile.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from lcms2 import Profile, spaces
    >>> _ = svg.registry.profile("press", Profile.from_space(spaces.cmyk).to_bytes())
    >>> ink = svg.Color("red").to(profile="press")
    >>> ink.space.channels
    ('c', 'm', 'y', 'k')
    >>> svg.colors.profiles.list()[:3]
    ['srgb', 'display-p3', 'coated-cmyk']
    >>> _ = svg.registry.profile.unregister("press")
    """

    def __call__(self, name: str, profile: ProfileSource, *, replace: bool = False) -> Any:  # type: ignore[override]
        """Register *profile* as *name* and return it.

        Parameters
        ----------
        name : str
            The name every ``profile=`` and ``icc=`` takes.
        profile : str, os.PathLike, bytes or lcms2.Profile
            A path to the profile (read on first use), its bytes or a loaded profile.
        replace : bool, optional
            Replace a profile registered under the name, a built-in one included. Defaults to False.

        Returns
        -------
        object
            *profile*, as given.

        Raises
        ------
        FileNotFoundError
            If *profile* is a path to no file.
        ValueError
            If the name is taken and *replace* is False.
        """
        return self._add(name, profile, replace=replace)

    def _add(self, name: str, item: ProfileSource, *, replace: bool = False) -> Any:
        """Store the profile *item* (path, bytes or ``lcms2.Profile``) as *name*; a file is read on first use."""
        if isinstance(item, (str, PathLike)) and not Path(item).is_file():
            raise FileNotFoundError(f"no ICC profile file at {str(item)!r}")
        entry = item if isinstance(item, _Lazy) else _Lazy(bytes(item) if isinstance(item, (bytearray, memoryview)) else item)
        super()._add(name, entry, replace=replace)
        _forget()
        return item

    def _name_of(self, item: object) -> str:
        raise TypeError("profiles register with a name: svg.registry.profile(name, profile)")

    def find(self, name: str, *, plugins: bool = True) -> Any:
        entry = super().find(name, plugins=plugins)
        return entry.load() if isinstance(entry, _Lazy) else entry

    def unregister(self, name: str) -> Any:
        removed = super().unregister(name)
        _forget()
        return removed.load() if isinstance(removed, _Lazy) else removed

    def restore(self, state: dict[str, Any]) -> None:
        super().restore(state)
        _forget()


def _forget() -> None:
    """Drop resolved ``icc=`` options, since a name may now mean another profile."""
    from ..._internal._color._icc_output import output_profile

    output_profile.cache_clear()


def _builtin_profile(name: str) -> Callable[[], Any]:
    def load() -> Any:
        from lcms2 import Profile

        if name == "coated-cmyk":
            from ..._internal._color._icc import coated_cmyk

            return coated_cmyk()
        return Profile.srgb() if name == "srgb" else Profile.get(BUILTIN_PROFILES[name])

    return load


def _profile_builtins() -> None:
    for name in (*BUILTIN_PROFILES, "coated-cmyk"):
        PROFILES._add_builtin(name, _Lazy(None, _builtin_profile(name)))


PROFILES = ProfileRegistry("profile", _profile_builtins, group="svgwriter.profile", adds="svg.registry.profile")
"""Every ICC profile by name (``svg.registry.profile``; browsed as ``svg.colors.profiles``)."""
