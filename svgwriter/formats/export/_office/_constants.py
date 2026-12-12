"""
Constants for the PowerPoint and Word exporters and readers.
"""

from __future__ import annotations

import re
from typing import Final

from ...._internal._constants import PT_PER_INCH, PX_PER_INCH, PX_PER_PT

__all__ = [
    "JUSTIFIED",
    "ACCENT_COMMANDS", "FUNCTION_NAMES", "LATEX_ESCAPES",
    "GUIDE_DIGITS", "TEXT_INSETS", "SHRINK_STEPS", "ALIGN_SHARES", "ANCHOR_SHARES", "WORD_SPACE_RE", "TEXT_DIGITS", "ROMAN_NUMERALS",
    "ACCEL_SCALE", "SCHEME_ALIASES", "WORD_THEME_COLORS", "STYLE_LINE_WIDTH", "THEME_RELATIONSHIP", "TITLE_PLACEHOLDERS", "HEADING_FONT", "BODY_FONT", "LEVEL_INDENT", "STAR_INNER_RATIO", "ANIMATION_KEY", "CLICK_EVENTS", "CLICK_START_RE", "TRIGGER_KEY", "A14_NS", "COLOR_ATTRIBUTES", "EFFECT_PRESETS", "MS_PER_SECOND", "P_NS", "PAGE_SIZE_NS", "PAGE_SIZE_URI",
    "PATH_TOLERANCE", "PERCENT_SCALE", "REPEAT_SCALE", "ALPHA_SCALE", "ANGLE_UNIT", "ASCENT", "A_NS", "BAR_CHARS", "BLANK_LAYOUT", "CAPS",
    "DEFAULT_TEXT_PT", "EMU_PER_INCH", "EMU_PER_POINT", "EMU_PER_UNIT", "EQUATION_ID", "GENERIC_FONTS",
    "GROUP_CHARS", "HALF_POINTS_PER_UNIT", "HEADING_STYLE_RE", "HEX_COLOR_RE", "INLINE_GAP", "JOINS", "KERN_ALL", "LINE_HEIGHT", "LIST_STYLE", "MARGIN", "MATHML_NS",
    "MATH_FONT", "MC_NS", "MOVIE_TYPES", "MITER_SCALE", "M_NS", "NARY_CHARS", "NUMBERED_STYLE", "OFF_VALUES", "PIC", "PICTURE_SCALE", "POINTS_PER_UNIT", "QUOTE_STYLES",
    "PPTX_SIZE_SCALE", "REL",
    "MARKER_PROPERTIES", "GUIDE_EMU", "GUIDE_ORIENT", "HEAD_ENDS", "HEAD_OUTLINES", "HEAD_SIZES", "HEAD_TOLERANCE", "LINE_END_TAGS", "P15_NS", "SLIDE_GUIDES_URI", "ROUND_RECT_ADJUST", "SITE_BOTTOM", "SITE_LEFT", "SITE_RIGHT", "SITE_TOP", "SLIDE_MAX_EMU", "SLIDE_MIN_EMU", "TITLE_STYLE", "TWIPS_PER_UNIT", "WP", "WPS", "W_NS"
]

