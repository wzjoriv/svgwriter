"""
What each color space's channels are: names, nominal ranges and which one is a hue; the one table behind channel
lookup by name, ``clamp``, hue wrapping and hue interpolation.

Channel names, hue channels and RGB ranges come from ``lcms2`` (read on first use of a space, then kept); this
module adds only what lcms2 does not know: long spellings such as ``"lightness"``, clip bounds of the open spaces,
and the spaces lcms2 lacks (``lab``, ``hsl``).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Final

from ._space import ColorSpace
from ._spaces import REGISTERED, color_space

__all__ = ["SPACE_INFO", "SpaceInfo", "forget", "space_channel", "space_channel_names", "space_info"]

Range = tuple[float | None, float | None]


@dataclass(frozen=True)
class SpaceInfo:
    """One color space: its channel names (short name first, then accepted long names), ranges and hue channel.

    A channel range is ``(low, high)`` with None for an open end; the hue channel has no range and wraps at 360.
    """

    name: str
    names: tuple[tuple[str, ...], ...]
    ranges: tuple[Range, ...]
    hue: int | None = None

    def channel(self, name: str) -> int:
        """The index of the channel called *name* (any case); KeyError listing the names otherwise."""
        key = name.lower()
        for index, names in enumerate(self.names):
            if key in names:
                return index
        known = ", ".join(names[0] + (f" ({'/'.join(names[1:])})" if len(names) > 1 else "") for names in self.names)
        raise KeyError(f"{self.name} has no channel {name!r}; it has {known} (and 'alpha')")


_UNIT: Final[Range] = (0.0, 1.0)
_OPEN: Final[Range] = (None, None)
_POSITIVE: Final[Range] = (0.0, None)
_HUE: Final[Range] = (None, None)
_NO_EXTRA: Final = ((), (), ())
_RGB_EXTRA: Final = (("red",), ("green",), ("blue",))
_LIGHTNESS: Final = (("lightness",), (), ())
_POLAR_EXTRA: Final = (("lightness",), ("chroma",), ("hue",))
_RGB_SPACES: Final = ("srgb", "srgb-linear", "display-p3", "display-p3-linear", "a98-rgb", "a98-rgb-linear",
                      "rec2020", "rec2020-linear")
_LCMS2_NAME: Final = {"a98-rgb-linear": "a98-rgb", "rec2020-linear": "rec2020"}
"""svgwriter spaces lcms2 has only under their non-linear name; the channels are the same."""


@dataclass(frozen=True)
class _Row:
    """What svgwriter alone knows of a space: extra spellings per channel, clip bounds (None: lcms2's domain) and,
    for a space lcms2 lacks, the short names and hue index."""

    extra: tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]
    ranges: tuple[Range, Range, Range] | None = None
    lcms2: bool = True
    short: tuple[str, str, str] = ("", "", "")
    hue: int | None = None


_ROWS: Final[dict[str, _Row]] = {
    **{name: _Row(_RGB_EXTRA) for name in _RGB_SPACES},
    "lab": _Row(_LIGHTNESS, ((0.0, 100.0), _OPEN, _OPEN), lcms2=False, short=("l", "a", "b")),
    "oklab": _Row(_LIGHTNESS, (_UNIT, _OPEN, _OPEN)),
    "lch": _Row(_POLAR_EXTRA, ((0.0, 100.0), _POSITIVE, _HUE)),
    "oklch": _Row(_POLAR_EXTRA, (_UNIT, _POSITIVE, _HUE)),
    "hsl": _Row((("hue",), ("saturation",), ("lightness",)), (_HUE, _UNIT, _UNIT), lcms2=False, short=("h", "s", "l"),
                hue=0),
    "hwb": _Row((("hue",), ("whiteness",), ("blackness",)), (_HUE, _UNIT, _UNIT)),
    "xyz-d65": _Row(_NO_EXTRA, (_POSITIVE, _POSITIVE, _POSITIVE)),
    "xyz-d50": _Row(_NO_EXTRA, (_POSITIVE, _POSITIVE, _POSITIVE)),
}


def _build(name: str) -> SpaceInfo:
    row = _ROWS[name]
    if not row.lcms2:
        short, hue, ranges = row.short, row.hue, row.ranges
    else:
        try:
            from lcms2 import spaces
        except ImportError as error:
            from ..._internal._platform import missing

            raise missing("lcms2", f"the {name} color space") from error

        from ..._internal._color._icc import channel_names, normalized_domain

        space = spaces.get(_LCMS2_NAME.get(name, name))
        short = channel_names(space)
        circular = sorted(space.circular_device_channels)
        hue = circular[0] if circular else None
        ranges = row.ranges or tuple((low, high) for low, high in normalized_domain(space))
    names = tuple((first, *(spelling for spelling in extra if spelling != first))
                  for first, extra in zip(short, row.extra, strict=True))
    return SpaceInfo(name, names, ranges, hue)  # type: ignore[arg-type]


def _device(space: ColorSpace) -> SpaceInfo:
    """Device values: one ``0..1`` channel per ink or device channel, named as the profile spells it."""
    names = tuple((channel.lower(),) for channel in space.channels)
    return SpaceInfo(str(space), names, ((0.0, 1.0),) * len(names))


def _registered(name: str) -> SpaceInfo:
    """A space registered in ``svg.registry.color_space``: its own channel names, ranges and hue."""
    space = REGISTERED[name]
    ranges = space.ranges or ((None, None),) * len(space.channels)
    return SpaceInfo(name, tuple((channel,) for channel in space.channels), ranges, space.hue)


class _Table(Mapping[str, SpaceInfo]):
    """The spaces by canonical name; each :class:`SpaceInfo` is built from lcms2 on first lookup and kept."""

    def __init__(self) -> None:
        self._built: dict[str, SpaceInfo] = {}

    def __getitem__(self, name: str) -> SpaceInfo:
        try:
            return self._built[name]
        except KeyError:
            if isinstance(name, ColorSpace) and name.device:
                return self._built.setdefault(name, _device(name))
            if name in REGISTERED:
                return self._built.setdefault(name, _registered(name))
            if name not in _ROWS:
                raise
            return self._built.setdefault(name, _build(name))

    def __iter__(self) -> Iterator[str]:
        return iter([*_ROWS, *REGISTERED])

    def __len__(self) -> int:
        return len(_ROWS) + len(REGISTERED)


SPACE_INFO: Final[Mapping[str, SpaceInfo]] = _Table()
"""Every color space by canonical name."""


def forget(name: str) -> None:
    """Drop the kept :class:`SpaceInfo` of *name* (a registered space that was replaced or removed)."""
    SPACE_INFO._built.pop(name, None)  # type: ignore[attr-defined]


def space_info(space: str) -> SpaceInfo:
    """The :class:`SpaceInfo` of a CSS color space name (``-`` or ``_``); ValueError if unknown."""
    return SPACE_INFO[color_space(space)]


def space_channel_names(space: str) -> tuple[str, ...]:
    """The short channel names of a CSS color space, e.g. ``("l", "c", "h")`` for ``"oklch"``."""
    return tuple(names[0] for names in space_info(space).names)


def space_channel(space: str, name: str) -> int:
    """The index of the channel called *name* (any case, short or long) in a CSS color space; KeyError otherwise."""
    return space_info(space).channel(name)
