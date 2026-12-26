"""
Namespaces, defaults, unit conversion factors and shared tables.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Final

__all__ = [
    "ACCENT",
    "BUILD_EPOCH",
    "SCRUB_AXIS",
    "SCRUB_BEGIN",
    "SCRUB_DURATION",
    "SCRUB_LOOP",
    "SCRUB_REST",
    "SCRUB_SCRIPT",
    "SCRUB_STEPS",
    "SCRUB_STOP",
    "SCRUB_TRACK",
    "ACTIVATE",
    "AIM_GROUP_TAGS",
    "AIM_OUTLINE_TAGS",
    "AIM_RINGS",
    "AIM_TOLERANCE",
    "SHOUT_SPIKES",
    "CALLOUT_SHAPE",
    "NEON_BLUR",
    "DEFAULT_QUALITY",
    "SOURCE_GRAPHIC",
    "NEAREST_RENDERING",
    "DEFAULT_FPS",
    "ELEVATION_ROLES",
    "UI_TONES",
    "UNSHAPED_EMOJI_BITMAP",
    "UNSHAPED_EMOJI_NO_FONTTOOLS",
    "ROLE_FILTER_KEY",
    "RESHAPED_KEY",
    "MULTI_ROWS",
    "FOLLOWERS",
    "DEFINITION_KEY",
    "MARKER_STROKES",
    "LINK_WRAPPER",
    "ISOLATED_LAYERS",
    "ISOLATION_HIDE",
    "PART_LAYER",
    "INLINE_STYLE",
    "ROLE_CLASS_PREFIX",
    "ROLE_CLASS_RE",
    "EFFECT_FREE",
    "HOVER_SHEET_ID",
    "ANIMATION_TAGS",
    "HOVER_STYLE",
    "BUILTIN_EVENTS",
    "BUILTIN_EVENT_BACKS",
    "CONVERTER_LIBRARY",
    "FONT_LIBRARY",
    "LAZY_GRADIENTS",
    "LAZY_MARKERS",
    "LAZY_PATTERNS",
    "LAZY_SHAPES",
    "MATERIAL_LIBRARY",
    "MESH_FORMAT_LIBRARY",
    "MAP_PROVIDER_LIBRARY",
    "RENDERER_3D_LIBRARY",
    "OPS_PROVIDERS",
    "SHAPE_3D_LIBRARY",
    "ID_ATTRIBUTE_RE",
    "TIMING_ATTRIBUTE_RE",
    "PAGE_LENGTH_DIGITS",
    "ANCHOR_SHIFT",
    "ANIMATED_DEFAULTS",
    "ARC_RADIUS",
    "ASCIIMATH_SOURCE",
    "ASPECT_CONTENT",
    "ASPECT_VIEWPORT",
    "ATTRIBUTE_TABLE",
    "BACKFACE",
    "BASE64_SUFFIX",
    "BASE_PROFILE",
    "BLINK_VALUES",
    "BOLD_WEIGHT",
    "BOUNCE_HEIGHT",
    "BOUNCE_TIMES",
    "BOUNCE_VALUES",
    "BOX_BLUR_SIGMA",
    "CHANNEL_MAX",
    "CHIP",
    "CJK_START",
    "CLIP_RECT_RE",
    "CLOCK_RE",
    "CM_PER_INCH",
    "COLOR_GLYPH_TABLES",
    "COLOR_OPACITIES",
    "COLOR_PROPERTIES",
    "COMPLEX_SCRIPT_START",
    "COMPONENT_ATTRIBUTES",
    "COMPONENT_LIMITS",
    "COMPONENT_MODULES",
    "COMPONENT_NS",
    "COMPONENT_NS_BASE",
    "COMPONENT_PREFIX",
    "FORMER_NAME",
    "FORMER_NAMES",
    "COMPONENT_VERSION",
    "CONNECTION_END",
    "CONNECTION_END_POINT",
    "CONNECTION_START",
    "CONNECTION_START_POINT",
    "CONNECTOR_ATTRIBUTES",
    "CONNECTOR_CURVATURE",
    "CONNECTOR_CURVED",
    "CONNECTOR_LABEL",
    "COMPUTED_MEMO",
    "CONNECTOR_KINDS",
    "CONNECTOR_TYPE",
    "CONTAINERS",
    "CORNER_RAY",
    "CREATE_DRAW_SHARE",
    "CURRENT_COLOR",
    "DATA_URI",
    "DECORATION_LINES",
    "DEFAULT_DURATION",
    "DEFAULT_FAMILY",
    "DEFAULT_FONT_SIZE",
    "DEFAULT_INDENT",
    "DEFAULT_MITER",
    "DEFAULT_MITER_LIMIT",
    "DEFAULT_PRECISION",
    "DEFAULT_SIZE",
    "DISPLAY_SCALE",
    "DOCTYPE",
    "DOT",
    "DROPPED_EFFECTS",
    "DVISVGM",
    "EASE_BEND_SAMPLES",
    "EASE_BISECTIONS",
    "EASE_BOX",
    "EASE_CURVES",
    "EASE_GRID",
    "EASE_NEWTON_STEPS",
    "EASE_PLOT_SAMPLES",
    "EASE_SAMPLES",
    "EMOJI_CELL_LEVELS",
    "EMOJI_END",
    "EMOJI_JOINERS",
    "EMOJI_MODIFIERS",
    "EMOJI_PIXELS_PER_EM",
    "EMOJI_PRESENTATION",
    "EMOJI_PROBE",
    "EMOJI_SCRIPT",
    "EMOJI_START",
    "ENGINES",
    "ENTRY_POINT_PREFIX",
    "ENVIRONMENT_RE",
    "EPSILON",
    "EVENTBASE_RE",
    "EVENT_SEQUENCES",
    "EXTERNAL_ID_PREFIX",
    "EX_PER_EM",
    "EYE_MARGIN",
    "FEATURE_PREFIX",
    "FILTER_LIBRARY",
    "FOLLOW_KEY",
    "FOLLOW_LEAF_TAGS",
    "FOLLOW_LOST",
    "FOLLOW_PARSED",
    "FOLLOW_PASS",
    "FONT_CACHE",
    "FONT_SIZE_KEYWORDS",
    "FONT_WEIGHTS",
    "FOREVER",
    "FULL_TURN",
    "GAUSSIAN_REACH",
    "GENERIC_FAMILIES",
    "GHOST",
    "GLYPH_CACHE",
    "GRADIENT_TAGS",
    "GRID",
    "GRID_STEP",
    "GUIDE_COLOR",
    "GUIDE_LOCKED",
    "GUIDE_ORIENTATION",
    "GUIDE_POSITION",
    "GUIDE_PRECISION",
    "GUIDE_STROKE",
    "GUIDE_TAG",
    "GZIP_MAGIC",
    "HALF_TURN",
    "HEADING_SIZE",
    "HIDDEN_VISIBILITY",
    "HIGHLIGHT",
    "ID_REFERENCE_RE",
    "IMAGE_CLIP_ID",
    "INDEFINITE",
    "INHERIT",
    "INKSCAPE_LABEL",
    "INKSCAPE_NS",
    "INTERPOLATOR_LIBRARY",
    "INTERVAL_LIMIT",
    "JOIN_TOLERANCE",
    "CLOSED_TOLERANCE",
    "CUTTERS",
    "CUTTER_DPI",
    "CUT_BACKING",
    "CUT_FIT_TOLERANCE",
    "CUT_ID",
    "CUT_INK",
    "CUT_LINE_MM",
    "DRAW_ID",
    "METRIC_UNITS",
    "PIECE_ID",
    "PRINT_THEN_CUT_INCHES",
    "KEY_TIME_DIGITS",
    "KNOWN_NAMESPACES",
    "LABEL_SIZE",
    "LATEX",
    "LATEX_SOURCE",
    "LATEX_TEMPLATE",
    "LATIN_EXTENDED_ADDITIONAL",
    "LAYER_SEPARATOR",
    "LEGACY_COLOR_RE",
    "LINK_CACHE",
    "SODIPODI_NS",
    "NAMEDVIEW_TAG",
    "XML_FALSE",
    "XML_TRUE",
    "SCOPE_ATTRIBUTES",
    "KEPT_ATTRIBUTES",
    "LAYER_OPERATIONS",
    "OPERATION_KEY",
    "SCOPE_CLASS_PREFIX",
    "INK_ROLE",
    "LETTERING_ROLE",
    "SCOPE_ROLE",
    "SCOPE_SCHEME_KEY",
    "SCOPE_THEME_KEY",
    "SHEET_THEME_KEY",
    "FILE_THEME_KEY",
    "VIEWPORT_AXES",
    "TILE_OFFSETS",
    "TILE_COPY_SUFFIX",
    "USER_SPACE",
    "SVG_DATA_URI",
    "VISIBILITY",
    "LINKED_OVERSAMPLE",
    "PAINT_ORDER",
    "PAINT_ORDER_DEFAULT",
    "PAINT_ORDER_GROUP",
    "NESTED_VIEWPORT_ID",
    "LINEAR_RGB",
    "LINEAR_STOP_STEPS",
    "LIST_ALL_NAMES",
    "MARKABLE",
    "MARKED_TOGETHER",
    "MARKER_CLIP_ID",
    "MARKER_DEFAULT_SIZE",
    "HEAD_OUTLINES",
    "HEAD_ENDS",
    "HEAD_TOLERANCE",
    "AUTO_ORIENTS",
    "MARKER_FREE",
    "MARKER_PROPERTIES",
    "MARKER_SHORTHAND",
    "MATHML_SOURCE",
    "MATHTEXT_SIZE",
    "MATH_FAMILY",
    "MATH_FONT_FORMAT",
    "MATH_ROLE",
    "MATH_SIZE",
    "MATRIX_3D",
    "MAX_SEGMENTS",
    "MEDIA_DATA",
    "MEMBER_HINTS",
    "MERMAID",
    "METHOD_HINTS",
    "METRICS_EM",
    "METRICS_SAMPLE",
    "METRICS_WIDTH",
    "MM_PER_INCH",
    "MOTION_3D",
    "MOTION_HELPERS",
    "MOUSE_OUT",
    "MOUSE_OVER",
    "MOVED_ATTRIBUTES",
    "MPL_CLOSE",
    "MPL_CURVE3",
    "MPL_CURVE4",
    "MPL_LINETO",
    "MPL_MOVETO",
    "NONE",
    "NON_CONTENT",
    "NORMAL_WEIGHT",
    "NORMAL_WIDTH",
    "NOT_RENDERED",
    "NO_DECORATION",
    "NUMBER_RE",
    "OBJECT_BOUNDING_BOX",
    "OUTLINE",
    "PAGE_PREVIEW",
    "PAINT_PROPERTIES",
    "PATH_EFFECT_LIBRARY",
    "PC_PER_INCH",
    "PERCENT",
    "PICTURE_BOX",
    "PLACED_MARKER",
    "PLAY_BACK_HOLD",
    "PLAY_HOOK",
    "PRESS_DEPTH",
    "PREVIEW_FONT",
    "PRIMITIVE_PREFIX",
    "CARD_TEXT",
    "ELLIPSIS",
    "SHEET_CARD_KINDS",
    "SHEET_GAP",
    "SHEET_LABEL_MIN",
    "PROJECTED_CONTAINERS",
    "PROJECTED_IMAGE_DROPS",
    "PROJECTED_IMAGE_SIDE",
    "PROJECTED_SHAPE_DROPS",
    "PROJECTION_RATE",
    "PROJECTION_TOLERANCE",
    "PT_PER_INCH",
    "PULSE_SCALE",
    "PX_PER_INCH",
    "PX_PER_PT",
    "Q_PER_INCH",
    "RENDER_LANGUAGE",
    "RGBA_CHANNELS",
    "RTL_ANCHORS",
    "SUGGESTIONS",
    "SUGGESTION_CUTOFF",
    "SUGGESTION_DEPTH_SHARE",
    "MEMBER_HINTS",
    "METHOD_HINTS",
    "LIST_ALL_NAMES",
    "ENTRY_POINT_PREFIX",
    "INTERPOLATOR_LIBRARY",
    "FILTER_LIBRARY",
    "PATH_EFFECT_LIBRARY",
    "COLOR_GLYPH_PROVIDER",
    "RULER_MAX",
    "RULER_MIN",
    "RULER_TICKS",
    "SAMPLE_FRAME",
    "SAMPLE_REACH",
    "SAMPLE_SIZE",
    "STROKED_ROLES",
    "SECONDS_PER_HOUR",
    "SECONDS_PER_MINUTE",
    "SERVER_ATTRIBUTES",
    "SERVER_UNITS",
    "SHAKE_DISTANCE",
    "SHAKE_STEPS",
    "SHEET_CELL",
    "SHEET_COLUMNS",
    "SHEET_LIMIT",
    "SHEET_SAMPLE",
    "SHEET_TEXT",
    "SIDES",
    "DRIFT_DISTANCE",
    "HEARTBEAT_SCALE",
    "JELLO_ANGLE",
    "JELLO_STEPS",
    "LEVITATE_HEIGHT",
    "LEVITATE_PERIOD",
    "LEVITATE_SAMPLES",
    "POP_OVERSHOOT",
    "RUBBER_AMOUNT",
    "RUBBER_STEPS",
    "SLIDE_DISTANCE",
    "SWING_ANGLE",
    "SWING_STEPS",
    "WOBBLE_ANGLE",
    "WOBBLE_STEPS",
    "ZOOM_SCALE",
    "SPECIMEN_FACES",
    "SPECIMEN_TEXT",
    "SPREAD_PERIODS_MAX",
    "SRGB_GAMMA",
    "SCOPE_SPECIFICITY",
    "SRGB_LINEAR_SLOPE",
    "SRGB_OFFSET",
    "SRGB_THRESHOLD",
    "STAGGER_UNITS",
    "STAND_IN_HOOK",
    "STROKE",
    "SUGGESTIONS",
    "SVG_NS",
    "SVG_VERSION",
    "SVG_VIEW_PART_RE",
    "SVG_VIEW_RE",
    "SWATCH",
    "SYNCBASE_RE",
    "SYNC_DEPTH",
    "TEXT_EFFECTS",
    "TEXT_TABLE",
    "TEX_DISPLAY_ENVIRONMENTS",
    "TEX_SIZE",
    "TIMECOUNT_RE",
    "TIMELINE_HORIZON",
    "TIMELINE_ROW",
    "TIMELINE_ROWS",
    "TIMELINE_WIDTH",
    "TIMEOUT_SECONDS",
    "TIMEOUT_VARIABLE",
    "TIME_SCALE",
    "TRANSFORM_3D_DATA",
    "TRANSFORM_ANIMATIONS",
    "URL_OPEN",
    "URL_PREFIX",
    "URL_REFERENCE_RE",
    "USE_GEOMETRY",
    "USE_NESTING",
    "VIEWPORT_FALLBACK",
    "VISIBLE_OVERFLOW",
    "WIPE_MASK",
    "WIPE_PAD",
    "WIPE_SIDES",
    "WRITE_LAG",
    "WRITTEN_TAG",
    "XHTML_NS",
    "XLINK_HREF",
    "XLINK_NS",
    "XML_NS",
    "ZIAMATH_ENVIRONMENTS",
    "ZIAMATH_SIZE",
    "EQUATION_ROLE",
    "EQUATION_SIZE",
]

DEFAULT_FPS: Final = 30.0
"""Frames per second when none is given (animation, video and document rendering)."""

SVG_NS: Final = "http://www.w3.org/2000/svg"
XLINK_NS: Final = "http://www.w3.org/1999/xlink"
XML_NS: Final = "http://www.w3.org/XML/1998/namespace"
INKSCAPE_NS: Final = "http://www.inkscape.org/namespaces/inkscape"
INKSCAPE_LABEL: Final = "inkscape:label"
SODIPODI_NS: Final = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
XHTML_NS: Final = "http://www.w3.org/1999/xhtml"
MEDIA_DATA: Final = "video"
"""The vecscript-namespace attribute that marks a group written for a live video: the footage's address."""
PLAY_HOOK: Final = "_play_at"
"""The method an element defines to show itself at a document time (``element._play_at(seconds)``)."""
STAND_IN_HOOK: Final = "_stand_in"
"""The method an element defines to be written as other SVG: ``(attributes left out, vecscript data, children)``."""
WRITTEN_TAG: Final = "_written_tag"
"""The class attribute naming the tag an element is written as when it differs from its own (``animateColor``
writes ``animate``, which every browser plays)."""
MATRIX_3D: Final = "_matrix_3d"
"""Where an element keeps its 3D transform (in ``__dict__``), when it has one."""
BACKFACE: Final = "_backface_visible"
"""Where an element keeps ``backface_visible`` when it is False."""
MOTION_3D: Final = "_motion_3d"
"""Where an element keeps its 3D animation tracks (in ``__dict__``)."""
EYE_MARGIN: Final = 1e-3
"""Smallest ``w`` a projected point keeps: points at or behind the eye are held just in front of it."""
PROJECTION_TOLERANCE: Final = 0.02
"""Largest distance, in output user units, between a projected curve and its cubic stand-in."""
PROJECTION_RATE: Final = 30.0
"""Samples per second when a 3D animation is written as SMIL values."""
PROJECTED_IMAGE_SIDE: Final = 4096
"""Largest side, in pixels, of an image resampled through a perspective transform."""
PROJECTED_CONTAINERS: Final = frozenset({"g", "a", "switch"})
"""Tags whose children are projected one by one instead of being merged into one outline."""
PROJECTED_SHAPE_DROPS: Final = frozenset({"id", "transform", "clip-path"})
"""Attributes a shape's projected outline does not take over (the clip is baked into the outline)."""
PROJECTED_IMAGE_DROPS: Final = frozenset({"x", "y", "width", "height", "href", "xlink:href", f"{{{XLINK_NS}}}href",
                                          "preserveAspectRatio", "transform", "clip-path", "id"})
