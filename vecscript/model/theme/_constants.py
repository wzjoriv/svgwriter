"""
Constants for ``vecscript.model.theme``: built-in palettes, fonts, role measures and file syntax.
"""

from __future__ import annotations

import re
from typing import Final

from ..._internal._constants import (
    ELEVATION_ROLES,
    INK_ROLE,
    LETTERING_ROLE,
    ROLE_FILTER_KEY,
    SCOPE_CLASS_PREFIX,
    SCOPE_ROLE,
)

__all__ = [
    "ABSOLUTE_UNITS",
    "ARRAY_CHANNELS",
    "ARRAY_INTEGER_MAX",
    "BOOLEAN_WORDS",
    "BUILTIN_DIR",
    "BUILTIN_NAMES",
    "CHANNEL_MAX",
    "COLOR_FUNCTION_RE",
    "COLOR_SCHEMES",
    "COMPARISONS",
    "COMPUTED_COLORS",
    "CONDITIONAL",
    "CSS_COLOR_WORDS",
    "CSS_FILTER_FUNCTIONS",
    "DATA_LENGTH_RE",
    "DARK_HOSTS",
    "DARK_KEYS",
    "DARK_MEDIA",
    "DEFAULT_THEME",
    "DEGREES",
    "DOCUMENT_SCHEME_KEY",
    "DOCUMENT_THEME_KEY",
    "EFFECT_KEY",
    "EFFECT_LIBRARY",
    "EFFECT_TABLE_KEYS",
    "ELEVATION_ROLES",
    "EXPONENT_RE",
    "EXPRESSION_CACHE_SIZE",
    "EXPRESSION_MARK",
    "EXPRESSION_UNITS",
    "EXTRA_ROLE_PROPERTIES",
    "FILE_FONT_KEYS",
    "FILE_KEYS",
    "FONT_FAMILY",
    "FONT_SIZES",
    "FONT_TABLES",
    "FONT_WEIGHTS",
    "FRAGMENT_KEYS",
    "HEX_RE",
    "LENGTH_PROPERTIES",
    "LENGTH_UNIT",
    "LIGHT_HOSTS",
    "LOGIC_WORDS",
    "MAX_ARGUMENTS",
    "LAYOUT_FRAME_PARTS",
    "MAX_EXPRESSION_DEPTH",
    "MAX_EXPRESSION_LENGTH",
    "MAX_MAGNITUDE",
    "MAX_REFERENCE_DEPTH",
    "MAX_ROUND_DIGITS",
    "MONOSPACE_FAMILY",
    "MOTION_PROPERTIES",
    "NAME_RE",
    "NUMBER_RE",
    "OPACITY_PROPERTIES",
    "OPERATORS",
    "PACKAGE_KEYS",
    "PAGE_UNIT_RE",
    "PAINT_KINDS",
    "PAINT_PROPERTIES",
    "PAINT_SPEC_PROPERTIES",
    "PALETTE_BASE",
    "PATH_EFFECT_KEY",
    "PATH_EFFECT_LIBRARY",
    "PLAIN_FUNCTIONS",
    "PLAIN_LINE_TAGS",
    "PLAIN_PASSED",
    "PLAIN_ROLES",
    "PLAIN_TEXT_TAGS",
    "PUNCTUATION",
    "QUOTES",
    "REFERENCE_RE",
    "RELATIVE_UNITS",
    "REMOVED_THEMES",
    "RESERVED_ROLE_KEYS",
    "RENAMED_ROLES",
    "ROLE_ATTRIBUTES",
    "ROLE_FILTER_KEY",
    "ROLE_NAME_RE",
    "ROLE_STATES",
    "SCALE_KEYS",
    "SCHEMA_FIELDS",
    "SCHEMA_KINDS",
    "SCHEMA_SECTIONS",
    "SCHEMES",
    "SCOPE_CLASS_PREFIX",
    "SCOPE_ROLE",
    "SCOPE_SPECIFICITY",
    "SHEET_THEME_NAME",
    "SIDE_KEYS",
    "STYLE_ID",
    "TABLE_FILE_KEYS",
    "THEME_FILE_SUFFIX",
    "TYPED_SECTIONS",
    "TYPED_UNITS",
    "TYPE_SCALE",
    "UNIT_DIGITS",
    "UNIT_FACTORS",
    "UNSAFE_VALUE_RE",
    "UNSUPPORTED_OPERATORS",
]

