"""
Constants for ``svgwriter.library.mockups``: the measures of the device and window mockups.
"""

from __future__ import annotations

from typing import Final

__all__ = [
    "CHROMES",
    "EDITOR_ACTIVITY",
    "EDITOR_BAR",
    "EDITOR_FILES",
    "EDITOR_MINIMUM",
    "EDITOR_STATUS",
    "EDITOR_TAB",
    "LAPTOP_BASE",
    "LAPTOP_BEZEL",
    "TABLET_BEZEL",
    "TABLET_HOME",
    "TABLET_LENS",
    "TABLET_RADIUS",
    "TERMINAL",
    "TERMINAL_MINIMUM",
    "WINDOW_BUTTONS",
    "WINDOW_MINIMUM",
    "WINDOW_RADIUS",
    "WINDOW_TEXT",
    "WINDOW_TITLE",
    "BROWSER_FIELD",
    "BROWSER_ICON",
    "BROWSER_RADIUS",
    "BROWSER_TAB",
    "BROWSER_TABS",
    "BROWSER_STROKE",
    "BROWSER_TEXT",
    "BROWSER_TOOLBAR",
    "CHARACTER_WIDTH",
    "CONTENT",
    "CREASE",
    "ELLIPSIS",
    "FITS",
    "ICON_GRID",
    "LENS",
    "PART",
    "PHONE_BEZEL",
    "PHONE_BUTTONS",
    "PHONE_HINGE",
    "PHONE_HOME",
    "PHONE_ISLAND",
    "PHONE_NOTCH",
    "PHONE_PUNCH_HOLE",
    "PHONE_RADIUS",
    "PHONE_RIM",
    "PHONE_SCREENS",
    "PHONE_SHAPES",
    "PHONE_STATUS",
    "PHONE_TIME",
    "SECURE",
    "SCREEN",
]

PART: Final = "_mockup_part"
"""Instance field naming the part of a mockup an element is (``"bezel"``, :data:`SCREEN`, :data:`CONTENT`, ...)."""
SCREEN: Final = "screen"
"""The part name of a mockup's screen."""
CONTENT: Final = "_content"
"""The mark of the group holding a mockup's fitted content (not a part: the content is :attr:`Mockup.content`)."""
FITS: Final = ("contain", "cover", "fill", "none")
"""How content is scaled to a screen: whole inside it, covering it, stretched, or kept at its size at the top left."""

PHONE_BEZEL: Final = 14.0
"""Width of the band around a phone's screen: the metal rim and the black front glass."""
PHONE_RIM: Final = 3.5
"""Width of the metal rim at the outside of the bezel."""
PHONE_RADIUS: Final = {"island": 0.13, "notch": 0.13, "punch_hole": 0.11, "foldable": 0.05, "flip": 0.11, None: 0.13}
"""A phone screen's corner radius as a fraction of its shorter side by shape, when ``corner_radius`` is not given."""
PHONE_SHAPES: Final = ("island", "notch", "punch_hole", "foldable", "flip")
"""The phone shapes: a camera pill, a notch cut into the top, a camera hole, an unfolded foldable, an open flip phone."""
PHONE_SCREENS: Final = {"foldable": (680.0, 760.0), "flip": (360.0, 860.0)}
"""The screen of the phone shapes not sized like ``svg.sizes.phone`` (360 by 760), when ``size`` is not given."""
PHONE_BUTTONS: Final = (("left", 0.16, 0.035), ("left", 0.23, 0.075), ("left", 0.325, 0.075), ("right", 0.27, 0.11))
"""The side buttons: the side, where each starts and how long it is, as fractions of the screen height."""
PHONE_ISLAND: Final = {"width": 0.28, "height": 30.0, "top": 10.0, "lens": 5.5}
"""The camera pill at the top of the screen: its width as a fraction of the screen's, height, distance from the
top and lens radius."""
PHONE_NOTCH: Final = {"width": 0.46, "height": 30.0, "radius": 16.0, "flare": 6.0, "lens": 5.0, "speaker": 0.22,
                       "middle": 16.0}