PICTURE_SCALE: Final = 2.0
MOVIE_TYPES: Final = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
"""Video files a slide embeds as a movie, with their media types."""
WP: Final = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
WPS: Final = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
PIC: Final = "http://schemas.openxmlformats.org/drawingml/2006/picture"
REL: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
INLINE_GAP: Final = 10.0
MARGIN: Final = 10.0
EMU_PER_INCH: Final = 914400
EMU_PER_UNIT: Final = round(EMU_PER_INCH / PX_PER_INCH)
SLIDE_MIN_EMU: Final = EMU_PER_INCH
SLIDE_MAX_EMU: Final = 51206400
SITE_TOP, SITE_LEFT, SITE_BOTTOM, SITE_RIGHT = 0, 1, 2, 3
MARKER_PROPERTIES: Final = ("marker-start", "marker-mid", "marker-end", "marker")
LINE_END_TAGS: Final = {"marker-start": "headEnd", "marker-end": "tailEnd"}
"""The DrawingML line end written for the marker at each end of a connector."""
HEAD_OUTLINES: Final = {
    "triangle": ((0.0, 0.0), (1.0, 0.5), (0.0, 1.0)),
    "arrow": ((0.0, 0.0), (1.0, 0.5), (0.0, 1.0), (0.0, 0.75), (0.5, 0.5), (0.0, 0.25)),
    "diamond": ((0.5, 0.0), (1.0, 0.5), (0.5, 1.0), (0.0, 0.5)),
}
"""Polygon markers, as corners in their ``viewBox`` scaled to a unit square, and the DrawingML line end each one is."""
HEAD_ENDS: Final = frozenset({"triangle", "arrow"})
"""Line ends that point along the line, so a marker must turn with it (backwards at the start) to be one."""
HEAD_SIZES: Final = {2.0: "sm", 3.0: "med", 5.0: "lg"}
"""DrawingML line end sizes by their extent in line widths; a marker takes the nearest."""
HEAD_TOLERANCE: Final = 1e-3
"""Largest difference, as a share of the ``viewBox``, between a marker's corner and a line end's."""
P15_NS: Final = "http://schemas.microsoft.com/office/powerpoint/2012/main"
SLIDE_GUIDES_URI: Final = "{DCECCB84-F9BA-43D5-87BE-67443E8EF086}"
"""Extension URI of a slide's own drawing guides."""
GUIDE_EMU: Final = EMU_PER_INCH / 576
"""EMU per unit of a guide position (an eighth of a point)."""
GUIDE_ORIENT: Final = {0: "horz", 90: "vert"}
"""PowerPoint guide orientation per guide angle in degrees (modulo 180)."""
GUIDE_DIGITS: Final = 4
"""Decimal places kept on guide positions read from a slide."""
BLANK_LAYOUT: Final = 6
ALPHA_SCALE: Final = 100000
KERN_ALL: Final = "0"
"""``kern`` of a DrawingML run that kerns at every font size (the smallest size to kern from, in 1/100 pt)."""
POINTS_PER_UNIT: Final = 1 / PX_PER_PT
PPTX_SIZE_SCALE: Final = 100
DEFAULT_TEXT_PT: Final = 18.0
ROUND_RECT_ADJUST: Final = 16667
EMU_PER_POINT: Final = round(EMU_PER_INCH / PT_PER_INCH)
LINE_HEIGHT: Final = 1.2
ASCENT: Final = 0.9
GENERIC_FONTS: Final = {"sans-serif": "Arial", "serif": "Times New Roman", "monospace": "Courier New",
                        "system-ui": "Segoe UI", "cursive": "Comic Sans MS"}
A_NS: Final = "http://schemas.openxmlformats.org/drawingml/2006/main"
M_NS: Final = "http://schemas.openxmlformats.org/officeDocument/2006/math"
MATHML_NS: Final = "http://www.w3.org/1998/Math/MathML"
A14_NS: Final = "http://schemas.microsoft.com/office/drawing/2010/main"
MC_NS: Final = "http://schemas.openxmlformats.org/markup-compatibility/2006"
W_NS: Final = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MATH_FONT: Final = "Cambria Math"
HALF_POINTS_PER_UNIT: Final = 1.5
EQUATION_ID: Final = 1000
NARY_CHARS: Final = frozenset("∑∏∐∫∬∭∮∯∰⋃⋂⋁⋀"
                              "⨀⨁⨂⨄⨆")