"""Attributes a resampled image does not take over from the original."""
TRANSFORM_ANIMATIONS: Final = frozenset({"animateTransform", "animateMotion"})
"""SMIL elements that move their target (they lose their meaning once a transform is baked)."""
TRANSFORM_3D_DATA: Final = "data-transform-3d"
"""The attribute on the group written for an element in perspective: its 3D transform as CSS ``matrix3d``."""
XML_TRUE: Final = "true"
XML_FALSE: Final = "false"
HALF_TURN: Final = 180.0
NAMEDVIEW_TAG: Final = "namedview"
GUIDE_TAG: Final = "guide"
GUIDE_POSITION: Final = "position"
GUIDE_ORIENTATION: Final = "orientation"
GUIDE_COLOR: Final = "inkscape:color"
GUIDE_LOCKED: Final = "inkscape:locked"
GUIDE_PRECISION: Final = 9
CONNECTOR_TYPE: Final = "inkscape:connector-type"
CONNECTION_START: Final = "inkscape:connection-start"
CONNECTION_END: Final = "inkscape:connection-end"
CONNECTOR_CURVATURE: Final = "inkscape:connector-curvature"
CONNECTOR_KINDS: Final = {"straight": "polyline", "elbow": "orthogonal", "curved": "polyline"}
"""Each connector kind's Inkscape `connector-type`; a curved one is a polyline with a nonzero curvature."""
CONNECTOR_CURVED: Final = 1
CONNECTOR_LABEL: Final = "_connector_label"
"""The instance field holding a connector's label, an element of the same parent."""
COMPUTED_MEMO: Final = "_computed_memo"
"""The instance field holding an element's computed style values by property, with the shape generation and rule set
they hold for: a move leaves them valid, so the transform attributes it writes are never kept."""
MOVED_ATTRIBUTES: Final = frozenset({"transform", "gradientTransform", "patternTransform"})
"""The attributes a move writes while the shape generation stays (:func:`~vecscript._internal._generation.moved`)."""
FOLLOW_KEY: Final = "_follow_key_seen"
"""The instance field holding what a follower was last drawn from."""
FOLLOW_LOST: Final = "_follow_lost"
"""The instance field set while a follower has warned that a source left its document."""
FOLLOW_PASS: Final = "_follow_pass_seen"
"""The instance field on a tree's root holding the generation of the last pass over its followers."""
FOLLOW_LEAF_TAGS: Final = frozenset({"rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "image"})
"""Elements whose box follows from their own attributes and their ancestors', so a follower tells they moved
without measuring them."""
FOLLOW_PARSED: Final = "_follow_parsed"
"""The instance field marking a follower read from a file, drawn as the file has it until a source moves."""
AIM_OUTLINE_TAGS: Final = frozenset({"rect", "circle", "ellipse", "line", "polyline", "polygon", "path"})
"""Elements a callout tail or connector end meets on their outline; others (text, images) on their turned box."""
AIM_GROUP_TAGS: Final = frozenset({"g", "a", "svg", "switch"})
"""Containers aimed at through the outlines of what they draw."""
AIM_RINGS: Final = "_aim_rings"
"""The instance field holding a shape's own outline as polylines, with the geometry it was traced from."""
AIM_TOLERANCE: Final = 0.01
"""How far a curve may stray from the lines it is cut into when aiming at an outline, in user units."""
KNOWN_NAMESPACES: Final = {
    "xlink": XLINK_NS,
    "inkscape": INKSCAPE_NS,
    "sodipodi": SODIPODI_NS,
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "cc": "http://creativecommons.org/ns#",
    "dc": "http://purl.org/dc/elements/1.1/",
}

SVG_VERSION: Final = "1.1"
BASE_PROFILE: Final = "full"
DOCTYPE: Final = (
    '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
    '"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">'
)

DEFAULT_PRECISION: Final = 4
DEFAULT_INDENT: Final = "  "
INDEFINITE: Final = "indefinite"

PX_PER_INCH: Final = 96.0
DEFAULT_FONT_SIZE: Final = 16.0
EX_PER_EM: Final = 0.5
PT_PER_INCH: Final = 72.0
PX_PER_PT: Final = PX_PER_INCH / PT_PER_INCH
PC_PER_INCH: Final = 6.0
MM_PER_INCH: Final = 25.4
CM_PER_INCH: Final = 2.54
Q_PER_INCH: Final = MM_PER_INCH * 4

SWATCH: Final = 40.0
GRID: Final = 4
GRID_STEP: Final = 10.0
OUTLINE: Final = "#1e1e1e"
GHOST: Final = "#bbbbbb"
STROKE: Final = 1.0
ACCENT: Final = "crimson"
PREVIEW_FONT: Final = "Helvetica, Arial, 'DejaVu Sans', sans-serif"
LABEL_SIZE: Final = 10.0
CARD_TEXT: Final = 7.5
"""Font size of the text on a catalog card (an ICC profile's), drawn at full size on the sheet."""
HEADING_SIZE: Final = 16.0
EASE_BOX: Final = 100.0
EASE_PLOT_SAMPLES: Final = 64
RULER_MIN: Final = 20.0
RULER_MAX: Final = 400.0
RULER_TICKS: Final = 10
ARC_RADIUS: Final = 40.0
CHIP: Final = 20.0
SHEET_CELL: Final = 84.0
SHEET_SAMPLE: Final = 56.0
SHEET_COLUMNS: Final = 6
SHEET_GAP: Final = 4.0
"""Space kept between neighbouring cells of a catalog sheet, so names and cards never touch."""
SHEET_LABEL_MIN: Final = 0.85
"""Smallest share of its size a catalog name shrinks to before it breaks onto two lines or is shortened."""
SHEET_CARD_KINDS: Final = frozenset({"profile"})
"""Catalog kinds whose sample is a card of text: drawn at full size across the cell instead of scaled down."""
ELLIPSIS: Final = "\u2026"
SHEET_LIMIT: Final = 36
SHEET_TEXT: Final = "text"
"""Theme role that colors a catalog sheet's heading and names, so the sheet reads on a dark page too."""
SPECIMEN_TEXT: Final = "The quick brown fox jumps over the lazy dog"
SPECIMEN_FACES: Final = 8
SAMPLE_SIZE: Final = 80.0
SAMPLE_FRAME: Final = 100.0
"""Side of the square a shape's registered sample draws it in, from the origin."""
SAMPLE_REACH: Final = 0.4
"""Size of a shape without a sample, as a share of that square: ``shape(50, 50, 40)``."""
STROKED_ROLES: Final = frozenset({"line", "grid", "arrow.line"})
"""Shape roles drawn as lines: their previews and ``vecscript draw`` stroke them instead of filling."""
PAGE_PREVIEW: Final = 120.0
PICTURE_BOX: Final = 120.0
HIGHLIGHT: Final = "#ffd166"
METRICS_EM: Final = 120.0
METRICS_WIDTH: Final = 160.0
METRICS_SAMPLE: Final = "Hxgd"
TIMELINE_WIDTH: Final = 160.0
TIMELINE_ROW: Final = 14.0
TIMELINE_ROWS: Final = 8
TIMELINE_HORIZON: Final = 60.0
ASPECT_VIEWPORT: Final = (90.0, 50.0)
ASPECT_CONTENT: Final = 40.0
CORNER_RAY: Final = 40.0
GUIDE_STROKE: Final = "#3f51b5"

TEXT_TABLE = str.maketrans({"&": "&amp;", "<": "&lt;", ">": "&gt;"})
ATTRIBUTE_TABLE = str.maketrans(
    {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "\n": "&#10;",
        "\r": "&#13;",
        "\t": "&#9;",
    }
)

NON_CONTENT: Final = frozenset({"defs", "style", "title", "desc", "metadata", "namedview"})

PAGE_BACKGROUND_KEY: Final = "data-vecscript-background"
"""The attribute marking a document's :attr:`~vecscript.Document.background` rect, so it is found again on reopen."""
PAGE_BACKGROUND_ROLE: Final = "background"
"""The theme role ``Document(background=True)`` paints the page with."""

BOLD_WEIGHT: Final = 700
DEFAULT_FAMILY: Final = "sans-serif"
FONT_CACHE: Final = 64
GENERIC_FAMILIES: Final = frozenset({"serif", "sans-serif", "monospace", "cursive", "fantasy"})
GLYPH_CACHE: Final = 8192
NORMAL_WEIGHT: Final = 400
NORMAL_WIDTH: Final = 5
CJK_START: Final = 0xA800
COMPLEX_SCRIPT_START: Final = 0x0590
EMOJI_START: Final = 0x1F000
EMOJI_END: Final = 0x1FBFF
EMOJI_JOINERS: Final = frozenset({chr(0x200D), chr(0xFE0F), chr(0x20E3)})
EMOJI_MODIFIERS: Final = (0x1F3FB, 0x1F3FF)
EMOJI_PROBE: Final = "\U0001f600"
EMOJI_PRESENTATION: Final = (
    (0x231A, 0x231B), (0x23E9, 0x23EC), (0x23F0, 0x23F0), (0x23F3, 0x23F3), (0x25FD, 0x25FE), (0x2614, 0x2615),
    (0x2648, 0x2653), (0x267F, 0x267F), (0x2693, 0x2693), (0x26A1, 0x26A1), (0x26AA, 0x26AB), (0x26BD, 0x26BE),
    (0x26C4, 0x26C5), (0x26CE, 0x26CE), (0x26D4, 0x26D4), (0x26EA, 0x26EA), (0x26F2, 0x26F3), (0x26F5, 0x26F5),
    (0x26FA, 0x26FA), (0x26FD, 0x26FD), (0x2705, 0x2705), (0x270A, 0x270B), (0x2728, 0x2728), (0x274C, 0x274C),
    (0x274E, 0x274E), (0x2753, 0x2755), (0x2757, 0x2757), (0x2795, 0x2797), (0x27B0, 0x27B0), (0x27BF, 0x27BF),
    (0x2B1B, 0x2B1C), (0x2B50, 0x2B50), (0x2B55, 0x2B55), (0x1F004, 0x1F004), (0x1F0CF, 0x1F0CF),
    (0x1F18E, 0x1F18E), (0x1F191, 0x1F19A), (0x1F1E6, 0x1F1FF), (0x1F201, 0x1F201), (0x1F21A, 0x1F21A),
    (0x1F22F, 0x1F22F), (0x1F232, 0x1F236), (0x1F238, 0x1F23A), (0x1F250, 0x1F251), (0x1F300, 0x1F320),
    (0x1F32D, 0x1F335), (0x1F337, 0x1F37C), (0x1F37E, 0x1F393), (0x1F3A0, 0x1F3CA), (0x1F3CF, 0x1F3D3),
    (0x1F3E0, 0x1F3F0), (0x1F3F4, 0x1F3F4), (0x1F3F8, 0x1F43E), (0x1F440, 0x1F440), (0x1F442, 0x1F4FC),
    (0x1F4FF, 0x1F53D), (0x1F54B, 0x1F54E), (0x1F550, 0x1F567), (0x1F57A, 0x1F57A), (0x1F595, 0x1F596),
    (0x1F5A4, 0x1F5A4), (0x1F5FB, 0x1F64F), (0x1F680, 0x1F6C5), (0x1F6CC, 0x1F6CC), (0x1F6D0, 0x1F6D2),
    (0x1F6D5, 0x1F6D7), (0x1F6DC, 0x1F6DF), (0x1F6EB, 0x1F6EC), (0x1F6F4, 0x1F6FC), (0x1F7E0, 0x1F7EB),
    (0x1F7F0, 0x1F7F0), (0x1F90C, 0x1F93A), (0x1F93C, 0x1F945), (0x1F947, 0x1F9FF), (0x1FA70, 0x1FA7C),
    (0x1FA80, 0x1FA89), (0x1FA8F, 0x1FAC6), (0x1FACE, 0x1FADC), (0x1FADF, 0x1FAE9), (0x1FAF0, 0x1FAF8),
)
"""Code point ranges shown as emoji by default (Unicode 16 ``Emoji_Presentation``): a color emoji font draws
them even when the text font has a plain glyph, as browsers do."""
EMOJI_SCRIPT: Final = "und-Zsye"
"""The BCP 47 tag that asks the system font matching for emoji presentation."""
EMOJI_PIXELS_PER_EM: Final = 72
EMOJI_CELL_LEVELS: Final = 16
COLOR_GLYPH_TABLES: Final = ("COLR", "sbix", "CBDT", "SVG ")
UNSHAPED_EMOJI_BITMAP: Final = ("their font draws them as bitmaps; a vector emoji font such as "
                                "vs.fonts.emoji_font() draws them as shapes")
"""Why outlines leave out emoji of a bitmap font (``sbix``, ``CBDT``); the loss lists the fonts."""
UNSHAPED_EMOJI_NO_FONTTOOLS: Final = "drawing them as shapes needs fontTools: pip install 'vecscript[fonts]'"
"""Why outlines leave out emoji when fontTools is not installed."""
LATIN_EXTENDED_ADDITIONAL: Final = 0x1E00
DEFAULT_MITER_LIMIT: Final = 4.0
ANCHOR_SHIFT: Final = {"start": 0.0, "middle": 0.5, "end": 1.0}
RTL_ANCHORS: Final = {"start": "end", "end": "start"}
CONTAINERS: Final = frozenset({"svg", "g", "a", "switch"})
NOT_RENDERED: Final = frozenset({"defs", "clipPath", "mask", "pattern", "marker", "symbol", "linearGradient",
                                 "radialGradient", "filter", "title", "desc", "metadata", "style", "font",
                                 "font-face", "glyph", "missing-glyph"})
LINK_CACHE: Final = 64
VIEWPORT_FALLBACK: Final = 300.0
SVG_DATA_URI: Final = "data:image/svg+xml"
DATA_URI: Final = "data:"
VISIBILITY: Final = "visibility"
LINKED_OVERSAMPLE: Final = 2.0
PAINT_ORDER: Final = "paint-order"
PAINT_ORDER_DEFAULT: Final = ("fill", "stroke", "markers")
PAINT_ORDER_GROUP: Final = ("id", "transform", "opacity", "clip-path", "mask", "filter")
"""Attributes a shape split by ``paint-order`` hands to the group holding its two layers."""
EXTERNAL_ID_PREFIX: Final = "vecscript-external-"
NESTED_VIEWPORT_ID: Final = "vecscript-svg-viewport-"
IMAGE_CLIP_ID: Final = "vecscript-image-clip-"
CLIP_RECT_RE: Final = re.compile(
    r"rect\(\s*([-\d.]+(?:px)?|auto)\s*,?\s*([-\d.]+(?:px)?|auto)\s*,?\s*([-\d.]+(?:px)?|auto)\s*,?\s*"
    r"([-\d.]+(?:px)?|auto)\s*\)")
"""The CSS ``clip`` property's ``rect(top, right, bottom, left)``, commas optional."""
LINEAR_RGB: Final = "linearRGB"
LINEAR_STOP_STEPS: Final = 16
SPREAD_PERIODS_MAX: Final = 4096
"""The most periods a reflecting or repeating gradient is unrolled into before it is left to the renderer."""
SRGB_GAMMA: Final = 2.4
SRGB_LINEAR_SLOPE: Final = 12.92
SRGB_OFFSET: Final = 0.055
SRGB_THRESHOLD: Final = 0.04045
URL_REFERENCE_RE: Final = re.compile(r"url\(\s*['\"]?#([^)'\"\s]+)")
PRIMITIVE_PREFIX: Final = "fe"
BASE64_SUFFIX: Final = ";base64"
GZIP_MAGIC: Final = b"\x1f\x8b"
VIEWPORT_AXES: Final = {"x": 0, "y": 1, "width": 0, "height": 1}
TILE_OFFSETS: Final = frozenset({"x", "y"})
TILE_COPY_SUFFIX: Final = "-vecscript-tile-"
USER_SPACE: Final = "userSpaceOnUse"

CLOCK_RE: Final = re.compile(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:\.\d+)?)\s*$")
EPSILON: Final = 1e-9
NUMBER_RE: Final = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
SECONDS_PER_HOUR: Final = 3600.0
SECONDS_PER_MINUTE: Final = 60.0
TIME_SCALE: Final = {"ms": 0.001, "s": 1.0, "min": 60.0, "h": 3600.0, None: 1.0}
TIMECOUNT_RE: Final = re.compile(r"^\s*([+-]?\d*\.?\d+)\s*(ms|s|min|h)?\s*$")

DEFAULT_MITER: Final = 4.0
NONE: Final = "none"
DROPPED_EFFECTS: Final = {"mask": ("mask",), "filter": ("filter",)}
EFFECT_FREE: Final = frozenset({"defs", "pattern", "clipPath", "mask", "marker", "symbol", "filter"})
"""Containers whose children are not drawn in place, so an effect inside them is not turned into a picture."""
MARKER_PROPERTIES: Final = ("marker-start", "marker-mid", "marker-end")
ARROW_HEAD_ROLE: Final = "arrow.head"
"""The theme role of the arrow marker presets' heads."""
MARKER_DEFAULT_SIZE: Final = 3.0
HEAD_OUTLINES: Final = {
    "triangle": ((0.0, 0.0), (1.0, 0.5), (0.0, 1.0)),
    "arrow": ((0.0, 0.0), (1.0, 0.5), (0.0, 1.0), (0.0, 0.75), (0.5, 0.5), (0.0, 0.25)),
    "diamond": ((0.5, 0.0), (1.0, 0.5), (0.5, 1.0), (0.0, 0.5)),
}
"""Polygon markers, as corners in their ``viewBox`` scaled to a unit square, and the line end each one is."""
HEAD_ENDS: Final = frozenset({"triangle", "arrow"})
"""Line ends that point along the line, so a marker must turn with it (backwards at the start) to be one."""
HEAD_TOLERANCE: Final = 1e-3
"""Largest difference, as a share of the ``viewBox``, between a marker's corner and a line end's."""
AUTO_ORIENTS: Final = frozenset({"auto", "auto-start-reverse"})
"""The ``orient`` values of a marker that turns with its line."""
MARKER_SHORTHAND: Final = "marker"
MARKER_CLIP_ID: Final = "vecscript-marker-viewport-"
PLACED_MARKER: Final = "_placed_marker"
"""Set on each placed marker copy of a render copy: the marked shape, the marker property and the ``<marker>``."""
MARKABLE: Final = frozenset({"path", "line", "polyline", "polygon"})
MARKER_FREE: Final = frozenset({"marker", "defs", "clipPath", "mask", "pattern", "symbol"})
MARKED_TOGETHER: Final = ("filter", "opacity", "mask", "clip-path")
"""Properties that act on a shape and its markers as one picture, so they move to a group around both."""
URL_OPEN: Final = "url(#"
CURRENT_COLOR: Final = "currentColor"
INHERIT: Final = "inherit"
XLINK_HREF: Final = "xlink:href"
GRADIENT_TAGS: Final = frozenset({"linearGradient", "radialGradient"})
PAINT_PROPERTIES: Final = ("fill", "stroke")
_GRADIENT_COMMON: Final = ("gradientUnits", "gradientTransform", "spreadMethod")
SERVER_ATTRIBUTES: Final = {
    "linearGradient": (*_GRADIENT_COMMON, "x1", "y1", "x2", "y2"),
    "radialGradient": (*_GRADIENT_COMMON, "cx", "cy", "r", "fx", "fy"),
    "pattern": ("patternUnits", "patternContentUnits", "patternTransform", "x", "y", "width", "height", "viewBox",
                "preserveAspectRatio"),
}
OBJECT_BOUNDING_BOX: Final = "objectBoundingBox"
URL_PREFIX: Final = "url("
SERVER_UNITS: Final = {"linearGradient": "gradientUnits", "radialGradient": "gradientUnits", "pattern": "patternUnits"}
COLOR_PROPERTIES: Final = frozenset({"fill", "stroke", "stop-color", "flood-color", "lighting-color"})
COLOR_OPACITIES: Final = {"fill": "fill-opacity", "stroke": "stroke-opacity", "stop-color": "stop-opacity",
                          "flood-color": "flood-opacity"}
"""The opacity property that carries the alpha of each color property on a render copy."""
LEGACY_COLOR_RE: Final = re.compile(r"^(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}|rgb\(\s*[\d.%]+\s*,\s*[\d.%]+\s*,\s*[\d.%]+\s*\))$")
"""Color syntaxes every SVG 1.1 renderer reads: short and long hex and comma ``rgb()``. Color keywords are
written as hex too, since renderers know different keyword lists (skia lacks ``lightgray``)."""
PERCENT: Final = 100.0
DEFAULT_SIZE: Final = 16.0
NO_DECORATION: Final = ("", "none")
DECORATION_LINES: Final = frozenset({"underline", "overline", "line-through"})
"""``text-decoration`` values that draw nothing."""

TEXT_EFFECTS: Final = ("filter", "mask")
"""Attributes that keep text from being drawn as real glyphs."""

HIDDEN_VISIBILITY: Final = frozenset({"hidden", "collapse"})
"""``visibility`` values that leave an element unpainted (it still takes its place)."""

JOIN_TOLERANCE: Final = 0.01
CLOSED_TOLERANCE: Final = 1e-6
"""How near a subpath's end must come to its start, in user units, to count as closed without ``Z``."""
CUTTERS: Final = ("print-then-cut", "cut-only")
"""The cutting-machine files the SVG writer makes (``cutter=``): printed art with cut lines, or cut lines alone."""
CUTTER_DPI: Final = 300.0
"""Resolution of the pictures a print-then-cut file draws filters and masks as: print quality."""
PRINT_THEN_CUT_INCHES: Final = (9.25, 6.75)
"""The largest piece Cricut Design Space prints then cuts, long side and short side, in inches."""
CUT_BACKING: Final = "#ffffff"
"""The fill of a print-then-cut piece's cut path, under its art: paper white, so the piece's outline is the cut."""
CUT_INK: Final = "#000000"
"""The paint of cut and draw lines in a cut-only file."""
CUT_LINE_MM: Final = 0.25
"""Width of the lines a cut-only file strokes (open cut lines, draw lines), in millimeters."""
PIECE_ID: Final = "piece-{}"
"""The ``id`` of a print-then-cut piece's group, numbered from 1."""
CUT_ID: Final = "cut-{}"
"""The ``id`` of a piece's cut path, numbered from 1."""
DRAW_ID: Final = "draw"
"""The ``id`` of the group holding a cut-only file's draw lines."""
CUT_FIT_TOLERANCE: Final = 0.5
"""How far, in CSS pixels, art may reach past its cut line's box and still count as inside it."""
METRIC_UNITS: Final = frozenset({"mm", "cm", "q"})
"""Units of a document width that make a cutter file metric (millimeters); any other is written in inches."""

CHANNEL_MAX: Final = 255
RGBA_CHANNELS: Final = 4

FONT_WEIGHTS: Final = {"normal": 400, "bold": 700, "bolder": 700, "lighter": 300}
FONT_SIZE_KEYWORDS: Final = {"xx-small": 9.0, "x-small": 10.0, "small": 13.0, "medium": 16.0, "large": 18.0,
                             "x-large": 24.0, "xx-large": 32.0, "smaller": 13.0, "larger": 19.0}

BLINK_VALUES: Final = "1;0;1"
BOUNCE_HEIGHT: Final = 20.0
BOUNCE_TIMES: Final = (0.0, 0.25, 0.5, 0.65, 0.8, 0.9, 1.0)
BOUNCE_VALUES: Final = (0.0, 1.0, 0.0, 0.45, 0.0, 0.15, 0.0)
CREATE_DRAW_SHARE: Final = 0.6
DEFAULT_DURATION: Final = 1.0
FOREVER: Final = "indefinite"
PULSE_SCALE: Final = 1.1
PRESS_DEPTH: Final = 3.0
SHAKE_DISTANCE: Final = 4.0
SHAKE_STEPS: Final = 6
WRITE_LAG: Final = 0.35
SIDES: Final = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "top": (0.0, -1.0), "bottom": (0.0, 1.0)}

