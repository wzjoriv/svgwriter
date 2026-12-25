"""
Constants for ``vecscript.library.ui``: the tones, the variants and the measures of the interface components.

Measures given in ems are multiples of the component's font size, so ``font_size=`` scales the whole component.
"""

from __future__ import annotations

from typing import Final

from ..._internal._constants import UI_TONES

__all__ = [
    "ALERT",
    "ALERT_ICONS",
    "AVATAR",
    "AVATAR_TONES",
    "BADGE",
    "BREADCRUMBS",
    "BUTTON",
    "BUTTON_VARIANTS",
    "CARD",
    "CHAT_BUBBLE",
    "CHAT_SIDES",
    "CHECKBOX",
    "CHECK_MARK",
    "DIVIDER",
    "KEY",
    "KEY_JOIN",
    "KEY_VALUE",
    "LINE_BOX",
    "PROGRESS_BAR",
    "PROGRESS_RING",
    "RATING",
    "SIZES",
    "SLIDER",
    "STAT",
    "STATUS_TONES",
    "STEPS",
    "TABLE",
    "TABS",
    "TAB_VARIANTS",
    "TEXT_MIDDLE",
    "TIMELINE",
    "TOGGLE",
    "TONES",
    "TREND_TONES",
    "VARIANTS",
]

TONES: Final = tuple(UI_TONES)
"""The tones a component can take, each a palette color (``ui.<tone>`` roles): gray, the primary color, the
secondary color (for information), and the success, warning and error colors."""
VARIANTS: Final = ("soft", "solid", "outline")
"""How a badge is painted: a tinted fill with text in the tone, a full fill with text on it, or an outline."""
BUTTON_VARIANTS: Final = ("solid", "soft", "outline", "ghost")
"""How a button is painted: the badge variants, and ``"ghost"``, text in the tone with no plate."""
TAB_VARIANTS: Final = ("underline", "pills")
"""How the selected tab is marked: a line under it on a rule under every tab, or a tinted pill behind it."""
SIZES: Final = {"badge": "caption", "button": "text", "control": "text", "key": "caption", "table": "text",
                "label": "caption", "text": "text", "title": "subtitle"}
"""The theme font size (``fonts.sizes``) each kind of component text starts from when ``font_size=`` is not given."""
LINE_BOX: Final = 1.2
"""Height of a line of text in ems; a line's middle is half of it below its top."""
CHECK_MARK: Final = ((0.22, 0.53), (0.42, 0.72), (0.78, 0.3))
"""The three points of a check mark, as fractions of the square it fills."""
TEXT_MIDDLE: Final = 0.35
"""How far below a line's middle its baseline sits, in ems: text set at ``middle + 0.35 em`` looks centered."""

BADGE: Final = {"height": 1.8, "padding": 0.65, "icon": 1.15, "gap": 0.35, "stroke": 1.0}
"""A badge, in ems: its height, the space at each end, the icon's size and the room after it, and the outline's
width in user units."""
BUTTON: Final = {"height": 2.5, "padding": 1.15, "icon": 1.25, "gap": 0.5, "radius": 0.45, "stroke": 1.0}
"""A button, in ems: its height, the space at each end, the icon's size and the room after it, the corner
radius, and the outline's width in user units."""
KEY: Final = {"height": 1.9, "padding": 0.5, "radius": 0.3, "edge": 0.14, "gap": 0.3}
"""A keyboard key, in ems: its height (and least width), the space at each side, the corner radius, the depth
of its bottom edge and the room around the ``+`` between keys."""
KEY_JOIN: Final = "+"
"""What separates the keys of a shortcut written as one string (``"Ctrl+K"``)."""
AVATAR: Final = {"size": 40.0, "font": 0.4, "status": 0.15, "ring": 0.05}
"""An avatar: its diameter in user units, then as fractions of it the initials' font size, the status dot's
radius and the ring around the dot."""
AVATAR_TONES: Final = ("primary", "info", "success", "warning", "error")
"""The tones an avatar without a tone picks from, by its name, so one name always gets the same one."""
STATUS_TONES: Final = {"online": "success", "away": "warning", "busy": "error", "offline": "neutral"}
"""The tone of each avatar status."""

PROGRESS_BAR: Final = {"width": 160.0, "height": 8.0, "gap": 8.0}
"""A progress bar: its width and height in user units, and the room before its label."""
PROGRESS_RING: Final = {"size": 48.0, "thickness": 0.12, "font": 0.26}
"""A progress ring: its diameter in user units, and as fractions of it the ring's thickness and the label's font
size."""
RATING: Final = {"size": 16.0, "gap": 0.2, "inner": 0.45}
"""A star rating: a star's width in user units, the room between stars and a star's inner radius as fractions
of it."""