DEFAULT_THEME: Final = "default"
ROLE_ATTRIBUTES: Final = frozenset({"rx", "ry", "r"})
"""Role properties written as attributes, not CSS: geometry SVG 1.1 does not style (corner radii, radius)."""
STYLE_ID: Final = "vecscript-theme"
DOCUMENT_THEME_KEY: Final = "_document_theme"
DOCUMENT_SCHEME_KEY: Final = "_document_scheme"
"""Where a document's root keeps the document's ``color_scheme``, for elements asking which side they show."""
SHEET_THEME_NAME: Final = "document"
"""Name of the theme rebuilt from a parsed theme sheet that no registered theme writes."""
ROLE_NAME_RE: Final = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*")
"""Role names: a lowercase word, then dotted segments that may be numbers (``heading.1``)."""
REFERENCE_RE: Final = re.compile(r"\{([a-z_][a-z0-9_]*(?:\.[a-z0-9_]+)+)\}")
FILE_KEYS: Final = frozenset({"name", "label", "extends", "palette", "fonts", "roles", "motion", "dimensions", "dark",
                              "light"})
TABLE_FILE_KEYS: Final = ("palette", "fonts", "roles", "motion", "dimensions", "dark", "light")
"""The known tables of a theme file: a table of your own named close to one of them warns of a typo."""
PALETTE_BASE: Final = "base"
"""The key of a palette group holding the group's own color: ``[palette.tiger] base`` is the color ``tiger``."""
DATA_LENGTH_RE: Final = re.compile(r"-?(?:\d+(?:\.\d+)?|\.\d+)(?:px|pt|pc|mm|cm|in|Q|em|ex|%)")
"""Text of your own tables read as a :class:`~vecscript.Length`: a number with a CSS length unit (``"20in"``)."""
PACKAGE_KEYS: Final = frozenset({"include", "schema"})
"""File keys only the built-in theme files and component fragments may use."""
FRAGMENT_KEYS: Final = frozenset({"roles", "dimensions", "schema"})
"""What a component's ``theme.toml`` fragment holds."""
SIDE_KEYS: Final = ("label", "palette", "fonts", "roles", "motion")
"""What a ``dark`` or ``light`` table changes over the theme it belongs to."""
DARK_KEYS: Final = SIDE_KEYS
SCHEMES: Final = ("light", "dark")
"""The two sides of a theme."""
BUILTIN_DIR: Final = "model/theme/builtin"
"""Where the built-in theme files live, inside the package."""
BUILTIN_NAMES: Final = ("default", "paper", "print", "mono", "brutalist", "dracula", "one", "sketch")
"""The built-in themes, in the order they are listed."""
REMOVED_THEMES: Final = {
    "light": "theme='default'", "dark": "theme='default', color_scheme='dark'",
    "noir": "theme='paper', color_scheme='dark'", "alucard": "theme='dracula', color_scheme='light'",
    "one-light": "theme='one'", "one-dark": "theme='one', color_scheme='dark'",
}
"""Former built-in themes, now one side of a family: the error for the old name names the new spelling."""
LAYOUT_FRAME_PARTS: Final = ("_box_child", "_border_child")
"""The fields where a layout keeps its box and border: a role path effect redrawing one puts its path there."""
RENAMED_ROLES: Final = {f"frame.{part}": f"mockup.{part}" for part in (
    "accent", "bezel", "camera", "chrome", "control", "edge", "field", "icon", "screen", "selection", "sidebar",
    "status", "text", "toolbar")}
