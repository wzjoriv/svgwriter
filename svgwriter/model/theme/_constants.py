"""
Constants for ``svgwriter.model.theme``: built-in palettes, fonts, role measures and file syntax.
"""

from __future__ import annotations

import re
from typing import Final

from ..._internal._constants import ELEVATION_ROLES, ROLE_FILTER_KEY, SCOPE_CLASS_PREFIX, SCOPE_ROLE, UI_TONES

__all__ = [
    "CODE_HIGHLIGHT_ALPHA",
    "CODE_TOKENS",
    "FRAME_CAMERA",
    "FRAME_FIELD_MIX",
    "FRAME_SELECTION_ALPHA",
    "FRAME_SIDEBAR_MIX",
    "FRAME_CHROME_MIX",
    "ROLE_ATTRIBUTES",
    "ABSOLUTE_UNITS",
    "ARRAY_CHANNELS",
    "ARRAY_INTEGER_MAX",
    "BOOLEAN_WORDS",
    "BAND_ALPHA",
    "BORDER_MIX",
    "CHART_EDGE_WIDTH",
    "CHART_LINE_WIDTH",
    "CHART_SERIES",
    "BUILTIN_THEMES",
    "COLOR_FUNCTION_RE",
    "COMPARISONS",
    "CSS_FILTER_FUNCTIONS",
    "COLOR_SCHEMES",
    "CONDITIONAL",
    "DARK_HOSTS",
    "DARK_KEYS",
    "DARK_MEDIA",
    "DEFAULT_THEME",
    "SCHEME_COUNTERPARTS",
    "SCHEME_DEFAULTS",
    "SCOPE_CLASS_PREFIX",
    "SCOPE_ROLE",
    "SCOPE_SPECIFICITY",
    "CARD_BORDER_MIX",
    "CARD_RADIUS",
    "DOCUMENT_THEME_KEY",
    "ROLE_FILTER_KEY",
    "RULE_DASH",
    "ELEVATION_ROLES",
    "EFFECT_KEY",
    "EFFECT_LIBRARY",
    "EFFECT_TABLE_KEYS",
    "PATH_EFFECT_KEY",
    "PATH_EFFECT_LIBRARY",
    "EXPONENT_RE",
    "FLAT_ELEVATION",
    "GLOW",
    "EXTRA_ROLE_PROPERTIES",
    "EXPRESSION_MARK",
    "EXPRESSION_CACHE_SIZE",
    "EXPRESSION_UNITS",
    "FILE_FONT_KEYS",
    "FILE_KEYS",
    "FONT_FAMILY",
    "FONT_SIZES",
    "FONT_TABLES",
    "FONT_WEIGHTS",
    "HEADING_LEVELS",
    "HEADING_TOP_STEPS",
    "GEOMETRIC_FAMILY",
    "HANDWRITING_FAMILY",
    "HARD_ELEVATION",
    "HEX_RE",
    "LENGTH_PROPERTIES",
    "HEAVY_LINE_WIDTH",
    "LENGTH_UNIT",
    "LIGHT_HOSTS",
    "LINE_WIDTH",
    "LOGIC_WORDS",
    "MAX_ARGUMENTS",
    "MAX_EXPRESSION_DEPTH",
    "MAX_EXPRESSION_LENGTH",
    "MAX_MAGNITUDE",
    "MAX_REFERENCE_DEPTH",
    "MAX_ROUND_DIGITS",
    "MOTION_DEFAULTS",
    "MOTION_PROPERTIES",
    "MONOSPACE_FAMILY",
    "MUTED_MIX",
    "SERIES_TINT",
    "NAME_RE",
    "NUMBER_RE",
    "OPACITY_PROPERTIES",
    "OPERATORS",
    "PAINT_KINDS",
    "PAINT_PROPERTIES",
    "PAINT_SPEC_PROPERTIES",
    "PAGE_UNIT_RE",
    "PUNCTUATION",
    "QUOTES",
    "REFERENCE_RE",
    "RELATIVE_UNITS",
    "UNSUPPORTED_OPERATORS",
    "SERIF_FAMILY",
    "SHADOW_ALPHA",
    "SKETCH_LINE",
    "ROLE_NAME_RE",
    "ROLE_STATES",
    "SHEET_THEME_NAME",
    "SCALE_KEYS",
    "STYLE_ID",
    "THIN_LINE_WIDTH",
    "TYPE_SCALE",
    "UNIT_DIGITS",
    "UI_ON_CONTRAST",
    "UI_TONES",
    "UI_TONE_INK",
    "UI_TONE_SOFT",
    "UI_TRACK_MIX",
    "UI_ZEBRA_ALPHA",
    "UNSAFE_VALUE_RE",
]