FULL_TURN: Final = 360.0
SLIDE_DISTANCE: Final = 100.0
"""How far ``slide_in`` arrives from and ``slide_out`` leaves to, in user units."""
DRIFT_DISTANCE: Final = 24.0
"""How far ``drift_in`` and ``drift_out`` glide while they fade, in user units."""
ZOOM_SCALE: Final = 0.5
"""The size ``zoom_in`` starts from and ``zoom_out`` ends at, as a factor."""
POP_OVERSHOOT: Final = 1.15
"""How far past full size ``pop_in`` and ``pop_out`` swell, as a factor."""
HEARTBEAT_SCALE: Final = 1.15
"""How far each of the two beats of ``heartbeat`` swells, as a factor."""
WOBBLE_ANGLE: Final = 12.0
"""The first and widest turn of ``wobble``, in degrees."""
WOBBLE_STEPS: Final = (0.0, -1.0, 0.8, -0.6, 0.4, -0.2, 0.0)
"""The turns of ``wobble`` as fractions of its angle: shrinking swings either way."""
SWING_ANGLE: Final = 15.0
"""The first and widest swing of ``swing``, in degrees."""
SWING_STEPS: Final = (0.0, 1.0, -2 / 3, 1 / 3, -1 / 6, 0.0)
"""The swings of ``swing`` as fractions of its angle, like a pendulum coming to rest."""
JELLO_ANGLE: Final = 12.0
"""The first and widest skew of ``jello``, in degrees."""
JELLO_STEPS: Final = (0.0, -1.0, 0.5, -0.25, 0.125, -0.0625, 0.0)
"""The skews of ``jello`` as fractions of its angle, each half the last."""
RUBBER_AMOUNT: Final = 0.25
"""How much ``rubber_band`` stretches one way and squeezes the other at first, as a fraction of the size."""
RUBBER_STEPS: Final = (0.0, 1.0, -1.0, 0.6, -0.2, 0.2, 0.0)
"""The stretches of ``rubber_band`` as fractions of its amount: wider and flatter, then taller, settling."""
LEVITATE_HEIGHT: Final = 6.0
"""How high ``levitate`` floats above where the element rests, in user units."""
LEVITATE_SAMPLES: Final = 12
"""Keyframes of one ``levitate`` rise and fall, sampled from a sine so the float eases at both ends."""
LEVITATE_PERIOD: Final = 3.0
"""The default length of one ``levitate`` float, as a multiple of the theme's motion duration."""

