"""
Constants for ``svgwriter.library.frames``: the measures of the phone and browser frames.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "BROWSER_FIELD",
    "BROWSER_ICON",
    "BROWSER_RADIUS",
    "BROWSER_SIZE",
    "BROWSER_TAB",
    "BROWSER_TABS",
    "BROWSER_STROKE",
    "BROWSER_TEXT",
    "BROWSER_TOOLBAR",
    "CHARACTER_WIDTH",
    "CONTENT",
    "ELLIPSIS",
    "ICON_GRID",
    "LENS",
    "PART",
    "PHONE_BEZEL",
    "PHONE_BUTTONS",
    "PHONE_HOME",
    "PHONE_ISLAND",
    "PHONE_RADIUS",
    "PHONE_RIM",
    "PHONE_SCREEN",
    "PHONE_STATUS",
    "PHONE_TIME",
    "SECURE",
    "SCREEN",
]

PART: Final = "_frame_part"
"""Instance field naming the part of a frame an element is (:data:`SCREEN` or :data:`CONTENT`)."""
SCREEN: Final = "screen"
"""The part name of a frame's screen."""
CONTENT: Final = "content"
"""The part name of the group holding a frame's fitted content."""

PHONE_SCREEN: Final = (360.0, 760.0)
"""Width and height of a phone's screen."""
PHONE_BEZEL: Final = 14.0
"""Width of the band around a phone's screen: the metal rim and the black front glass."""
PHONE_RIM: Final = 3.5
"""Width of the metal rim at the outside of the bezel."""
PHONE_RADIUS: Final = 0.13
"""A phone screen's corner radius as a fraction of its shorter side, when ``radius`` is not given."""
PHONE_BUTTONS: Final = (("left", 0.16, 0.035), ("left", 0.23, 0.075), ("left", 0.325, 0.075), ("right", 0.27, 0.11))
"""The side buttons: the side, where each starts and how long it is, as fractions of the screen height."""
PHONE_ISLAND: Final = {"width": 0.28, "height": 30.0, "top": 10.0, "lens": 5.5}
"""The camera pill at the top of the screen: its width as a fraction of the screen's, height, distance from the
top and lens radius."""
PHONE_STATUS: Final = {"height": 52.0, "flat": 34.0, "font_size": 15.0, "icon": 18.0, "battery": 26.0, "gap": 4.0,
                       "inset": 24.0, "stroke": 1.6}
"""The status bar: its height with and without the camera pill, the clock's font size, the size of the signal
and network icons and of the battery, the room between them, the inset from the screen's sides and the icons' line width."""
PHONE_TIME: Final = "9:41"
"""The time a status bar shows unless given another."""
PHONE_HOME: Final = {"width": 0.36, "height": 5.0, "bottom": 9.0}
"""The home indicator: its width as a fraction of the screen's, its height and its gap above the bottom."""
LENS: Final = ("#1c2230", "#34486b")
"""The camera lens's outer and inner colors."""

BROWSER_SIZE: Final = (1280.0, 800.0)
"""Width and height of a browser's page area."""
BROWSER_RADIUS: Final = 12.0
"""Corner radius of a browser window."""
BROWSER_TABS: Final = 42.0
"""Height of the strip of tabs."""
BROWSER_TOOLBAR: Final = 52.0
"""Height of the toolbar with the navigation buttons and the address field."""
BROWSER_TAB: Final = {"top": 8.0, "radius": 9.0, "width": 236.0, "start": 84.0, "padding": 14.0, "close": 12.0}
"""The tabs: their top, corner radius, widest width, where the first starts, the text's inset and the close
icon's size."""
BROWSER_FIELD: Final = {"height": 34.0, "start": 112.0, "end": 52.0, "lock": 14.0}
"""The address field: its height, its distance from the toolbar's left and right ends and the lock's size."""
BROWSER_ICON: Final = 18.0
"""Size of the toolbar's icons."""
BROWSER_STROKE: Final = 1.5
"""Line width of the toolbar's icons."""
BROWSER_TEXT: Final = 13.0
"""Font size of the tab titles and the address."""
ICON_GRID: Final = 24.0
"""The grid icons are drawn on (``svg.icon``): a line width in user units is this times the width over the size."""
CHARACTER_WIDTH: Final = 0.56
"""Average width of a character in ems, used to shorten tab titles that do not fit."""
ELLIPSIS: Final = "\u2026"
"""The mark ending a shortened tab title."""
SECURE: Final = "https://"
"""The scheme an address shows a lock for."""