DEFAULT_THEME: Final = "light"
ROLE_ATTRIBUTES: Final = frozenset({"rx", "ry", "r"})
"""Role properties written as attributes, not CSS: geometry SVG 1.1 does not style (corner radii, radius)."""
STYLE_ID: Final = "svgwriter-theme"
DOCUMENT_THEME_KEY: Final = "_document_theme"
SHEET_THEME_NAME: Final = "document"
"""Name of the theme rebuilt from a parsed theme sheet that no registered theme writes."""
ROLE_NAME_RE: Final = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*")
"""Role names: a lowercase word, then dotted segments that may be numbers (``heading.1``)."""
REFERENCE_RE: Final = re.compile(r"\{([a-z_][a-z0-9_]*(?:\.[a-z0-9_]+)+)\}")
FILE_KEYS: Final = frozenset({"name", "extends", "palette", "fonts", "roles", "motion", "dark"})
DARK_KEYS: Final = ("palette", "fonts", "roles", "motion")
"""What a ``dark`` table changes over the light theme it pairs with (the keywords of ``Theme.replace``)."""
DARK_MEDIA: Final = "@media (prefers-color-scheme: dark)"
DARK_HOSTS: Final = ("body.vscode-dark", 'body[data-jp-theme-light="false"]')
"""Notebook pages in a dark theme (VS Code, JupyterLab), whose SVG outputs follow it whatever the system setting."""
LIGHT_HOSTS: Final = ("body.vscode-light", 'body[data-jp-theme-light="true"]')
COLOR_SCHEMES: Final = ("auto", "light", "dark")
"""``color_scheme`` of documents and elements: follow what is in effect (the viewer, where the format can), or
always one side."""
SCHEME_DEFAULTS: Final = {"light": DEFAULT_THEME, "dark": "dark"}
"""The registered theme a side falls back to when a theme has no pairing and no built-in counterpart."""
SCHEME_COUNTERPARTS: Final = {
    "light": "dark", "dark": "light", "paper": "noir", "noir": "paper", "alucard": "dracula", "dracula": "alucard",
    "one-light": "one-dark", "one-dark": "one-light",
}
"""The built-in themes that belong together: the other side of each, used when a theme has no ``dark`` pairing."""
SCOPE_SPECIFICITY: Final = 2
"""How many times a scope's class repeats in its rules, so they outrank every document-wide role rule (the
notebook host rules included, which carry a type and a class)."""
FILE_FONT_KEYS: Final = frozenset({"family", "monospace", "sizes", "weights", "scale"})
FONT_TABLES: Final = ("sizes", "weights", "scale")
ROLE_STATES: Final = ("hover", "active", "focus")
"""Last segments that make a role a state of its parent: ``button.hover`` styles ``.role-button:hover``."""
EFFECT_KEY: Final = "effect"
"""The role key naming an effect applied to every element of the role when the document is written."""
EFFECT_LIBRARY: Final = "svgwriter.library.effects"
PATH_EFFECT_KEY: Final = "path-effect"
"""The role key naming a path effect (``roughen``) that reshapes every shape of the role when the document is written."""
PATH_EFFECT_LIBRARY: Final = "svgwriter.library.path_effects"
EFFECT_TABLE_KEYS: Final = frozenset({EFFECT_KEY, PATH_EFFECT_KEY, "path_effect"})
"""Role keys whose value may be an inline table of a name and options, not a nested role."""
PAINT_KINDS: Final = {"gradient": "svgwriter.library.gradients", "pattern": "svgwriter.library.patterns"}
"""Preset kinds a role paint can name (``fill = {gradient = "theme"}``), with the module defining the built-ins."""
PAINT_SPEC_PROPERTIES: Final = frozenset({"fill", "stroke"})
"""Role properties that take a gradient or pattern as well as a color."""
MOTION_DEFAULTS: Final = {"duration": 1.0, "easing": "linear", "stagger": 0.2}
"""``[motion]``: seconds an animation preset takes, its timing curve, and seconds between staggered starts."""
ARRAY_CHANNELS: Final = (3, 4)
ARRAY_INTEGER_MAX: Final = 255