EASE_CURVES: Final = {"linear": (0.0, 0.0, 1.0, 1.0), "ease": (0.25, 0.1, 0.25, 1.0),
                      "ease-in": (0.42, 0.0, 1.0, 1.0), "ease-out": (0.0, 0.0, 0.58, 1.0),
                      "ease-in-out": (0.42, 0.0, 0.58, 1.0)}
EASE_NEWTON_STEPS: Final = 8
EASE_BISECTIONS: Final = 48
EASE_GRID: Final = 256
EASE_SAMPLES: Final = (24, 60)
EASE_BEND_SAMPLES: Final = 6.0

MAX_SEGMENTS: Final = 512
LAYER_SEPARATOR: Final = "/"

DOT: Final = "dot"
MERMAID: Final = "mmdc"
LATEX: Final = "latex"
DVISVGM: Final = "dvisvgm"
TIMEOUT_SECONDS: Final = 60
"""Seconds an external diagram or math tool may run before it is stopped, unless set otherwise."""
TIMEOUT_VARIABLE: Final = "VECSCRIPT_TOOL_TIMEOUT"
"""Environment variable with the seconds external tools may run, for every call that does not pass ``timeout=``."""
ENGINES: Final = ("auto", "tex", "ziamath", "mathtext")
LATEX_TEMPLATE: Final = (r"\documentclass[preview,border=0pt]{{standalone}}" "\n"
                         r"\usepackage{{amsmath,amssymb}}" "\n"
                         r"\begin{{document}}" "\n{body}\n" r"\end{{document}}" "\n")
