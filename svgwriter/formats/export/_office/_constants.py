"""
Constants for the PowerPoint and Word exporters and readers.
"""

from __future__ import annotations

import re
from typing import Final

from ...._internal._constants import PT_PER_INCH, PX_PER_INCH, PX_PER_PT
from ...._internal._math._constants import M_NS

STRIKE_SINGLE: Final = "sngStrike"
WORD_UNDERLINE: Final = '<w:u w:val="single"/>'
UNDERLINE_SINGLE: Final = "sng"
NO_LINE_VALUES: Final = frozenset({"none", "noStrike"})

__all__ = [
    "STRIKE_SINGLE", "WORD_UNDERLINE", "UNDERLINE_SINGLE", "NO_LINE_VALUES",
    "JUSTIFIED",

    "GUIDE_DIGITS", "TEXT_INSETS", "OS2_TABLE", "WIN_METRICS", "THEME_BODY_TYPEFACE", "SHARE_CACHE", "SHRINK_STEPS", "ALIGN_SHARES", "ANCHOR_SHARES", "WORD_SPACE_RE", "TEXT_DIGITS", "ROMAN_NUMERALS",
    "ACCEL_SCALE", "SCHEME_ALIASES", "WORD_THEME_COLORS", "STYLE_LINE_WIDTH", "THEME_RELATIONSHIP", "TITLE_PLACEHOLDERS", "HEADING_FONT", "BODY_FONT", "LEVEL_INDENT", "STAR_INNER_RATIO", "ANIMATION_KEY", "GROUP_KEY", "XDR_NS", "SHEET_DRAWING", "DEFAULT_COLUMN_CHARS", "DEFAULT_ROW_POINTS",
    "DIGIT_WIDTH", "COLUMN_PADDING", "CLICK_EVENTS", "CLICK_START_RE", "TRIGGER_KEY", "A14_NS", "COLOR_ATTRIBUTES", "EFFECT_PRESETS", "MS_PER_SECOND", "P_NS", "PAGE_SIZE_NS", "PAGE_SIZE_URI",
    "PATH_TOLERANCE", "PERCENT_SCALE", "REPEAT_SCALE", "ALPHA_SCALE", "ANGLE_UNIT", "ASCENT", "A_NS", "R_NS", "BLANK_LAYOUT", "CAPS",
    "DEFAULT_TEXT_PT", "EMU_PER_INCH", "EMU_PER_POINT", "EMU_PER_UNIT", "EQUATION_ID", "Z_ORDER_BASE", "GENERIC_FONTS",
    "HALF_POINTS_PER_UNIT", "HEADING_STYLE_RE", "HEX_COLOR_RE", "INLINE_GAP", "JOINS", "KERN_ALL", "KERN_NONE", "WORD_KERN_ALL", "WORD_LIGATURES", "W14_NS", "LINE_HEIGHT", "LIST_STYLE", "MARGIN",
    "MATH_FONT", "MC_NS", "MOVIE_TYPES", "MITER_SCALE", "M_NS", "NUMBERED_STYLE", "OFF_VALUES", "PIC", "POINTS_PER_UNIT", "QUOTE_STYLES",
    "PPTX_SIZE_SCALE", "REL", "GRADIENT_PIXELS", "GRADIENT_SCALE", "BLOCK_PIXELS", "BLOCK_SCALE",
    "AM3D_NS", "EMU_PER_METER", "GLB_CONTENT_TYPE", "MODEL3D_RELATIONSHIP", "MODEL_LIGHTS", "MODEL_REACH", "MODEL_UNIT",
    "MARKER_PROPERTIES", "GUIDE_EMU", "GUIDE_ORIENT", "HEAD_SIZES", "LINE_END_TAGS", "P15_NS", "SLIDE_GUIDES_URI", "ROUND_RECT_ADJUST", "SITE_BOTTOM", "SITE_LEFT", "SITE_RIGHT", "SITE_TOP", "SLIDE_MAX_EMU", "SLIDE_MIN_EMU", "TITLE_STYLE", "TWIPS_PER_UNIT", "WP", "WPS", "W_NS"
]

GRADIENT_PIXELS: Final = 1024
"""Pixels along the longer side of a gradient PowerPoint gets as a picture because DrawingML can't shape it."""
GRADIENT_SCALE: Final = 4.0
"""Most pixels per user unit for such a gradient picture."""
BLOCK_SCALE: Final = 4.0
"""Pixels per user unit a pixelated image is enlarged to, so PowerPoint's smoothing keeps its squares hard."""
BLOCK_PIXELS: Final = 4096
"""Most pixels along either side of such an enlarged image."""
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
HEAD_SIZES: Final = {2.0: "sm", 3.0: "med", 5.0: "lg"}
"""DrawingML line end sizes by their extent in line widths; a marker takes the nearest."""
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
KERN_ALL: Final = "100"
"""``kern`` of a DrawingML run that kerns from 1 pt up (the smallest size to kern from, in 1/100 pt)."""
KERN_NONE: Final = "0"
"""``kern`` of a DrawingML run that never kerns, as PowerPoint writes it."""
WORD_LIGATURES: Final = {"standard": (("liga", "clig"), "common-ligatures"), "contextual": (("calt",), "contextual"),
                         "historical": (("hlig",), "historical-ligatures"),
                         "discretional": (("dlig",), "discretionary-ligatures")}