EXPRESSION_MARK: Final = "="
MAX_EXPRESSION_LENGTH: Final = 512
MAX_EXPRESSION_DEPTH: Final = 32
MAX_REFERENCE_DEPTH: Final = 16
MAX_ARGUMENTS: Final = 16
MAX_MAGNITUDE: Final = 1_000_000.0
MAX_ROUND_DIGITS: Final = 6
EXPRESSION_CACHE_SIZE: Final = 1024
LENGTH_UNIT: Final = "px"
ABSOLUTE_UNITS: Final = frozenset({"px", "pt", "pc", "mm", "cm", "in", "Q"})
RELATIVE_UNITS: Final = frozenset({"em", "ex", "%"})
EXPRESSION_UNITS: Final = ABSOLUTE_UNITS | RELATIVE_UNITS
"""Length units theme expressions accept: ``=1mm + 2pt``. Absolute units convert into the first one used."""
UNIT_DIGITS: Final = 4
PAGE_UNIT_RE: Final = re.compile(r"""'[^']*'|"[^"]*"|(?<![\w.#-])(\d+(?:\.\d+)?|\.\d+)(pt|pc|mm|cm|in|Q)(?![\w%-])""")
"""Lengths in absolute units outside quotes in role CSS, converted to user units at output."""
CONDITIONAL: Final = "if"
LOGIC_WORDS: Final = frozenset({"and", "or", "not"})
BOOLEAN_WORDS: Final = {"true": True, "false": False}
COMPARISONS: Final = frozenset({"<", "<=", ">", ">=", "==", "!="})
OPERATORS: Final = ("**", "<=", ">=", "==", "!=", "<", ">", "+", "-", "*", "/", "%")
UNSUPPORTED_OPERATORS: Final = {"**": "the power operator ** is not supported",
                                "%": "the % operator is not supported"}
QUOTES: Final = frozenset("'\"")
PUNCTUATION: Final = frozenset("(),")
NUMBER_RE: Final = re.compile(r"(\d+(?:\.\d+)?|\.\d+)([A-Za-z%][A-Za-z0-9%]*)?")
EXPONENT_RE: Final = re.compile(r"[eE]\d*")
NAME_RE: Final = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:-[A-Za-z][A-Za-z0-9_]*)*")
HEX_RE: Final = re.compile(r"#[0-9A-Za-z]+")
COLOR_FUNCTION_RE: Final = re.compile(r"(?:device-cmyk|rgba?|hsla?|hsva?|hwb|lab|lch|oklab|oklch|color)\s*\(", re.I)

FONT_FAMILY: Final = "Helvetica, Arial, 'DejaVu Sans', sans-serif"
MONOSPACE_FAMILY: Final = "Consolas, Menlo, 'DejaVu Sans Mono', monospace"
SERIF_FAMILY: Final = "Georgia, 'Times New Roman', serif"
GEOMETRIC_FAMILY: Final = "Inter, system-ui, sans-serif"
HANDWRITING_FAMILY: Final = "'Segoe Print', 'Bradley Hand', 'Comic Neue', 'Comic Sans MS', 'Chalkboard SE', cursive"
SKETCH_LINE: Final = {"stroke-linecap": "round", "stroke-linejoin": "round",
                      "path-effect": {"name": "roughen", "segment": 8, "deviation": 1.0}}
"""Pencil strokes of the ``sketch`` theme: round ends, outlines redrawn with a gentle wobble."""
FONT_SIZES: Final = {"text": 14.0, "title": 24.0, "subtitle": 18.0, "caption": 11.0}
FONT_WEIGHTS: Final = {"regular": 400, "bold": 700}
TYPE_SCALE: Final = {"base": 14.0, "ratio": 1.25}
"""The type scale: body text size and the factor between heading levels."""
SCALE_KEYS: Final = frozenset(TYPE_SCALE)
HEADING_LEVELS: Final = 6
HEADING_TOP_STEPS: Final = 4
"""Scale steps above ``base`` of ``heading.1``; each level below is one step smaller (``heading.5`` is ``base``)."""

LENGTH_PROPERTIES: Final = frozenset({"font-size", "stroke-width", "stroke-dashoffset"})
OPACITY_PROPERTIES: Final = {"fill": "fill-opacity", "stroke": "stroke-opacity", "stop-color": "stop-opacity",
                              "flood-color": "flood-opacity"}
PAINT_PROPERTIES: Final = frozenset({"fill", "stroke", "stop-color", "flood-color", "lighting-color", "color"})
EXTRA_ROLE_PROPERTIES: Final = frozenset({"paint-order", "vector-effect", "mix-blend-mode", "isolation",
                                          "white-space", "font-kerning", "font-variant-ligatures",
                                          "font-variant-numeric", "font-feature-settings", "font-variation-settings",
                                          "font-optical-sizing", "text-transform",
                                          "cursor"})