ZIAMATH_SIZE: Final = 10.0
TEX_SIZE: Final = 10.0
EQUATION_SIZE: Final = 10.0
"""The text size every engine sets an equation at before ``font_size=`` scales it."""
EQUATION_ROLE: Final = "text"
"""Theme role of an equation, so unstyled formulas take the theme's text color like text does."""
LATEX_SOURCE: Final = "data-latex"
MATH_SIZE: Final = "data-math-size"
MATHML_SOURCE: Final = "data-mathml"
ID_REFERENCE_RE: Final = re.compile(r"#([A-Za-z_][\w.:-]*)")
"""An id reference (``#name``) inside an ``href`` or ``url(...)`` value."""
ENVIRONMENT_RE: Final = re.compile(r"\\begin\{([^}]+)\}")
"""The name of every ``\\begin{...}`` environment in a LaTeX source."""
TEX_DISPLAY_ENVIRONMENTS: Final = frozenset({
    "equation", "equation*", "align", "align*", "gather", "gather*", "multline", "multline*", "flalign", "flalign*",
    "alignat", "alignat*", "eqnarray", "eqnarray*", "displaymath"})
"""LaTeX environments that start math mode themselves, so TeX gets them without ``$...$``."""
ZIAMATH_ENVIRONMENTS: Final = frozenset({
    "equation", "equation*", "align", "align*", "aligned", "gather", "gather*", "gathered", "multline", "multline*",
    "split", "cases", "matrix", "pmatrix", "bmatrix", "Bmatrix", "vmatrix", "Vmatrix", "smallmatrix", "array"})