TOGGLE: Final = {"height": 1.45, "width": 2.6, "inset": 0.15, "gap": 0.6}
"""A switch, in ems: its track's height and width, the room between the track and the knob, and the room before
its text."""
CHECKBOX: Final = {"size": 1.15, "radius": 0.25, "dot": 0.28, "gap": 0.55, "stroke": 1.0, "check": 0.16, "dash": 0.28}
"""A checkbox or radio button, in ems: the box's size, the box's corner radius, the radio dot's radius, the room
before the text, the box outline's width in user units, the check mark's width in ems and the mixed dash's inset
as a fraction of the box."""
SLIDER: Final = {"width": 160.0, "height": 4.0, "knob": 8.0, "stroke": 2.0}
"""A slider: its width, its track's height, the knob's radius and the knob's ring, in user units."""

TABLE: Final = {"padding": (0.55, 0.85), "rule": 1.0}
"""A table: the room around each cell's text in ems (vertical, horizontal) and the rules' width in user units."""
KEY_VALUE: Final = {"row": 1.9, "gap": 1.5}
"""A list of keys and values, in ems: the distance between rows and the room between the two columns."""
STAT: Final = {"value": 2.15, "gap": 0.35, "trend": 0.95, "base": 0.6, "dash": 0.16}
"""A statistic, in ems of its title: the value's font size, the room between lines, the trend arrow's size, how far its
base sits from its middle as a fraction of half its size, and the height of the dash of no change."""
TREND_TONES: Final = {"good": "success", "bad": "error", "flat": "neutral"}
"""The tone of a change that is good, bad or none."""

CARD: Final = {"padding": 16.0, "gap": 10.0}
"""A card: the room around its content and between its pieces, in user units."""
CHAT_BUBBLE: Final = {"width": 320.0, "share": 0.78, "padding": 0.8, "padding_y": 0.55, "radius": 1.15,
                      "tail": 0.55, "line_height": 1.35, "gap": 0.35, "time": 0.8, "stroke": 1.0}
"""A chat bubble: the thread's width in user units and the share of it a bubble may take, then in ems the room
inside the bubble across and down, its corner radius, the size of its tail, the distance between baselines,
the room above the time and the time's size, and the outline's width in user units."""
CHAT_SIDES: Final = ("start", "end")
"""Where a chat bubble sits: at the start of the thread (a message received) or at its end (one sent)."""
ALERT: Final = {"width": 360.0, "padding": 0.9, "stripe": 4.0, "icon": 1.3, "gap": 0.7, "radius": 8.0,
                "line_height": 1.4}
"""An alert: its width in user units, then in ems the room inside it, the stripe's width in user units, the
icon's size and the room after it, the corner radius in user units and the distance between baselines."""
ALERT_ICONS: Final = {"neutral": "ui.info", "primary": "ui.info", "info": "ui.info", "success": "ui.check",
                      "warning": "ui.warning", "error": "ui.warning"}
"""The icon an alert of each tone shows."""
DIVIDER: Final = {"width": 240.0, "gap": 0.7, "stroke": 1.0}
"""A divider: its width in user units, the room on each side of its text in ems and the line's width."""

TABS: Final = {"height": 2.6, "padding": 1.0, "line": 2.0, "radius": 0.5}
"""A row of tabs, in ems: a tab's height, the room at each side of its text, the selected tab's line (in user
units) and the pills' corner radius."""
BREADCRUMBS: Final = {"gap": 0.55, "chevron": 0.32, "stroke": 1.25}
"""Breadcrumbs, in ems: the room on each side of a separator and a chevron's half height, and the chevron's
line width in user units."""
STEPS: Final = {"radius": 0.95, "gap": 0.6, "spacing": 1.6, "line": 2.0, "check": 0.18, "mark": 1.24}
"""Steps, in ems: a marker's radius, the room between the marker and its text, the least room between two
labels, the line between markers in user units, the check mark's width in ems and its size in radii."""
TIMELINE: Final = {"dot": 5.0, "line": 2.0, "indent": 1.4, "gap": 1.3, "spacing": 140.0, "line_height": 1.35,
                   "small": 0.8, "between": 0.2, "below": 0.6}
"""A timeline: the dot's radius and the line's width in user units, the text's indent from the line and the
room between events in ems, the distance between events across in user units, and the distance between
baselines of the texts, the dates' and texts' font size, the room between a date and its title and the room
under the dots across, in ems of the titles."""