BAR_CHARS: Final = frozenset("―¯‾_̲")
GROUP_CHARS: Final = frozenset("⏞⏟")
ANGLE_UNIT: Final = 60000
MITER_SCALE: Final = 100000
CAPS: Final = {"butt": "flat", "round": "rnd", "square": "sq"}
JOINS: Final = {"miter": "miter", "round": "round", "bevel": "bevel"}
HEADING_STYLE_RE: Final = re.compile(r"^Heading(\d)$")
TITLE_STYLE: Final = "Title"
QUOTE_STYLES: Final = frozenset({"Quote", "IntenseQuote"})
NUMBERED_STYLE: Final = "ListNumber"
OFF_VALUES: Final = frozenset({"0", "false", "none", "off"})
HEX_COLOR_RE: Final = re.compile(r"[0-9A-Fa-f]{6}")
TWIPS_PER_UNIT: Final = 15
LIST_STYLE: Final = "List"
P_NS: Final = "http://schemas.openxmlformats.org/presentationml/2006/main"
PAGE_SIZE_NS: Final = "https://github.com/wzjoriv/svgwriter/pptx"
"""Namespace of the extension recording the page size a deck was drawn from."""
PAGE_SIZE_URI: Final = "{8F1D2B7C-5E0A-4C1F-9B6E-3D7A2C4E5F60}"
"""Extension URI of that record; the slide may be scaled to fit PowerPoint's size limits."""
ANIMATION_KEY: Final = "data-svgwriter-animation"
"""Attribute tying animated elements of an export copy to the shapes drawn from them."""
TRIGGER_KEY: Final = "data-svgwriter-trigger"
"""Attribute marking elements whose click starts animations, tying them to the shapes drawn from them."""
CLICK_EVENTS: Final = frozenset({"click", "mousedown", "mouseup"})
"""SMIL events PowerPoint plays as a click trigger on the shape (it has no hover trigger)."""
CLICK_START_RE: Final = re.compile(r"^\s*([^\s.;]+)\.(\w+)\s*(?:\+\s*([^;]+))?$")
"""An event ``begin`` such as ``key.click+0.5s``: the element id, the event and the delay."""
MS_PER_SECOND: Final = 1000
REPEAT_SCALE: Final = 1000
"""PowerPoint ``repeatCount`` is in thousandths."""
ACCEL_SCALE: Final = 100000
"""PowerPoint ``accel`` and ``decel`` are in thousandths of a percent."""
PERCENT_SCALE: Final = 100000
"""PowerPoint scale factors are in thousandths of a percent."""
PATH_TOLERANCE: Final = 0.5
"""Largest gap, in page units, between a motion path's curve and the polyline written for it."""
EFFECT_PRESETS: Final = {
    "appear": ("entr", 1), "fade_in": ("entr", 10), "disappear": ("exit", 1), "fade_out": ("exit", 10),
    "scale": ("emph", 6), "rotate": ("emph", 8), "color": ("emph", 1), "motion": ("path", 0),
}
"""PowerPoint ``presetClass`` and ``presetID`` per effect kind (Appear, Fade, Grow/Shrink, Spin, Change Fill Color, Custom Path)."""
COLOR_ATTRIBUTES: Final = {"fill": "fillcolor", "stroke": "stroke.color"}
"""SVG paint attributes and the PowerPoint shape properties a colour effect animates."""
STAR_INNER_RATIO: Final = 0.382
"""Inner radius of a five-point star preset as a share of its outer radius."""
LEVEL_INDENT: Final = 457200
"""Left margin per outline level of a paragraph that sets none, in EMU (0.5 in)."""
SCHEME_ALIASES: Final = {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}
"""Theme colour names used in shapes and the colour-scheme slots they stand for."""
WORD_THEME_COLORS: Final = {"dark1": "dk1", "light1": "lt1", "text1": "dk1", "background1": "lt1", "dark2": "dk2",
                            "light2": "lt2", "text2": "dk2", "background2": "lt2", "hyperlink": "hlink",
                            "followedHyperlink": "folHlink"}