"""LaTeX environments Ziamath typesets (checked by rendering each one); mathtext typesets none."""
ASCIIMATH_SOURCE: Final = "data-asciimath"
MATH_FAMILY: Final = "vecscript-math-{digest}"
"""The ``@font-face`` family of an embedded math font subset, named by a digest of its bytes."""
MATH_FONT_FORMAT: Final = "truetype"
MATH_ROLE: Final = "img"
"""The ARIA role of an equation group, read as one image labeled by its source."""
MATHTEXT_SIZE: Final = 10.0
DISPLAY_SCALE: Final = 1.2
MPL_MOVETO: Final = 1
MPL_LINETO: Final = 2
MPL_CURVE3: Final = 3
MPL_CURVE4: Final = 4
MPL_CLOSE: Final = 79
USE_GEOMETRY: Final = frozenset({"x", "y", "width", "height", "xlink:href", "href", "transform", "id"})
USE_NESTING: Final = 16
VISIBLE_OVERFLOW: Final = frozenset({"visible", "auto"})
SYNCBASE_RE: Final = re.compile(r"^\s*([^\s.;+-][^;]*?)\.(begin|end)\s*(?:([+-])\s*(\S.*?))?\s*$")
SYNC_DEPTH: Final = 32
INTERVAL_LIMIT: Final = 1000
"""The most intervals of one animation evaluated (a begin list that loops on its own end repeats forever)."""
SVG_VIEW_RE: Final = re.compile(r"svgView\((.*)\)")
"""An SVG view specification fragment (``#svgView(viewBox(0,0,10,10))``); group 1 holds its parts."""
SVG_VIEW_PART_RE: Final = re.compile(r"(\w+)\(((?:[^()]|\([^()]*\))*)\)")
"""One part of an SVG view specification (``viewBox(0,0,10,10)``, ``transform(rotate(20))``)."""
EVENTBASE_RE: Final = re.compile(
    r"^\s*(?:([^\s;+-][^;]*?)\.)?(accessKey\(.\)|[A-Za-z][\w-]*)\s*(?:([+-])\s*(\S.*?))?\s*$")
"""A SMIL event begin: ``click``, ``button.mouseover+1s`` or ``accessKey(a)``; groups are the source id, the event,
the offset sign and the offset."""
EVENT_SEQUENCES: Final = {"click": ("mousedown", "mouseup", "click", "DOMActivate", "activate"),
                          "focusin": ("focusin", "DOMFocusIn"), "focusout": ("focusout", "DOMFocusOut")}
"""The events a viewer raises for one user action: a click presses, releases, clicks and activates."""
ACTIVATE: Final = "DOMActivate"
"""The event that follows a link."""
MOUSE_OVER: Final = "mouseover"
MOUSE_OUT: Final = "mouseout"
ANIMATED_DEFAULTS: Final = {
    "fill": "black", "stroke": "none", "color": "black", "opacity": "1", "fill-opacity": "1", "stroke-opacity": "1",
    "stroke-width": "1", "stop-color": "black", "stop-opacity": "1", "flood-color": "black", "flood-opacity": "1",
    "lighting-color": "white", "x": "0", "y": "0", "cx": "0", "cy": "0", "dx": "0", "dy": "0", "x1": "0",
    "y1": "0", "x2": "0", "y2": "0", "stroke-dashoffset": "0", "font-size": "16",
}
RENDER_LANGUAGE: Final = "en"
FEATURE_PREFIX: Final = "http://www.w3.org/TR/SVG11/feature#"
SCOPE_SPECIFICITY: Final = 2
"""How many times a scope's class repeats in its rules, so they outrank every document-wide role rule (the
notebook host rules included, which carry a type and a class)."""
SUGGESTIONS: Final = 3
SUGGESTION_CUTOFF: Final = 0.6
"""How alike (0-1) a name must be to one that exists to be offered as a "did you mean"."""
SUGGESTION_DEPTH_SHARE: Final = 0.8
"""The share of its likeness a dotted name keeps for each level of depth it differs by (``labl`` and ``map.label``)."""
MEMBER_HINTS: Final = {"text": "text_content"}
"""Names people reach for, mapped to the member that does the job; the unknown-attribute message names it."""
METHOD_HINTS: Final = {"move_to": "place", "move": "place", "set_position": "place", "move_by": "translate"}
"""Method names people reach for on elements, mapped to the method that does it; the unknown-attribute message names it."""
LIST_ALL_NAMES: Final = 12
"""A registry with at most this many names lists them all in its unknown-name message; a larger one lists this
many and says how many there are."""
ELEVATION_ROLES: Final = {"card": 1, "raised": 2, "overlay": 3}
"""Theme elevation roles (a layout's ``shadow=``) and the ``elevation`` filter level each floats at."""
UI_TONES: Final = MappingProxyType({"neutral": "muted", "primary": "primary", "info": "secondary", "success": "success",
                                    "warning": "warning", "error": "error"})
"""The tones of the interface components (``vs.ui``) and the palette color of each (``ui.<tone>`` roles)."""
ROLE_FILTER_KEY: Final = "_role_filter"
"""Marks, while a document is written, an element whose ``filter`` its role's effect set."""
RESHAPED_KEY: Final = "_role_reshaped"
"""Holds on the root, while a document is written, the role classes whose shapes a role path effect redrew."""
ENTRY_POINT_PREFIX: Final = "vecscript."
INTERPOLATOR_LIBRARY: Final = "vecscript.library.interpolators"
CONVERTER_LIBRARY: Final = "vecscript._document.converters"
"""The module that registers the built-in converters of ``vs.registry.converter``."""
SHAPE_3D_LIBRARY: Final = "vecscript.library.scene3d.mesh.primitives"
"""The module that registers the built-in mesh primitives of ``vs.registry.shape3d``."""
FONT_LIBRARY: Final = "vecscript.ops.typeface"
"""The module whose ``_bundled_typeface()`` makes the built-in family of ``vs.registry.font``."""
MATERIAL_LIBRARY: Final = "vecscript.library.scene3d.materials"
MESH_FORMAT_LIBRARY: Final = "vecscript.library.scene3d.formats"
"""The module that registers the built-in 3D model file formats of ``vs.registry.mesh_format``."""
MAP_PROVIDER_LIBRARY: Final = "vecscript.library.geo._osm_provider"
"""The module that registers the built-in map data provider of ``vs.registry.map_provider``."""
RENDERER_3D_LIBRARY: Final = "vecscript.library.scene3d.renderers"
"""The module that registers the built-in 3D renderers of ``vs.registry.renderer3d``."""
OPS_PROVIDERS: Final = MappingProxyType({"boolean": "vecscript.ops.boolean", "offset": "vecscript.ops.offset",
                                         "silhouette": "vecscript.ops.silhouette",
                                         "css_filters": "vecscript.ops._filters._css_functions"})