"""Word's ligature kinds (``w14:ligatures``, in its order): the OpenType features and the
``font-variant-ligatures`` keyword each stands for."""
W14_NS: Final = "http://schemas.microsoft.com/office/word/2010/wordml"
WORD_KERN_ALL: Final = "2"
"""``w:kern`` of a Word run that kerns from 1 pt up (the smallest size to kern from, in half-points)."""
POINTS_PER_UNIT: Final = 1 / PX_PER_PT
PPTX_SIZE_SCALE: Final = 100
DEFAULT_TEXT_PT: Final = 18.0
ROUND_RECT_ADJUST: Final = 16667
EMU_PER_POINT: Final = round(EMU_PER_INCH / PT_PER_INCH)
LINE_HEIGHT: Final = 1.2
ASCENT: Final = 0.9
OS2_TABLE: Final = "OS/2"
"""Tag of the font table holding the Windows ascent and descent PowerPoint splits a line by."""
WIN_METRICS: Final = slice(74, 78)
"""Bytes of ``usWinAscent`` and ``usWinDescent`` (two big-endian uint16) in the ``OS/2`` table."""
THEME_BODY_TYPEFACE: Final = "Calibri"
"""Body typeface of the deck theme, set on runs that name no typeface of their own."""
SHARE_CACHE: Final = 256
"""Families whose ascent share is remembered."""
GENERIC_FONTS: Final = {"sans-serif": "Arial", "serif": "Times New Roman", "monospace": "Courier New",
                        "system-ui": "Segoe UI", "cursive": "Comic Sans MS"}
A_NS: Final = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_NS: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A14_NS: Final = "http://schemas.microsoft.com/office/drawing/2010/main"
MC_NS: Final = "http://schemas.openxmlformats.org/markup-compatibility/2006"
W_NS: Final = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MATH_FONT: Final = "Cambria Math"
HALF_POINTS_PER_UNIT: Final = 1.5
EQUATION_ID: Final = 1000
Z_ORDER_BASE: Final = 0x0F000000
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
XDR_NS: Final = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
"""Namespace of Excel worksheet drawings."""
SHEET_DRAWING: Final = "xl/worksheets/sheet1.xml"
"""The first worksheet of a workbook openpyxl writes, which holds the drawing."""
DEFAULT_COLUMN_CHARS: Final = 8.43
"""Width of a worksheet column that sets none, in characters of the default font."""
DEFAULT_ROW_POINTS: Final = 15.0
"""Height of a worksheet row that sets none, in points."""
DIGIT_WIDTH: Final = 7
"""Width in pixels of a digit of Excel's default font (Calibri 11), the unit of column widths."""
COLUMN_PADDING: Final = 5
"""Pixels Excel adds to a column's characters for its margins."""
GROUP_KEY: Final = "data-svgwriter-group"
"""Attribute numbering the groups of an export copy, so shapes drawn from flattened copies know their groups."""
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
"""SVG paint attributes and the PowerPoint shape properties a color effect animates."""
STAR_INNER_RATIO: Final = 0.382
"""Inner radius of a five-point star preset as a share of its outer radius."""
LEVEL_INDENT: Final = 457200
"""Left margin per outline level of a paragraph that sets none, in EMU (0.5 in)."""
SCHEME_ALIASES: Final = {"bg1": "lt1", "tx1": "dk1", "bg2": "lt2", "tx2": "dk2"}
"""Theme color names used in shapes and the color-scheme slots they stand for."""
WORD_THEME_COLORS: Final = {"dark1": "dk1", "light1": "lt1", "text1": "dk1", "background1": "lt1", "dark2": "dk2",
                            "light2": "lt2", "text2": "dk2", "background2": "lt2", "hyperlink": "hlink",
                            "followedHyperlink": "folHlink"}
"""Word's ``themeColor`` names and the color-scheme slots they stand for (accents keep their names)."""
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
AM3D_NS: Final = "http://schemas.microsoft.com/office/drawing/2017/model3d"
"""Namespace and graphic data URI of 3D models in PowerPoint and Word."""
MODEL3D_RELATIONSHIP: Final = "http://schemas.microsoft.com/office/2017/06/relationships/model3d"
"""Relationship type from a slide or document to a 3D model part."""
GLB_CONTENT_TYPE: Final = "model/gltf.binary"
"""Content type Office gives the GLB parts of 3D models."""
EMU_PER_METER: Final = 36_000_000
"""Office units per meter: 3D model positions, offsets and directions are written in them."""
MODEL_REACH: Final = 81_469_202
"""How far Office stands its camera from a model it inserts (a 1 m cube, in :data:`EMU_PER_METER` units); models
are scaled so the camera stands this far, keeping positions within Office's integers."""
MODEL_UNIT: Final = 1_000_000
"""The denominator of the scale and ratio values of a 3D model."""
MODEL_LIGHTS: Final = (
    '<am3d:ambientLight><am3d:clr><a:scrgbClr r="50000" g="50000" b="50000"/></am3d:clr>'
    '<am3d:illuminance n="500000" d="1000000"/></am3d:ambientLight>',
    (((100000, 75000, 50000), 9765625, (21959998, 70920001, 16344003)),
     ((40000, 60000, 95000), 12250000, (-37964106, 51130435, 57631972)),
     ((86837, 72700, 100000), 3125000, (-37739122, 58056624, -34769649))),
)
"""The lights Office gives a model it inserts: the ambient light, and point lights (color, intensity, position
relative to a camera standing :data:`MODEL_REACH` in front of the model)."""
