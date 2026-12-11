"""
What each colour space's channels are: names, nominal ranges and which one is a hue; the one table behind channel
lookup by name, ``clip``, hue wrapping and hue interpolation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from ._spaces import color_space

__all__ = ["SPACE_INFO", "SpaceInfo", "space_info"]

Range = tuple[float | None, float | None]


@dataclass(frozen=True)
class SpaceInfo:
    """One colour space: its channel names (short name first, then accepted long names), ranges and hue channel.

    A channel range is ``(low, high)`` with None for an open end; the hue channel has no range and wraps at 360.
    """

    name: str
    names: tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]
    ranges: tuple[Range, Range, Range]
    hue: int | None = None

    def channel(self, name: str) -> int:
        """The index of the channel called *name* (any case); KeyError listing the names otherwise."""
        key = name.lower()
        for index, names in enumerate(self.names):
            if key in names:
                return index
        known = sorted(spelling for names in self.names for spelling in names)
        raise KeyError(f"{self.name} has no channel {name!r}; it has {known} (and 'alpha')")


_UNIT: Final[Range] = (0.0, 1.0)
_OPEN: Final[Range] = (None, None)
_POSITIVE: Final[Range] = (0.0, None)
_HUE: Final[Range] = (None, None)
_RGB: Final = (("r", "red"), ("g", "green"), ("b", "blue"))
_OPPONENT: Final = (("l", "lightness"), ("a",), ("b",))
_POLAR: Final = (("l", "lightness"), ("c", "chroma"), ("h", "hue"))
_XYZ: Final = (("x",), ("y",), ("z",))
_RGB_SPACES: Final = ("srgb", "srgb-linear", "display-p3", "display-p3-linear", "a98-rgb", "a98-rgb-linear",
                      "rec2020", "rec2020-linear")

SPACE_INFO: Final[dict[str, SpaceInfo]] = {
    **{name: SpaceInfo(name, _RGB, (_UNIT, _UNIT, _UNIT)) for name in _RGB_SPACES},
    "lab": SpaceInfo("lab", _OPPONENT, ((0.0, 100.0), _OPEN, _OPEN)),
    "oklab": SpaceInfo("oklab", _OPPONENT, (_UNIT, _OPEN, _OPEN)),
    "lch": SpaceInfo("lch", _POLAR, ((0.0, 100.0), _POSITIVE, _HUE), hue=2),
    "oklch": SpaceInfo("oklch", _POLAR, (_UNIT, _POSITIVE, _HUE), hue=2),
    "hsl": SpaceInfo("hsl", (("h", "hue"), ("s", "saturation"), ("l", "lightness")), (_HUE, _UNIT, _UNIT), hue=0),
    "hwb": SpaceInfo("hwb", (("h", "hue"), ("w", "whiteness"), ("b", "blackness")), (_HUE, _UNIT, _UNIT), hue=0),
    "xyz-d65": SpaceInfo("xyz-d65", _XYZ, (_POSITIVE, _POSITIVE, _POSITIVE)),
    "xyz-d50": SpaceInfo("xyz-d50", _XYZ, (_POSITIVE, _POSITIVE, _POSITIVE)),
}
"""Every colour space by canonical name."""


def space_info(space: str) -> SpaceInfo:
    """The :class:`SpaceInfo` of a CSS colour space name (``-`` or ``_``); ValueError if unknown."""
    return SPACE_INFO[color_space(space)]
