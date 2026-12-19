"""
Reading TOML theme files: checking their keys and turning their values into theme sources.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ...errors import ThemeError
from ..color.color import Color
from ._constants import (
    ARRAY_CHANNELS,
    ARRAY_INTEGER_MAX,
    DARK_KEYS,
    DEFAULT_THEME,
    EFFECT_TABLE_KEYS,
    FILE_FONT_KEYS,
    FILE_KEYS,
    FONT_TABLES,
    MAX_MAGNITUDE,
    PAINT_SPEC_PROPERTIES,
    THEME_FILE_SUFFIX,
)
from ._validate import suggest

if TYPE_CHECKING:
    import tomlkit

    from .theme import Theme

__all__ = ["parse_document", "read_property", "read_roles", "load_theme_file", "read_value", "theme_from_toml"]


def parse_document(text: str) -> tomlkit.TOMLDocument:
    """Parse TOML *text*, keeping its comments and layout; raise ThemeError if it is not valid TOML."""
    import tomlkit
    from tomlkit.exceptions import TOMLKitError

    try:
        return tomlkit.parse(text)
    except TOMLKitError as error:
        raise ThemeError(f"invalid theme file: {error}") from None


def _number(where: str, value: float) -> float:
    if not math.isfinite(value):
        raise ThemeError(f"{where}: {value} is not a finite number")
    if abs(value) > MAX_MAGNITUDE:
        raise ThemeError(f"{where}: number too large; the limit is {MAX_MAGNITUDE:g}")
    return value


def _array_color(where: str, values: list[Any]) -> Color:
    if len(values) not in ARRAY_CHANNELS or any(isinstance(v, bool) or not isinstance(v, (int, float))
                                                for v in values):
        raise ThemeError(f"{where}: a color array holds 3 or 4 numbers")
    if all(isinstance(v, int) for v in values):
        if any(not 0 <= v <= ARRAY_INTEGER_MAX for v in values):
            raise ThemeError(f"{where}: integer channels run from 0 to {ARRAY_INTEGER_MAX}")
        return Color.from_uint8(*values)
    if any(isinstance(v, int) for v in values):
        raise ThemeError(f"{where}: use all floats (0 to 1) or all integers (0 to 255), not a mix")
    try:
        return Color(*values)
    except ValueError:
        raise ThemeError(f"{where}: float channels run from 0 to 1") from None


def read_value(where: str, value: object) -> str | float | Color:
    """One palette or role value from a file: text, a finite number or a color array."""
    if isinstance(value, list):
        return _array_color(where, value)
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _number(where, value)
    raise ThemeError(f"{where}: unsupported value {value!r}; use text, a number or a color array")


def _option(where: str, value: object) -> object:
    """One option of an effect or paint table: like a value, or true/false."""
    return value if isinstance(value, bool) else read_value(where, value)


def read_property(where: str, key: str, value: object) -> object:
    """One role property from a file: a value, or for ``effect``, ``path-effect``, ``fill`` and ``stroke`` an inline
    table."""
    if isinstance(value, Mapping) and (key in EFFECT_TABLE_KEYS or key in PAINT_SPEC_PROPERTIES):
        return {name: _option(f"{where}.{name}", item) for name, item in value.items()}
    return read_value(where, value)


def _text(where: str, value: object) -> str:
    if not isinstance(value, str):
        raise ThemeError(f"{where}: expected text, got {value!r}")
    return value


def _table(where: str, value: object) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ThemeError(f"{where}: expected a table")
    return dict(value)


def _family(where: str, value: object, folder: Path | None) -> object:
    """A family name, or a list of font files (relative to the theme file) loaded as a typeface."""
    if not isinstance(value, list):
        return _text(where, value)
    from ...ops.typeface import Typeface

    paths = [(folder or Path()) / _text(where, item) for item in value]
    try:
        return Typeface.from_files(*paths)
    except (OSError, ValueError) as error:
        raise ThemeError(f"{where}: {error}") from None


def _fonts(table: Mapping[str, Any], folder: Path | None = None) -> dict[str, Any]:
    unknown = sorted(set(table) - FILE_FONT_KEYS)
    if unknown:
        raise ThemeError(f"unknown font keys {unknown}; expected {sorted(FILE_FONT_KEYS)}")
    fonts: dict[str, Any] = {}
    for key, value in table.items():
        if key in FONT_TABLES:
            entries = _table(f"fonts.{key}", value)
            fonts[key] = {k: read_value(f"fonts.{key}.{k}", v) for k, v in entries.items()}
            for name, entry in fonts[key].items():
                if not isinstance(entry, (int, float)):
                    raise ThemeError(f"fonts.{key}.{name}: expected a number, got {entry!r}")
        else:
            fonts[key] = _family(f"fonts.{key}", value, folder)
    return fonts


def read_roles(table: Mapping[str, Any], prefix: str = "") -> dict[str, dict[str, object]]:
    """The ``[roles]`` table as role name to properties; nested tables give dotted names."""
    roles: dict[str, dict[str, object]] = {}
    properties: dict[str, object] = {}
    for key, value in table.items():
        if isinstance(value, Mapping) and key not in EFFECT_TABLE_KEYS and key not in PAINT_SPEC_PROPERTIES:
            roles.update(read_roles(value, f"{prefix}{key}."))
        else:
            properties[key] = read_property(f"roles.{prefix}{key}", key, value)
    if properties:
        if not prefix:
            raise ThemeError(f"roles: properties {sorted(properties)} need a role table such as [roles.box]")
        roles[prefix.rstrip(".")] = properties
    return roles


def load_theme_file(path: Path, chain: tuple[Path, ...] = (), current: Theme | None = None) -> Theme:
    """Read the theme file at *path*; *chain* holds the files that extend it, to catch cycles. With *current*
    (an ``extends`` list in progress) the file layers over it: only what the file says (and what it extends) applies."""
    resolved = path.resolve()
    if resolved in chain:
        cycle = " -> ".join(str(p) for p in (*chain[chain.index(resolved):], resolved))
        raise ThemeError(f"extends: cycle {cycle}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ThemeError(f"{path}: {error.strerror or error}") from None
    try:
        return theme_from_toml(text, path.parent, (*chain, resolved), current)
    except ThemeError as error:
        message = str(error)
        raise ThemeError(message if message.startswith(("extends: cycle", f"{path}")) else f"{path}: {message}") from None


def _entry(name: str, folder: Path | None, chain: tuple[Path, ...], current: Theme | None) -> Theme:
    """Layer the ``extends`` entry *name* (a registered theme, or a ``.toml`` file relative to *folder*) over *current*."""
    from .theme import themes

    if name.lower().endswith(THEME_FILE_SUFFIX):
        if folder is None:
            raise ThemeError(f"extends: {name!r} is a file; read the theme with Theme.open so it resolves against "
                             "the theme file's folder")
        return load_theme_file(folder / name, chain, current)
    try:
        found = themes.get(name)
    except KeyError:
        raise ThemeError(f"extends: unknown theme {name!r}{suggest(name, themes.list())}") from None
    if current is None:
        return found
    return current.replace(palette=dict(found.palette.sources), fonts=found.fonts, roles=found.roles,
                           motion=found.motion, dark=found.dark)


def _extends(data: Mapping[str, Any]) -> tuple[str, ...] | None:
    """The ``extends`` entry as names: None when absent, one name or a list of them."""
    if "extends" not in data:
        return None
    value = data["extends"]
    if isinstance(value, (list, tuple)):
        if not value:
            raise ThemeError("extends: expected a theme name or a non-empty list of them")
        return tuple(_text("extends", item) for item in value)
    return (_text("extends", value),)


def theme_from_toml(text: str, folder: Path | None = None, chain: tuple[Path, ...] = (),
                    current: Theme | None = None) -> Theme:
    """Build a theme from TOML text; see :meth:`Theme.from_toml`. Font files and ``extends`` files resolve against
    *folder*. *current* is the theme an ``extends`` list has built so far; the text layers over it."""
    data = parse_document(text).unwrap()
    unknown = sorted(set(data) - FILE_KEYS)
    if unknown:
        raise ThemeError(f"unknown theme file keys {unknown}; expected {sorted(FILE_KEYS)}")
    names: tuple[str, ...] = _extends(data) or ()
    listed = isinstance(data.get("extends"), (list, tuple))
    if "extends" not in data and current is None:
        names = (DEFAULT_THEME,)
    base = current
    for name in names:
        base = _entry(name, folder, chain, base)
    assert base is not None
    changes = _changes(data, folder)
    if "dark" in data:
        changes["dark"] = _dark(data["dark"], folder)
    theme = base.replace(name=_text("name", data.get("name", base.name)), **changes)
    if current is not None:
        return theme
    is_file = any(n.lower().endswith(THEME_FILE_SUFFIX) for n in names)
    shown: str | tuple[str, ...] = names if listed or len(names) != 1 else names[0]
    return theme._from_file(shown, text, base if is_file or listed else None)


def _changes(data: Mapping[str, Any], folder: Path | None, prefix: str = "") -> dict[str, Any]:
    """The ``palette``, ``fonts``, ``roles`` and ``motion`` tables of *data* as ``Theme.replace`` keywords."""
    try:
        return {
            "palette": {k: read_value(f"palette.{k}", v) for k, v in _table("palette", data.get("palette", {})).items()},
            "fonts": _fonts(_table("fonts", data.get("fonts", {})), folder),
            "roles": read_roles(_table("roles", data.get("roles", {}))),
            "motion": {k: _option(f"motion.{k}", v) for k, v in _table("motion", data.get("motion", {})).items()},
        }
    except ThemeError as error:
        raise ThemeError(f"{prefix}{error}") from None


def _dark(value: object, folder: Path | None) -> object:
    """The ``dark`` entry: a registered theme name, or a table of changes over the light theme."""
    if isinstance(value, str):
        return value
    table = _table("dark", value)
    unknown = sorted(set(table) - set(DARK_KEYS))
    if unknown:
        raise ThemeError(f"dark: unknown key {unknown[0]!r}{suggest(unknown[0], DARK_KEYS)}; a [dark] table holds "
                         f"{', '.join(DARK_KEYS)}")
    return {key: item for key, item in _changes(table, folder, "dark.").items() if item}