"""The notch cut into the top of the screen: its width as a fraction of the screen's, height, bottom corner radius,
the curve where it meets the top edge, the lens radius, the speaker's width as a fraction of the notch's and the
status bar's middle below the top."""
PHONE_PUNCH_HOLE: Final = {"radius": 6.5, "top": 10.5, "lens": 0.45}
"""The camera hole: its radius, its distance from the top of the screen and the inner lens as a fraction of it."""
PHONE_HINGE: Final = {"length": 0.06}
"""The hinge marks on a flip phone's sides at mid height, as a fraction of the screen height."""
CREASE: Final = {"width": 1.5, "opacity": 0.55}
"""The fold line across a foldable or flip phone's screen: its width and opacity."""
PHONE_STATUS: Final = {"height": 52.0, "notch": 44.0, "flat": 34.0, "font_size": 15.0, "icon": 18.0, "battery": 26.0, "gap": 4.0,
                       "inset": 24.0, "stroke": 1.6}
"""The status bar: its height beside a camera pill, beside a notch and flat, the clock's font size, the size of the signal
and network icons and of the battery, the room between them, the inset from the screen's sides and the icons' line width."""
PHONE_TIME: Final = "9:41"
"""The time a status bar shows unless given another."""
PHONE_HOME: Final = {"width": 0.36, "height": 5.0, "bottom": 9.0}
"""The home indicator: its width as a fraction of the screen's, its height and its gap above the bottom."""
LENS: Final = ("#1c2230", "#34486b")
"""The camera lens's outer and inner colors."""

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

WINDOW_RADIUS: Final = 10.0
"""Corner radius of a window, an editor and a terminal, when ``corner_radius`` is not given."""
WINDOW_TITLE: Final = 38.0
"""Height of a window's title bar."""
WINDOW_TEXT: Final = 13.0
"""Font size of a window's title, its tabs, side bar and status bar."""
CHROMES: Final = ("mac", "windows", "plain")
"""The styles of a window's buttons: three round ones at the left, three glyphs at the right, or none."""
WINDOW_BUTTONS: Final = {"radius": 6.0, "start": 20.0, "step": 20.0, "width": 46.0, "icon": 12.0, "stroke": 1.25}
"""The window buttons: the round ones' radius, the first one's center and the step between them; the glyph
buttons' width and icon size and the glyphs' line width."""
WINDOW_MINIMUM: Final = (640.0, 400.0)
"""The content area of an empty window."""

EDITOR_BAR: Final = 36.0
"""Height of an editor's strip of file tabs."""
EDITOR_TAB: Final = {"width": 168.0, "padding": 14.0, "close": 10.0, "accent": 2.0}
"""An editor's file tabs: the widest width, the text's inset, the close icon's size and the active tab's line."""
EDITOR_ACTIVITY: Final = {"width": 48.0, "icon": 22.0, "step": 44.0, "marker": 2.0}
"""An editor's activity bar: its width, its icons' size and spacing, and the marker by the current one."""
EDITOR_FILES: Final = {"width": 208.0, "header": 34.0, "row": 24.0, "indent": 12.0, "icon": 14.0, "inset": 14.0}
"""An editor's file list: its width, header height, row height, indent per level, icon size and inset."""
EDITOR_STATUS: Final = {"height": 24.0, "font_size": 11.5, "gap": 20.0, "inset": 12.0}
"""An editor's status bar: its height, font size, the room between items and the inset from the sides."""
EDITOR_MINIMUM: Final = (480.0, 200.0)
"""The least code area of an editor sized to its content."""
TERMINAL: Final = {"padding": 14.0, "line_height": 1.45, "cursor_width": 0.6, "cursor_height": 1.2}
"""A terminal's session: the space around it in user units, then the distance between baselines and the
block cursor's width and height as multiples of the font size."""
TERMINAL_MINIMUM: Final = (480.0, 140.0)
"""The least screen of a terminal sized to its content."""

TABLET_BEZEL: Final = 22.0
"""Width of the band around a tablet's screen."""
TABLET_HOME: Final = 0.2
"""Width of a tablet's home indicator as a fraction of its screen's."""
TABLET_LENS: Final = 3.5
"""Radius of the camera lens in a tablet's bezel."""
TABLET_RADIUS: Final = 0.03
"""A tablet screen's corner radius as a fraction of its shorter side, when ``corner_radius`` is not given."""
LAPTOP_BEZEL: Final = {"side": 16.0, "top": 22.0, "bottom": 22.0, "rim": 3.0, "radius": 16.0, "lens": 3.0}
"""A laptop's lid: the bezel at the sides, top and bottom, the outer rim, the lid's corner radius and the
camera lens's radius."""
LAPTOP_BASE: Final = {"overhang": 0.06, "height": 16.0, "radius": 10.0, "notch": 0.14, "depth": 5.0}
"""A laptop's base: how far it reaches past the lid on each side (a fraction of the lid's width), its height
and bottom corner radius, and the width (a fraction of the lid's) and depth of the notch at its front."""