"""Word's ``themeColor`` names and the colour-scheme slots they stand for (accents keep their names)."""
STYLE_LINE_WIDTH: Final = 1.0 / PT_PER_INCH * PX_PER_INCH
"""Outline width (1 pt, in user units) of a shape painted by its style's line reference."""
THEME_RELATIONSHIP: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme"
"""Relationship type from a slide master to its theme."""
TITLE_PLACEHOLDERS: Final = frozenset({"title", "ctrTitle"})
"""``<p:ph type>`` values of the placeholders whose text is set in the theme's heading (major) font."""
HEADING_FONT: Final = "+mj-lt"
"""Theme font reference of headings: the text of title placeholders with no typeface of its own."""
BODY_FONT: Final = "+mn-lt"
"""Theme font reference of body text: every other run with no typeface of its own."""
TEXT_INSETS: Final = (9.6, 4.8, 9.6, 4.8)
"""PowerPoint's default text insets, left, top, right and bottom (0.1 in and 0.05 in), in user units."""
SHRINK_STEPS: Final = ((1.0, 0.0), (0.925, 0.1), (0.85, 0.1), (0.775, 0.2), (0.7, 0.2), (0.625, 0.2), (0.55, 0.2),
                       (0.475, 0.2), (0.4, 0.2), (0.325, 0.2), (0.25, 0.2))
"""Font scale and line spacing reduction tried in turn when shrinking text to fit its box."""
ALIGN_SHARES: Final = {"l": 0.0, "ctr": 0.5, "r": 1.0, "just": 0.0, "dist": 0.0}
"""Share of the free width left of a line, by DrawingML paragraph alignment."""
JUSTIFIED: Final = frozenset({"just", "dist"})
"""DrawingML alignments that spread a line's words across the box (``dist`` also the last line)."""
ANCHOR_SHARES: Final = {"t": 0.0, "ctr": 0.5, "b": 1.0}
"""Share of the free height above the text, by DrawingML vertical anchor."""
WORD_SPACE_RE: Final = re.compile(r"(\s+)")
"""Runs of white space between the words of a text box paragraph."""
TEXT_DIGITS: Final = 4
"""Decimal places kept on laid-out text box positions and sizes."""
ROMAN_NUMERALS: Final = ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"),
                         (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"))
"""Roman numeral letters by value, largest first, for automatic numbering."""
ACCENT_COMMANDS: Final = {"^": r"\hat", "\u0302": r"\hat", "\u02c6": r"\hat", "~": r"\tilde", "\u0303": r"\tilde",
                          "\u02dc": r"\tilde", "\u00af": r"\bar", "\u0304": r"\bar", "\u02d9": r"\dot",
                          "\u0307": r"\dot", "\u00a8": r"\ddot", "\u0308": r"\ddot", "\u2192": r"\vec",
                          "\u20d7": r"\vec", "\u02c7": r"\check", "\u030c": r"\check", "\u00b4": r"\acute",
                          "\u0301": r"\acute", "`": r"\grave", "\u0300": r"\grave", "\u02d8": r"\breve", "\u0306": r"\breve"}
"""LaTeX accent commands by the accent character of an Office equation."""
FUNCTION_NAMES: Final = frozenset({"sin", "cos", "tan", "cot", "sec", "csc", "sinh", "cosh", "tanh", "coth", "arcsin",
                                   "arccos", "arctan", "log", "ln", "lg", "exp", "lim", "max", "min", "sup", "inf",
                                   "det", "dim", "gcd", "deg", "arg", "ker", "Pr", "hom"})
"""Function names LaTeX writes upright with a command of their own."""
LATEX_ESCAPES: Final = {"{": r"\{", "}": r"\}", "%": r"\%", "#": r"\#", "&": r"\&", "$": r"\$", "_": r"\_",
                        "\\": r"\backslash "}
"""Characters of equation text that LaTeX reads as markup, written as themselves."""