MOTION_PROPERTIES: Final = frozenset({"transition", "animation"}) | {
    f"{base}-{part}" for base in ("transition", "animation")
    for part in ("property", "duration", "delay", "timing-function", "name", "iteration-count", "direction")}
CSS_FILTER_FUNCTIONS: Final = frozenset({"blur", "brightness", "contrast", "drop-shadow", "grayscale", "hue-rotate",
                                         "invert", "opacity", "saturate", "sepia"})
UNSAFE_VALUE_RE: Final = re.compile(r"[{};<>@\x5c]|/\*|\*/|[\x00-\x1f]")
LINE_WIDTH: Final = 2.0
THIN_LINE_WIDTH: Final = 1.0
BORDER_MIX: Final = 0.7
MUTED_MIX: Final = 0.25
CHART_SERIES: Final = 8
"""Series colors in every palette (``series_1`` ... ``series_8``) and chart roles using them."""
SERIES_TINT: Final = 0.45
"""How far ``series_7`` and ``series_8`` blend the primary and secondary colors toward the background."""
CHART_LINE_WIDTH: Final = 2.0
CHART_EDGE_WIDTH: Final = 1.5
"""Width of the background-colored edge between pie slices and around line markers."""
SHADOW_ALPHA: Final = 0.2
RULE_DASH: Final = "4 3"
"""Dash pattern of chart reference lines (``chart.rule``)."""
BAND_ALPHA: Final = 0.15
"""Opacity of the shaded ranges of charts (``chart.band``)."""
HEAVY_LINE_WIDTH: Final = 2.0
FRAME_CHROME_MIX: Final = 0.92
"""How far a browser frame's tab strip (``frame.chrome``) blends the foreground into the background."""
FRAME_FIELD_MIX: Final = 0.94
"""How far a browser frame's address field (``frame.field``) blends the foreground into the background."""
FRAME_CAMERA: Final = "#0b0c0f"
"""The black of a phone's front glass and camera (``frame.camera``), the same in every theme."""
FRAME_SIDEBAR_MIX: Final = 0.96
"""How far an editor frame's side bar (``frame.sidebar``) blends the foreground into the background."""
FRAME_SELECTION_ALPHA: Final = 0.14
"""Opacity of the primary color behind an editor frame's selected file (``frame.selection``)."""

CODE_TOKENS: Final = {
    "keyword": ("primary", 0.2, "regular"), "string": ("success", 0.35, "regular"),
    "comment": ("muted", 0.0, "italic"), "number": ("warning", 0.4, "regular"),
    "constant": ("warning", 0.4, "regular"), "function": ("secondary", 0.3, "regular"),
    "type": ("accent", 0.6, "regular"), "decorator": ("accent", 0.6, "regular"),
    "operator": ("foreground", 0.0, "regular"), "punctuation": ("muted", 0.0, "regular"),
    "inserted": ("success", 0.35, "regular"), "deleted": ("error", 0.45, "regular"),
    "error": ("error", 0.45, "regular"), "prompt": ("success", 0.35, "bold"), "output": ("muted", 0.0, "regular"),
}
"""The code token roles (``code.keyword``, ...): the palette color each starts from, how far it is blended
toward the foreground so it reads at WCAG AA on the background and the surface of every built-in theme,
and its style (``"italic"`` or a weight)."""
CODE_HIGHLIGHT_ALPHA: Final = 0.12
"""Opacity of the primary color behind a highlighted line of code (``code.highlight``)."""
UI_TONE_INK: Final = {"neutral": 1.0, "primary": 0.3, "info": 0.3, "success": 0.45, "warning": 0.45, "error": 0.45}
"""How far the text color of each interface tone (``ui.<tone>.ink``) blends the tone toward the foreground, so it
reads at WCAG AA on the background, the surface and the tone's soft fill of every built-in theme."""
UI_TONE_SOFT: Final = 0.88
"""How far the soft fill of an interface tone (``ui.<tone>.soft``) blends the tone into the background."""
UI_TRACK_MIX: Final = 0.85
"""How far the empty track of a progress bar or slider (``ui.track``) blends the foreground into the background."""
UI_ZEBRA_ALPHA: Final = 0.045
"""Opacity of the foreground over every other table row (``ui.stripe``), so the stripes show on any fill."""
UI_ON_CONTRAST: Final = 4.5
"""The contrast text on a full tone fill (``ui.<tone>.on``) keeps: below it with the theme's own colors, black or
white, whichever reads better (WCAG AA for body text)."""
CARD_RADIUS: Final = 8
CARD_BORDER_MIX: Final = 0.4
"""How far an elevated role's outline fades into its fill: the shadow does most of the separating."""
HARD_ELEVATION: Final = {role: {"effect": {"name": "drop_shadow", "dx": 2 * level, "dy": 2 * level, "blur": 0}}
                         for role, level in ELEVATION_ROLES.items()}