"""Former role names and their current ones (``frame.*`` became ``mockup.*``), with the roles below them: a theme
that sets one and an element that takes one raise an error naming the new name."""
SCHEMA_SECTIONS: Final = ("palette", "dimensions", "motion")
SCHEMA_KINDS: Final = ("length", "number", "ratio", "duration", "angle", "integer", "choice", "color", "list")
SCHEMA_FIELDS: Final = frozenset({"kind", "min", "max", "above", "step", "choices", "items", "length", "note", "core"})
UNIT_FACTORS: Final = {
    "length": {"px": 1.0, "pt": 96 / 72, "pc": 16.0, "in": 96.0, "cm": 96 / 2.54, "mm": 96 / 25.4, "Q": 96 / 101.6},
    "duration": {"s": 1.0, "ms": 0.001},
    "angle": {"deg": 1.0, "rad": 57.29577951308232, "grad": 0.9, "turn": 360.0},
    "ratio": {"%": 0.01},
}
"""Units each typed kind may be written in, as factors to its own unit (px, s, deg); a length also takes ``em``,
the theme's ``fonts.sizes.text``."""
TYPED_SECTIONS: Final = ("dimensions", "motion")
"""Tables whose keys the schema types, resolved per theme with references and expressions."""
DARK_MEDIA: Final = "@media (prefers-color-scheme: dark)"
DARK_HOSTS: Final = ("body.vscode-dark", 'body[data-jp-theme-light="false"]')
"""Notebook pages in a dark theme (VS Code, JupyterLab), whose SVG outputs follow it whatever the system setting."""
LIGHT_HOSTS: Final = ("body.vscode-light", 'body[data-jp-theme-light="true"]')
COLOR_SCHEMES: Final = ("auto", "light", "dark")
"""``color_scheme`` of documents and elements: follow what is in effect (the viewer, where the format can), or
always one side."""
SCOPE_SPECIFICITY: Final = 2
"""How many times a scope's class repeats in its rules, so they outrank every document-wide role rule (the
notebook host rules included, which carry a type and a class)."""
FILE_FONT_KEYS: Final = frozenset({"family", "monospace", "sizes", "weights", "scale"})
FONT_TABLES: Final = ("sizes", "weights", "scale")
ROLE_STATES: Final = ("hover", "active", "focus")
"""Last segments that make a role a state of its parent: ``button.hover`` styles ``.role-button:hover``."""
EFFECT_KEY: Final = "effect"
"""The role key naming an effect applied to every element of the role when the document is written."""
EFFECT_LIBRARY: Final = "vecscript.library.effects"
PATH_EFFECT_KEY: Final = "path-effect"
"""The role key naming a path effect (``roughen``) that reshapes every shape of the role when the document is written."""
PATH_EFFECT_LIBRARY: Final = "vecscript.library.path_effects"
EFFECT_TABLE_KEYS: Final = frozenset({EFFECT_KEY, PATH_EFFECT_KEY, "path_effect"})
"""Role keys whose value may be an inline table of a name and options, not a nested role."""
PAINT_KINDS: Final = {"gradient": "vecscript.library.gradients", "pattern": "vecscript.library.patterns"}
"""Preset kinds a role paint can name (``fill = {gradient = "theme"}``), with the module defining the built-ins."""
PAINT_SPEC_PROPERTIES: Final = frozenset({"fill", "stroke"})
"""Role properties that take a gradient or pattern as well as a color."""
RESERVED_ROLE_KEYS: Final = ("effect", "path-effect", "path_effect", "fill", "stroke")
"""Role keys whose table value is the key's own options, never a child role: a role cannot have a child of these
names."""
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
TYPED_UNITS: Final = frozenset({"s", "ms", "deg", "rad", "grad", "turn"})
"""Units of durations and angles, for typed keys (``[motion]``, angle dimensions); roles keep them as CSS text."""
EXPRESSION_UNITS: Final = ABSOLUTE_UNITS | RELATIVE_UNITS | TYPED_UNITS
"""Units theme expressions accept: ``=1mm + 2pt``. Absolute lengths convert into the first one used."""
UNIT_DIGITS: Final = 4
PAGE_UNIT_RE: Final = re.compile(r"""'[^']*'|"[^"]*"|(?<![\w.#-])(\d+(?:\.\d+)?|\.\d+)(pt|pc|mm|cm|in|Q)(?![\w%-])""")
"""Lengths in absolute units outside quotes in role CSS, converted to user units at output."""
CONDITIONAL: Final = "if"
LOGIC_WORDS: Final = frozenset({"and", "or", "not"})
BOOLEAN_WORDS: Final = {"true": True, "false": False}
COMPARISONS: Final = frozenset({"<", "<=", ">", ">=", "==", "!="})
OPERATORS: Final = ("**", "<=", ">=", "==", "!=", "<", ">", "+", "-", "*", "/", "%")
UNSUPPORTED_OPERATORS: Final = {"**": "the power operator ** is not supported; use pow(a, b)",
                                "%": "the % operator is not supported"}
