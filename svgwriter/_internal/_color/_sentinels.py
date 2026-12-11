"""
Stand-in sRGB colours that carry ink and profile colours through skia's PDF output to be written as device values.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ._icc_constants import ICC_PAINTS, SENTINEL_BARRIERS, SENTINEL_PAINTS, SENTINEL_START, SENTINEL_STEP

if TYPE_CHECKING:
    from ...model.color.color import Color
    from ...model.elements.core import Element

__all__ = ["DeviceTable", "active_table", "device_sentinels", "takes_sentinel"]

_COLOR_SPAN = 1 << 24
_ACTIVE: ContextVar[DeviceTable | None] = ContextVar("device_sentinels", default=None)


@dataclass
class DeviceTable:
    """The stand-in colour of each ink or profile colour on the pages being drawn.

    Stand-ins are 8-bit sRGB values no sRGB colour of those pages uses, so each maps back to one colour.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._color._sentinels import DeviceTable
    >>> table = DeviceTable({0xFF0000})
    >>> ink = svg.Color([0, 0.6, 0.9, 0], space="cmyk")
    >>> table.lookup(table.rgb(ink)) == ink
    True
    """

    used: set[int]
    colors: dict[int, Color] = field(default_factory=dict)
    _ids: dict[tuple[Any, ...], int] = field(default_factory=dict)
    _next: int = SENTINEL_START

    def _sentinel(self, color: Color) -> int:
        key = (color._space, *color._channels.round(9).tolist())
        found = self._ids.get(key)
        if found is None:
            while self._next in self.used or self._next in self.colors:
                self._next = (self._next + SENTINEL_STEP) % _COLOR_SPAN
            found = self._ids[key] = self._next
            self.colors[found] = color
        return found

    def rgb(self, color: Color) -> tuple[float, float, float]:
        """The stand-in for *color*, as 0..1 sRGB values."""
        number = self._sentinel(color)
        return (number >> 16) / 255, ((number >> 8) & 0xFF) / 255, (number & 0xFF) / 255

    def hex(self, color: Color) -> str:
        """The stand-in for *color* as ``#rrggbb``."""
        return f"#{self._sentinel(color):06x}"

    def lookup(self, rgb: Iterable[float]) -> Color | None:
        """The colour a stand-in written as 0..1 values stands for, or None for any other colour."""
        red, green, blue = (min(max(round(float(v) * 255), 0), 255) for v in rgb)
        return self.colors.get((red << 16) | (green << 8) | blue)


def active_table() -> DeviceTable | None:
    """The table of the PDF being drawn, or None outside one."""
    return _ACTIVE.get()


def takes_sentinel(element: Element, name: str) -> bool:
    """Whether paint *name* of *element* is drawn as vector colour skia writes as an operator.

    Colours under a filter or mask are composited as pixels, and a gradient stop stands in only when every stop of
    its gradient is in the same ink or profile space, since skia blends stand-ins as sRGB.
    """
    from ...model.color.color import Color

    if name not in SENTINEL_PAINTS:
        return False
    node: Element | None = element
    while node is not None:
        if node.tag in SENTINEL_BARRIERS or any(key in node.attributes for key in SENTINEL_BARRIERS):
            return False
        node = node.parent
    if name != "stop-color" or element.parent is None:
        return True
    colors = [getattr(stop, "attributes", {}).get("stop-color") for stop in element.parent.children
              if getattr(stop, "tag", "") == "stop"]
    return all(isinstance(color, Color) and color._space is colors[0]._space for color in colors)  # type: ignore[union-attr]


def _used(roots: Iterable[Element]) -> tuple[set[int], bool]:
    from ...model.color.color import Color, as_color

    used: set[int] = set()
    device = False
    for root in roots:
        for element in root.iter():
            for key, value in element.attributes.items():
                if isinstance(value, str) and key in ICC_PAINTS or isinstance(value, Color) and not value.shape:
                    try:
                        color = value if isinstance(value, Color) else as_color(value)
                    except (TypeError, ValueError):
                        continue
                    device = device or color._space.device
                    red, green, blue = color.uint8[:3]
                    used.add((red << 16) | (green << 8) | blue)
    return used, device


@contextmanager
def device_sentinels(roots: Iterable[Element]) -> Iterator[DeviceTable | None]:
    """Make a table active while the pages under *roots* are drawn; None when they have no ink or profile colour.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._color._sentinels import device_sentinels
    >>> doc = svg.Document(4, 4)
    >>> _ = doc.rect(0, 0, 4, 4, fill="red")
    >>> with device_sentinels([doc.root]) as table:
    ...     table is None
    True
    """
    used, device = _used(list(roots))
    table = DeviceTable(used) if device else None
    token = _ACTIVE.set(table)
    try:
        yield table
    finally:
        _ACTIVE.reset(token)