"""The ops module behind each element method or render step that a lower layer reaches by name (DESIGN/structure.md rule 5)."""
"""The module that registers the built-in materials of ``vs.registry.material``."""
FILTER_LIBRARY: Final = "vecscript.library.filters"
PATH_EFFECT_LIBRARY: Final = "vecscript.library.path_effects"
LAZY_PATTERNS: Final = ("vecscript.library.patterns._tiling", "vecscript.library.patterns._textures")
"""The modules registering the built-in patterns that load on the first lookup, not with ``vs.patterns``."""
LAZY_GRADIENTS: Final = ("vecscript.library.gradients._scenes",)
"""The modules registering the built-in gradients that load on the first lookup, not with ``vs.gradients``."""
LAZY_MARKERS: Final = ("vecscript.library.markers._diagram",)
"""The modules registering the built-in markers that load on the first lookup, not with ``vs.markers``."""
LAZY_SHAPES: Final = ("vecscript.library.paths._figures",)
"""The modules registering the built-in shapes that load on the first lookup, not with ``vs.paths``."""
"""The module that registers the built-in path effects of ``vs.registry.path_effect``."""
COLOR_GLYPH_PROVIDER: Final = "vecscript.ops._text_ops"
"""The module that draws color glyphs as shapes (``color_group``, ``emoji_layers``) for model and base code,
imported when a text with emoji is drawn so."""
MOTION_HELPERS: Final = frozenset({"pipe", "stagger", "element", "on", "tween"})
WIPE_SIDES: Final = ("left", "right", "top", "bottom", "center")
"""Where ``Motion.wipe`` starts its reveal: a side, or the center (a growing circle)."""
WIPE_PAD: Final = 0.01
WIPE_MASK: Final = "_wipe_mask"
"""Set on the mask of a soft wipe, so a later wipe of the same element narrows it instead of replacing it."""
"""Share of its size a soft wipe reaches past the element, so anti-aliased edges are covered."""
STAGGER_UNITS: Final = ("child", "letter", "word", "line", "subpath")
"""What ``Motion.stagger(by=)`` steps through: child elements, the letters, words or lines of text, or the
subpaths of paths."""

PAGE_LENGTH_DIGITS: Final = 9
"""Decimal places kept when a length converts to user units of a physically sized page."""

ID_ATTRIBUTE_RE: Final = re.compile(r'(?<![\w-])id="([^"]+)"')
"""An ``id`` attribute in serialized markup; group 1 is the id."""
TIMING_ATTRIBUTE_RE: Final = re.compile(r'(?<![\w-])(begin|end)="([^"]*)"')
"""A SMIL ``begin`` or ``end`` attribute; group 2 is its value (may name other elements' ids)."""

FOLLOWERS: Final = "_followers"
"""Where a parentless element keeps the elements that join its parent right after it (isolated text layers)."""
MARKER_STROKES: Final = 5.0
"""Width of a marker in stroke widths when none is given (the presets' and an element's made into one)."""
SAME_DEFINITION: Final = "_same_definition"
"""On a definition taken as another: the equal one already in a document that stands in for it, or the source of a
document's copy of a definition shared with another document. References to either compare equal."""
DEFINITION_KEY: Final = "_definition_key"
"""On a definition: what it draws, so one equal definition already in a document stands in for it (an icon's symbol)."""
LINK_WRAPPER: Final = "_link_wrapper"
"""Marks the ``<a>`` that ``link`` put around a parentless element, so adding the element adds the link."""
ISOLATED_LAYERS: Final = "_isolated_layers"
ISOLATION_HIDE: Final = "_isolation_hide"
"""Set on a ``visibility="hidden"`` span that hides characters shown by their isolated copy, not by the author."""
PART_LAYER: Final = "_part_layer"
"""Set on the small ``<text>`` holding one letter, word or line of a staggered text."""
"""Where a text keeps the layer each isolated ``[start, stop)`` range moved onto, so later calls reuse it."""
HOVER_STYLE: Final = "_hover_style"
DEFAULT_ROLE: Final = "_default_role"
"""Set by a shape preset on what it builds: its role's class and the paint it wrote with it, which ``as_role`` replaces."""
ANIMATION_TAGS: Final = frozenset({"animate", "animateColor", "animateMotion", "animateTransform", "set"})
"""Tags of the SMIL animation elements."""
"""Where an element keeps the properties ``interact.hover`` gave it (SVG names to value text)."""
HOVER_SHEET_ID: Final = "vecscript-hover"
"""Id of the ``<style>`` holding the ``:hover`` rules while a document is written."""
BUILTIN_EVENTS: Final = {
    "click": "click", "hover": "mouseover", "enter": "mouseover", "leave": "mouseout", "press": "mousedown", "release": "mouseup",
    "focus": "focusin", "blur": "focusout", "double_click": "dblclick",
    **{name: name for name in ("mousedown", "mouseup", "mouseover", "mousemove", "mouseout", "focusin", "focusout",
                               "activate", "DOMActivate", "DOMFocusIn", "DOMFocusOut", "load", "SVGLoad", "dblclick",
                               "mouseenter", "mouseleave")},
}
"""The built-in entries of ``vs.registry.event``: each name and the event (SMIL ``begin`` token) it starts on.

All are SVG 1.1 events except ``dblclick``, ``mouseenter`` and ``mouseleave``, DOM events that browsers start SMIL
on too; ``mouseenter`` and ``mouseleave``, unlike ``mouseover`` and ``mouseout``, ignore the pointer moving between
an element's children."""
BUILTIN_EVENT_BACKS: Final = {"hover": "mouseout"}
"""The built-in events that play back: each name and the SVG 1.1 event that reverses its animations."""
KEY_TIME_DIGITS: Final = 10
"""Decimals of a key time written for a hold, whose first keyframes sit far below 1."""
PLAY_BACK_HOLD: Final = 3600.0
"""Seconds an additive animation played back on an event keeps its end value while waiting for that event,
so a hover-started move holds until the pointer leaves."""
NOTEBOOK_SCOPE_RE: Final = re.compile(r"\As[0-9a-f]{6}_")
"""The prefix notebook outputs give ids and role classes (``s1a2b3c_role-title``) so drawings on one page stay apart; "_" because SMIL event timing (``begin="id.click"``) breaks on ids with "-" in browsers."""
NOTEBOOK_FILTER_CLASS_RE: Final = re.compile(r"\As[0-9a-f]{6}_filtered-\d+\Z")
"""The class a notebook output moves an element's ``filter`` reference into."""
INLINE_STYLE: Final = "display:inline-block;max-width:100%;overflow:auto;line-height:0"
SCRUB_TRACK: Final = "data-scrub-track"
"""Marks a scrub knob (``el.interact.scrub``): ``#id`` of its track. The other ``data-scrub-*`` attributes hold
the rest of its settings, so copies, notebook outputs (which rename ids) and reopened files keep the scrub."""
SCRUB_AXIS: Final = "data-scrub-axis"
"""``x`` or ``y``: the direction a scrub knob travels along its track."""
SCRUB_BEGIN: Final = "data-scrub-begin"
"""Seconds of the document clock at the start of a scrub track."""
SCRUB_DURATION: Final = "data-scrub-duration"
"""Seconds of the document clock a scrub track covers, from its start."""
SCRUB_STEPS: Final = "data-scrub-steps"
"""How many stops a scrub knob snaps to, both ends included; absent for a knob that moves freely."""
SCRUB_REST: Final = "data-scrub-rest"
"""Seconds an HTML page holds a scrub at when it opens; absent when the page plays from the start."""
SCRUB_LOOP: Final = "data-scrub-loop"
"""Present when what a scrub drives repeats, so the page reads the playing time modulo the track."""
SCRUB_STOP: Final = "data-scrub-stop"
"""Marks the script-free stand-in of a scrub (track segments, knob targets, sampled ``<set>`` elements): the
page script removes them and drives the clock itself."""
SCRUB_SCRIPT: Final = """<script>
(() => {
  for (const knob of document.querySelectorAll("[data-scrub-track]")) {
    if (knob.hasAttribute("data-scrub-ready")) continue;
    let root = knob.ownerSVGElement;
    while (root && root.ownerSVGElement) root = root.ownerSVGElement;
    if (!root || !root.setCurrentTime) continue;
    const track = root.querySelector(`[id="${CSS.escape(knob.getAttribute("data-scrub-track").slice(1))}"]`);
    if (!track) continue;
    knob.setAttribute("data-scrub-ready", "");
    for (const node of root.querySelectorAll("[data-scrub-stop]")) node.remove();
    const vertical = knob.getAttribute("data-scrub-axis") === "y";
    const begin = parseFloat(knob.getAttribute("data-scrub-begin"));
    const duration = parseFloat(knob.getAttribute("data-scrub-duration"));
    const steps = parseInt(knob.getAttribute("data-scrub-steps") || "0", 10);
    const loop = knob.hasAttribute("data-scrub-loop");
    const stride = steps > 1 ? 1 / (steps - 1) : 0.05;
    let share = 0, grip = 0, held = null;
    const snap = value => {
      const clamped = Math.min(Math.max(value, 0), 1);
      return steps > 1 ? Math.round(clamped * (steps - 1)) / (steps - 1) : clamped;
    };
    const seek = value => {
      share = snap(value);
      root.pauseAnimations();
      root.setCurrentTime(begin + Math.min(share * duration, duration * (1 - 1e-6)));
      knob.setAttribute("aria-valuenow", (share * duration).toFixed(3));
    };
    const now = () => {
      if (root.animationsPaused()) return share;
      const elapsed = Math.max(root.getCurrentTime() - begin, 0);
      return loop ? (elapsed % duration) / duration : Math.min(elapsed / duration, 1);
    };
    const at = event => {
      const box = track.getBoundingClientRect();
      return vertical ? (event.clientY - box.top) / box.height : (event.clientX - box.left) / box.width;
    };
    const press = (element, offset) => event => {
      event.preventDefault();
      event.stopPropagation();
      held = element;
      element.setPointerCapture(event.pointerId);
      grip = offset ? at(event) - now() : 0;
      knob.focus();
      seek(at(event) - grip);
    };
    const move = event => { if (held) seek(at(event) - grip); };
    const release = () => { held = null; };
    knob.addEventListener("pointerdown", press(knob, true));
    track.addEventListener("pointerdown", press(track, false));
    for (const element of [knob, track]) {
      element.addEventListener("pointermove", move);
      element.addEventListener("pointerup", release);
      element.addEventListener("pointercancel", release);
      element.style.touchAction = "none";
    }
    knob.style.cursor = "grab";
    track.style.cursor = "pointer";
    knob.setAttribute("tabindex", "0");
    knob.setAttribute("role", "slider");
    knob.setAttribute("aria-valuemin", "0");
    knob.setAttribute("aria-valuemax", String(duration));
    knob.setAttribute("aria-orientation", vertical ? "vertical" : "horizontal");
    knob.addEventListener("keydown", event => {
      const keys = {ArrowRight: stride, ArrowUp: stride, ArrowLeft: -stride, ArrowDown: -stride};
      if (event.key in keys) seek(now() + keys[event.key]);
      else if (event.key === "Home") seek(0);
      else if (event.key === "End") seek(1);
      else if (event.key === " " || event.key === "Enter") {
        if (root.animationsPaused()) root.unpauseAnimations();
        else root.pauseAnimations();
      } else return;
      event.preventDefault();
    });
    if (knob.hasAttribute("data-scrub-rest")) seek((parseFloat(knob.getAttribute("data-scrub-rest")) - begin) / duration);
  }
})();
</script>
"""
"""The page script of scrubs: drag the knob or press the track to set the document clock, arrow keys to step,
Space to play or pause. It reads the ``data-scrub-*`` attributes, so one fixed script serves every scrub."""
ROLE_CLASS_PREFIX: Final = "role-"
ROLE_CLASS_RE: Final = re.compile(r"([\s\".]|^)((?:role|theme)-[\w-]+)")
"""A theme role class (``role-title``) or theme scope class (``theme-dark``) in a ``class`` attribute or a CSS
selector; group 2 is the class."""