QUOTES: Final = frozenset("'\"")
PUNCTUATION: Final = frozenset("(),")
NUMBER_RE: Final = re.compile(r"(\d+(?:\.\d+)?|\.\d+)([A-Za-z%][A-Za-z0-9%]*)?")
EXPONENT_RE: Final = re.compile(r"[eE]\d*")
NAME_RE: Final = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:-[A-Za-z][A-Za-z0-9_]*)*")
HEX_RE: Final = re.compile(r"#[0-9A-Za-z]+")
COLOR_FUNCTION_RE: Final = re.compile(r"(?:device-cmyk|rgba?|hsla?|hsva?|hwb|lab|lch|oklab|oklch|color)\s*\(", re.I)
CSS_COLOR_WORDS: Final = frozenset({"none", "from", "r", "g", "b", "h", "s", "l", "c", "alpha", "w", "deg", "rad",
                                    "grad", "turn"})
"""Words a CSS color function literal may hold (``rgb(255 0 0 / none)``); any other name makes the call computed."""
PLAIN_FUNCTIONS: Final = frozenset({"pow", "rgb", "hsl", "oklch"})
"""Functions whose arguments are plain numbers: a unit on one is an error."""
COMPUTED_COLORS: Final = frozenset({"rgb", "hsl", "oklch"})
"""Color functions an expression may also call with computed channels."""
CHANNEL_MAX: Final = 255
DEGREES: Final = 360.0

FONT_FAMILY: Final = "Helvetica, Arial, 'DejaVu Sans', sans-serif"
MONOSPACE_FAMILY: Final = "Consolas, Menlo, 'DejaVu Sans Mono', monospace"
FONT_SIZES: Final = {"text": 14.0, "title": 24.0, "subtitle": 18.0, "caption": 11.0}
FONT_WEIGHTS: Final = {"regular": 400, "bold": 700}
TYPE_SCALE: Final = {"base": 14.0, "ratio": 1.25}
"""The type scale: body text size and the factor between heading levels."""
SCALE_KEYS: Final = frozenset(TYPE_SCALE)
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
#: ``extends`` values ending in this name a theme file (relative to the extending file) instead of a registered theme.
THEME_FILE_SUFFIX = ".toml"
PLAIN_LINE_TAGS: Final = frozenset({"line", "polyline", "path"})
"""The elements that take the ``ink`` role when nothing strokes them (paths only while their last subpath is open)."""
PLAIN_TEXT_TAGS: Final = frozenset({"text", "textArea"})
"""The elements that take the ``lettering`` role when nothing fills them, and the theme's family when nothing sets one."""
PLAIN_PASSED: Final = frozenset({"defs", "symbol", "marker", "pattern", "clipPath", "mask", "filter"})
"""Containers whose content takes its paint from where it is used, so a default paint chosen here could override it."""
PLAIN_ROLES: Final = {INK_ROLE: "stroke", LETTERING_ROLE: "fill"}
"""Each role plain content takes while a document is written, with the property it gives."""