"""Elevation as solid offset shadows, the printed look of ``mono``, ``brutalist`` and ``sketch``."""
FLAT_ELEVATION: Final = {role: {"effect": "none"} for role in ELEVATION_ROLES}
"""No elevation shadows, for themes that print (``print``)."""
GLOW: Final = {"name": "glow", "radius": 3, "color": "{palette.accent}", "opacity": 0.45}
"""The soft accent halo dark themes give their ``accent`` role."""

BUILTIN_THEMES: Final = {
    "light": {"palette": {
        "background": "#ffffff", "foreground": "#1f2933", "surface": "#f4f6f8",
        "primary": "#0f766e", "secondary": "#4f46e5", "accent": "#fbbf24",
        "success": "#15803d", "warning": "#b45309", "error": "#b91c1c",
    }},
    "dark": {"palette": {
        "background": "#111827", "foreground": "#e5e7eb", "surface": "#1f2937",
        "primary": "#99f6e4", "on_primary": "#042f2e", "secondary": "#a5b4fc", "accent": "#b45309",
        "success": "#4ade80", "warning": "#fbbf24", "error": "#f87171", "shadow": "#00000099",
    }, "roles": {"accent": {"effect": GLOW}}},
    "paper": {"palette": {
        "background": "#fbf7ef", "foreground": "#3b3128", "surface": "#f3ecdf",
        "primary": "#8c4a2f", "secondary": "#4a6670", "accent": "#c08a2d",
        "success": "#4d7c3a", "warning": "#b7791f", "error": "#9b2c2c", "shadow": "#5a3a2229",
    }, "fonts": {"family": SERIF_FAMILY, "scale": {"ratio": 1.2}},
       "roles": {"card": {"rx": 3}, "raised": {"rx": 3}, "overlay": {"rx": 3}}},
    "print": {"palette": {
        "background": "#ffffff", "foreground": "#222222", "surface": "#f8f8f8", "border": "#bbbbbb",
        "muted": "#5f5f5f", "primary": "#004b8d", "secondary": "#e85d04",
        "accent": "#004b8d", "link": "#004b8d", "success": "#2e7d32", "warning": "#b45309", "error": "#b71c1c",
        "shadow": "#00000000",
    }, "fonts": {"family": SERIF_FAMILY, "scale": {"base": 13.0, "ratio": 1.2}},
       "roles": {**{role: {"rx": 0, **flat} for role, flat in FLAT_ELEVATION.items()}}},
    "mono": {"palette": {
        "background": "#ffffff", "foreground": "#000000", "surface": "#ffffff", "border": "#000000",
        "primary": "#000000", "secondary": "#000000", "accent": "#000000",
        "success": "#000000", "warning": "#000000", "error": "#000000", "shadow": "#000000",
    }, "roles": {role: {"rx": 0, "stroke": "{palette.border}", **hard} for role, hard in HARD_ELEVATION.items()}},
    "noir": {"palette": {
        "background": "#1c1b19", "foreground": "#e3e1dc", "surface": "#252422", "border": "#3c3a36",
        "primary": "#eae7dc", "secondary": "#bdb6a9", "accent": "#a4c2f4",
        "success": "#7ba97c", "warning": "#ffd166", "error": "#d17a69", "shadow": "#000000a6",
    }, "roles": {"accent": {"effect": GLOW},
                 "title": {"effect": {"name": "glow", "radius": 6, "color": "{palette.primary}", "opacity": 0.22}}}},
    "brutalist": {"palette": {
        "background": "#fff9c4", "foreground": "#000000", "surface": "#ffffff", "border": "#000000",
        "primary": "#1e40ff", "on_primary": "#ffffff", "secondary": "#ef4444", "accent": "#facc15", "link": "#1e40ff",
        "success": "#10b981", "warning": "#f59e0b", "error": "#ef4444", "shadow": "#000000",
    }, "fonts": {"family": GEOMETRIC_FAMILY, "weights": {"regular": 500, "bold": 800},
                 "scale": {"ratio": 1.333}},
       "roles": {"box": {"stroke-width": HEAVY_LINE_WIDTH}, "outline": {"stroke-width": HEAVY_LINE_WIDTH},
                 **{role: {"rx": 0, "stroke": "{palette.foreground}", "stroke-width": HEAVY_LINE_WIDTH,
                           "effect": {"name": "drop_shadow", "dx": 2 + 2 * level, "dy": 2 + 2 * level, "blur": 0}}
                    for role, level in ELEVATION_ROLES.items()}}},
    "dracula": {"palette": {
        "background": "#282a36", "foreground": "#f8f8f2", "surface": "#44475a",
        "primary": "#bd93f9", "secondary": "#ff79c6", "accent": "#8be9fd", "link": "#8be9fd",
        "success": "#50fa7b", "warning": "#ffb86c", "error": "#ff5555", "shadow": "#0000008c",
    }, "roles": {"accent": {"effect": {**GLOW, "radius": 4, "opacity": 0.6}},
                 "title": {"effect": {"name": "glow", "radius": 5, "color": "{palette.primary}", "opacity": 0.35}}}},
    "alucard": {"palette": {
        "background": "#fffbeb", "foreground": "#1f1f1f", "surface": "#f5efd5", "muted": "#6c664b",
        "primary": "#036a96", "secondary": "#a3144d", "accent": "#644ac9",
        "success": "#14710a", "warning": "#846e15", "error": "#cb3a2a",
    }},
    "one-dark": {"palette": {
        "background": "#282c34", "foreground": "#c8cdd5", "surface": "#353b45", "border": "#6b7280", "link": "#d49bea", "muted": "#9da5b4",
        "primary": "#61afef", "secondary": "#c678dd", "accent": "#56b6c2",
        "success": "#98c379", "warning": "#e5c07b", "error": "#e06c75", "shadow": "#00000080",
    }, "roles": {"accent": {"effect": GLOW}}},
    "sketch": {"palette": {
        "background": "#fdfaf2", "foreground": "#2e2b28", "surface": "#fff6d8", "border": "#2e2b28",
        "muted": "#6b645b", "primary": "#2f5d9e", "on_primary": "#fdfaf2", "secondary": "#c2453a",
        "accent": "#f6d65b", "success": "#4e8a3e", "warning": "#d68a1c", "error": "#c2453a", "shadow": "#2e2b2826",
    }, "fonts": {"family": HANDWRITING_FAMILY, "scale": {"ratio": 1.2}},
       "roles": {
           "box": {"stroke-width": 1.5, **SKETCH_LINE},
           "outline": {"stroke-width": 1.5, **SKETCH_LINE},
           "shape": {"stroke": "{palette.foreground}", "stroke-width": 1.5, **SKETCH_LINE},
           "accent": {"stroke": "{palette.foreground}", "stroke-width": 1.5, **SKETCH_LINE},
           "dot": {"stroke": "{palette.foreground}", "stroke-width": 1.5},
           **{role: {"stroke": "{palette.foreground}", "stroke-width": 1.5, "rx": 4, **SKETCH_LINE, **hard}
              for role, hard in HARD_ELEVATION.items()},
           "line": {"stroke": "{palette.foreground}", **SKETCH_LINE},
           "arrow.line": SKETCH_LINE,
           "grid": {"stroke": "{palette.muted}", "stroke-dasharray": "3 4", "stroke-opacity": 0.5},
           **{f"chart.series.{index}": {"stroke": "{palette.foreground}", "stroke-width": 1.2, **SKETCH_LINE}
              for index in range(1, CHART_SERIES + 1)},
           "success": {"stroke": "{palette.foreground}", "stroke-width": 1.5, **SKETCH_LINE},
           "warning": {"stroke": "{palette.foreground}", "stroke-width": 1.5, **SKETCH_LINE},
           "error": {"stroke": "{palette.foreground}", "stroke-width": 1.5, **SKETCH_LINE},
       }},
    "one-light": {"palette": {
        "background": "#fafafa", "foreground": "#383a42", "surface": "#ffffff", "border": "#dcdfe4",
        "primary": "#4078f2", "on_primary": "#000000", "secondary": "#a626a4", "accent": "#c18401",
        "success": "#50a14f", "warning": "#c18401", "error": "#e45649",
    }},
}

#: ``extends`` values ending in this name a theme file (relative to the extending file) instead of a registered theme.
THEME_FILE_SUFFIX = ".toml"