MULTI_ROWS: Final = 8
"""The most rows a several-option list shows before it scrolls, in the notebook panel and the preview form."""

COMPONENT_NS_BASE: Final = "https://wzjoriv.github.io/vecscript/ns/"
"""The vecscript namespace URI without its format version; components store their data under it."""
COMPONENT_VERSION: Final = 2
"""The component data format this vecscript writes; the namespace URI ends with it."""
COMPONENT_NS: Final = f"{COMPONENT_NS_BASE}{COMPONENT_VERSION}"
CONNECTION_START_POINT: Final = f"{{{COMPONENT_NS}}}connector-start"
"""The point name of the start's box a connector leaves from (``start=``), saved so a reopened connector keeps it."""
CONNECTION_END_POINT: Final = f"{{{COMPONENT_NS}}}connector-end"
"""The point name of the end's box a connector meets (``end=``)."""
CONNECTOR_ATTRIBUTES: Final = (CONNECTOR_TYPE, CONNECTOR_CURVATURE, CONNECTION_START, CONNECTION_END,
                               CONNECTION_START_POINT, CONNECTION_END_POINT)
COMPONENT_PREFIX: Final = "vecscript"
FORMER_NAME: Final = "svgwriter"
"""The library's name before vecscript; files written then still open."""
FORMER_NAMES: Final = ((f"https://wzjoriv.github.io/{FORMER_NAME}/ns/", COMPONENT_NS_BASE),
                       (f'{FORMER_NAME}-theme"', 'vecscript-theme"'))
"""What files written under the former name hold, and what it reads as now: the component namespace and the theme
sheet's id."""
COMPONENT_ATTRIBUTES: Final = ("component", "bases", "params", "hash")
"""The attributes a component carries, in writing order: its name, its component ancestors, its parameters, a
fingerprint of its plain content."""
SCOPE_ATTRIBUTES: Final = ("theme", "color-scheme")
"""The vecscript attributes of a theme scope (``el.theme``, ``el.color_scheme``): kept in files, never component data."""
LAYER_OPERATIONS: Final = ("cut", "draw")
"""What a cutting machine does with a layer's lines (``vs.Layer(operation=)``): cut along them or draw them with a pen."""
OPERATION_KEY: Final = f"{{{COMPONENT_NS}}}operation"
"""The attribute holding a layer's operation."""
KEPT_ATTRIBUTES: Final = (*SCOPE_ATTRIBUTES, "operation", "connector-start", "connector-end", "sheet-theme",
                          "document-theme")
"""The vecscript attributes kept in files on any element, never component data: the theme scope's, a layer's
operation, the box points a connector's ends attach at and the name of the theme a theme sheet was written in."""
SCOPE_ROLE: Final = "scope"
"""The role a theme scope's element takes while it is written: the scope's ink (``fill`` and ``color``) for the
unstyled content inside it."""
INK_ROLE: Final = "ink"
"""The role strokeless lines take while they are written: a ``stroke`` in the foreground color."""
LETTERING_ROLE: Final = "lettering"
"""The role text without a fill takes while it is written: a ``fill`` in the text color."""
SCOPE_CLASS_PREFIX: Final = "theme-"
"""The class that marks the elements of a theme scope while it is written (``theme-dark``)."""
SCOPE_THEME_KEY: Final = f"{{{COMPONENT_NS}}}theme"
"""The attribute holding an element's own theme (a theme, or its name in a parsed file)."""
SCOPE_SCHEME_KEY: Final = f"{{{COMPONENT_NS}}}color-scheme"
"""The attribute holding the side an element shows its subtree in (``"light"`` or ``"dark"``)."""
SHEET_THEME_KEY: Final = f"{{{COMPONENT_NS}}}sheet-theme"
"""The attribute of the theme ``<style>`` holding the name of the theme that wrote it, so reopening finds it."""
FILE_THEME_KEY: Final = f"{{{COMPONENT_NS}}}document-theme"
"""The root attribute naming the document's theme in a file with component data but no theme sheet."""
COMPONENT_MODULES: Final = ("vecscript.library.paths", "vecscript.library.charts", "vecscript.library.mockups",
                             "vecscript.library.code", "vecscript.library.fonts._emoji", "vecscript.library.icons",
                             "vecscript.library.ui", "vecscript.library.geo", "vecscript.model.layout",
                             "vecscript.formats.export._office._pptx_text", "vecscript.library.scene3d.view",
                             "vecscript.library.scene3d.model")
"""The modules that define the built-in components, imported when the component registry is first read. A module
move updates this one list; ``python scripts/dev.py vecscript component-names write`` and
``tests/library/test_components.py`` fail on a built-in component that registers outside it."""
COMPONENT_LIMITS: Final = {
    "params": 1 << 20,
    "depth": 32,
    "name": 256,
    "bases": 16,
    "markup": 4,
    "array": 1 << 20,
}
"""Caps on component data read from a file: parameter text length, nesting depth, name length, ancestor count,
nested element markup depth and array size."""

NEAREST_RENDERING: Final = frozenset({"pixelated", "crisp-edges", "optimizeSpeed"})
"""``image-rendering`` values that draw each image pixel as a hard square instead of blending neighbors."""
SOURCE_GRAPHIC: Final = "SourceGraphic"
DEFAULT_QUALITY: Final = 90
NEON_BLUR: Final = 3.0
CALLOUT_SHAPE: Final = "speech"
SHOUT_SPIKES: Final = 16
BOX_BLUR_SIGMA: Final = 4.0
GAUSSIAN_REACH: Final = 3
BUILD_EPOCH: Final = datetime(1980, 1, 1, tzinfo=timezone.utc)
"""The time stamped on reproducible files when ``SOURCE_DATE_EPOCH`` is not set: the earliest a zip entry can hold."""
