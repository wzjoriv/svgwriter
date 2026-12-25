"""
The layout icons: windows and their buttons, and the ways a screen is split into panels.
"""

from __future__ import annotations

from ...model.elements import Element, Rect
from ._draw import group, outline, shape, solid
from ._geometry import box, path_data
from ._registry import ICONS

__all__: list[str] = []

FRAME = box(3, 4, 18, 16, 2.5)
"""The outline of a window."""


def _window(divider: str, filled: bool) -> dict[str, Element]:
    """A window split by the lines *divider*, carved out of the solid window when *filled*."""
    if filled:
        return {"window": solid(FRAME, divider)}
    return {"window": outline(FRAME), "divider": outline(divider)}


@ICONS.register(name="layout.window")
def window(*, filled: bool = False) -> dict[str, Element]:
    """A window with a title bar."""
    return _window("M3 9H21", filled)


@ICONS.register(name="layout.sidebar")
def sidebar(*, filled: bool = False) -> dict[str, Element]:
    """A window with a narrow panel down its left side."""
    return _window("M9 4V20", filled)


@ICONS.register(name="layout.columns")
def columns(*, filled: bool = False) -> dict[str, Element]:
    """A window split into two columns."""
    return _window("M12 4V20", filled)


@ICONS.register(name="layout.rows")
def rows(*, filled: bool = False) -> dict[str, Element]:
    """A window split into two rows."""
    return _window("M3 12H21", filled)


@ICONS.register(name="layout.picture_in_picture")
def picture_in_picture(*, filled: bool = False) -> dict[str, Element]:
    """A window with a smaller one inset at its lower right."""
    return {"window": outline(FRAME), "inset": shape(box(12, 12, 5.5, 4.5, 1), filled)}


@ICONS.register(name="layout.tiles")
def tiles(*, filled: bool = False) -> dict[str, Element]:
    """Four equal squares: a grid of tiles."""
    return {"tiles": group(*(shape(box(x, y, 7, 7, 1.5), filled) for y in (3.5, 13.5) for x in (3.5, 13.5)))}


@ICONS.register(name="layout.dashboard")
def dashboard(*, filled: bool = False) -> dict[str, Element]:
    """Four panels of different heights."""
    panels = [box(3.5, 3.5, 7, 9, 1.5), box(13.5, 3.5, 7, 5, 1.5), box(13.5, 11.5, 7, 9, 1.5), box(3.5, 15.5, 7, 5, 1.5)]
    return {"panels": group(*(shape(panel, filled) for panel in panels))}


@ICONS.register(name="layout.layers")
def layers(*, filled: bool = False) -> dict[str, Element]:
    """Three sheets stacked one above another."""
    return {"top": shape("M12 3.5L21 8L12 12.5L3 8Z", filled), "below": outline("M3 12L12 16.5L21 12M3 16L12 20.5L21 16")}


@ICONS.register(name="layout.maximize")
def maximize() -> dict[str, Element]:
    """A square outline, the button that makes a window fill the screen."""
    return {"square": Rect(5, 5, 14, 14, rx=1.5)}


@ICONS.register(name="layout.minimize")
def minimize() -> dict[str, Element]:
    """A line at the bottom, the button that tucks a window away."""
    return {"line": outline("M5 18H19")}


@ICONS.register(name="layout.restore")
def restore() -> dict[str, Element]:
    """Two overlapping squares, the button that gives a window back its size."""
    return {"back": outline("M9 5H17.5a1.5 1.5 0 0 1 1.5 1.5V15"), "front": outline(path_data(box(5, 9, 10, 10, 1.5), closed=True))}
