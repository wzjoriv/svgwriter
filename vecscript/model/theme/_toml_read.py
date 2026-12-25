"""
Reading TOML theme files: checking their keys and turning their values into theme sources.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..._internal._messages import suggest
from ...errors import ThemeError
from ..color.color import Color
from ._constants import (
    ARRAY_CHANNELS,
    ARRAY_INTEGER_MAX,
    DEFAULT_THEME,
    EFFECT_KEY,
    EFFECT_TABLE_KEYS,
    FILE_FONT_KEYS,
    FILE_KEYS,
    FONT_TABLES,
    MAX_MAGNITUDE,
    PACKAGE_KEYS,
    PAINT_KINDS,
    PAINT_SPEC_PROPERTIES,
    REMOVED_THEMES,
    SCHEMES,
    SIDE_KEYS,
    TABLE_FILE_KEYS,
    THEME_FILE_SUFFIX,
)
from ._specs import child_role_error

if TYPE_CHECKING:
    import tomlkit

    from .theme import Theme

__all__ = ["parse_document", "read_data", "read_data_value", "read_property", "read_roles", "load_theme_file", "read_value", "side_changes",
           "theme_from_data", "theme_from_toml", "typo_hint"]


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
        effect = key in EFFECT_TABLE_KEYS
        if not any(marker in value for marker in (("name",) if effect else PAINT_KINDS)):
            example = ('{name = "drop_shadow"}' if key == EFFECT_KEY else '{name = "roughen"}') if effect \
                else '{gradient = "theme"}'
            raise child_role_error(where, "name" if effect else " or ".join(PAINT_KINDS), example)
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


def _removed(name: str) -> str:
    """How an ``extends`` entry names the theme removed name *name* became."""
    parts = dict(part.strip().split("=") for part in REMOVED_THEMES[name].split(","))
    theme = parts["theme"].strip("'")
    if "color_scheme" not in parts:
        return f'"{theme}"'
    return f'{{theme = "{theme}", color_scheme = "{parts["color_scheme"].strip(chr(39))}"}}'



def _entry(entry: str | tuple[str, str], folder: Path | None, chain: tuple[Path, ...], current: Theme | None) -> Theme:
    """Layer the ``extends`` entry (a registered theme, a ``.toml`` file relative to *folder*, or a theme name and
    the side of it to take) over *current*."""
    from .theme import themes

    name, scheme = (entry, None) if isinstance(entry, str) else entry
    if name.lower().endswith(THEME_FILE_SUFFIX):
        if folder is None:
            raise ThemeError(f"extends: {name!r} is a file; read the theme with Theme.open so it resolves against "
                             "the theme file's folder")
        found = load_theme_file(folder / name, chain, current if scheme is None else None)
        if scheme is None:
            return found
        found = found.side(scheme)
    else:
        if name in REMOVED_THEMES:
            raise ThemeError(f"extends: theme {name!r} is now {REMOVED_THEMES[name]}; write extends = {_removed(name)}")
        try:
            found = themes.get(name)
        except KeyError:
            raise ThemeError(f"extends: unknown theme {name!r}{suggest(name, themes.list())}") from None
        if scheme is not None:
            found = found.side(scheme)
    if current is None:
        return found
    return current.replace(palette=dict(found.palette.sources), fonts=found.fonts, roles=found.roles.sources,
                           motion=dict(found._motion_sources), dimensions=dict(found._dimension_sources),
                           data=dict(found._data_sources),
                           dark=found._dark_source or "none", light=found._light_source or "none")


def _extends_entry(value: object) -> str | tuple[str, str]:
    """One ``extends`` entry: a name, or a table ``{theme = "default", color_scheme = "dark"}`` for one side."""
    if not isinstance(value, Mapping):
        return _text("extends", value)
    unknown = sorted(set(value) - {"theme", "color_scheme"})
    if unknown or "theme" not in value:
        raise ThemeError('extends: a table names a theme and the side to take, as {theme = "default", '
                         f'color_scheme = "dark"}}; got {dict(value)!r}')
    scheme = _text("extends.color_scheme", value.get("color_scheme", "light"))
    if scheme not in SCHEMES:
        raise ThemeError(f"extends.color_scheme: expected 'light' or 'dark', got {scheme!r}{suggest(scheme, SCHEMES)}")
    return (_text("extends.theme", value["theme"]), scheme)


def _extends(data: Mapping[str, Any]) -> tuple[str | tuple[str, str], ...] | None:
    """The ``extends`` entry as entries: None when absent, one entry or a list of them."""
    if "extends" not in data:
        return None
    value = data["extends"]
    if isinstance(value, (list, tuple)):
        if not value:
            raise ThemeError("extends: expected a theme name or a non-empty list of them")
        return tuple(_extends_entry(item) for item in value)
    return (_extends_entry(value),)


def theme_from_toml(text: str, folder: Path | None = None, chain: tuple[Path, ...] = (),
                    current: Theme | None = None) -> Theme:
    """Build a theme from TOML text; see :meth:`Theme.from_toml`. Font files and ``extends`` files resolve against
    *folder*. *current* is the theme an ``extends`` list has built so far; the text layers over it."""
    return theme_from_data(parse_document(text).unwrap(), folder, chain, current, text=text)


def theme_from_data(data: Mapping[str, Any], folder: Path | None = None, chain: tuple[Path, ...] = (),
                    current: Theme | None = None, *, text: str | None = None, package: bool = False) -> Theme:
    """Build a theme from a parsed theme file; see :func:`theme_from_toml`. *package* allows the keys only the
    built-in files use (``include``, ``schema``); *text* is the file's text, kept for :meth:`Theme.save`."""
    allowed = FILE_KEYS | PACKAGE_KEYS if package else FILE_KEYS
    for key in sorted(set(data) & PACKAGE_KEYS - allowed):
        raise ThemeError(f"{key}: only the built-in theme files use it; a theme file holds {sorted(FILE_KEYS)}")
    own = {key: value for key, value in data.items() if key not in allowed}
    for key, value in own.items():
        hint = typo_hint(key, value)
        if hint:
            warnings.warn(f"theme file: [{key}] is read as a table of your own{hint}", UserWarning, stacklevel=2)
    names: tuple[str | tuple[str, str], ...] = _extends(data) or ()
    listed = isinstance(data.get("extends"), (list, tuple))
    if "extends" not in data and current is None:
        names = (DEFAULT_THEME,)
    base = current
    for name in names:
        base = _entry(name, folder, chain, base)
    assert base is not None
    changes = _changes(data, folder)
    if own:
        changes["data"] = read_data(own)
    for scheme in ("dark", "light"):
        if scheme in data:
            changes[scheme] = side_changes(data[scheme], scheme, folder)
    if "label" in data:
        changes["label"] = _text("label", data["label"])
    theme = base.replace(name=_text("name", data.get("name", base.name)), **changes)
    if current is not None:
        return theme
    is_file = any((n if isinstance(n, str) else n[0]).lower().endswith(THEME_FILE_SUFFIX) for n in names)
    if listed or len(names) != 1:
        return theme._from_file(names, text, base)  # type: ignore[arg-type]
    name, scheme = (names[0], None) if isinstance(names[0], str) else names[0]
    return theme._from_file(name, text, base if is_file else None, scheme)


def typo_hint(key: str, value: object) -> str:
    """``"; did you mean 'palette'?"`` when the table *key* of your own is named close to a known table, else ``""``."""
    return suggest(key, TABLE_FILE_KEYS) if isinstance(value, Mapping) else ""


def read_data(table: Mapping[str, Any]) -> dict[str, object]:
    """The tables and keys of your own of a file, as dotted keys to values: text, numbers, true or false, lists."""
    from ._data import flat_data

    return {key: read_data_value(key, value) for key, value in flat_data(table).items()}


def read_data_value(where: str, value: object) -> object:
    """One value of your own tables from a file: text, a finite number, true or false, or a list of them."""
    if isinstance(value, list):
        return [read_data_value(f"{where}.{index + 1}", item) for index, item in enumerate(value)]
    if isinstance(value, bool):
        return value
    if isinstance(value, Mapping):
        raise ThemeError(f"{where}: a list of tables is not supported; use a table per entry")
    try:
        return read_value(where, value)
    except ThemeError:
        raise ThemeError(f"{where}: unsupported value {value!r}; use text, a number, true or false, or a list of "
                         "them") from None


def _typed_value(where: str, value: object) -> object:
    """One ``[dimensions]`` or ``[motion]`` value: text, a number, or a list of them (never a color)."""
    if isinstance(value, list):
        return [_typed_value(f"{where}.{index + 1}", item) for index, item in enumerate(value)]
    if isinstance(value, bool):
        raise ThemeError(f"{where}: expected a number or text, got {value!r}")
    return read_value(where, value)


def _changes(data: Mapping[str, Any], folder: Path | None, prefix: str = "") -> dict[str, Any]:
    """The ``palette``, ``fonts``, ``roles``, ``motion`` and ``dimensions`` tables of *data* as ``Theme.replace``
    keywords."""
    from ._palette import flat_palette
    from ._standard import flat_table

    try:
        return {
            "palette": {k: read_value(f"palette.{k}", v)
                        for k, v in flat_palette(_table("palette", data.get("palette", {}))).items()},
            "fonts": _fonts(_table("fonts", data.get("fonts", {})), folder),
            "roles": read_roles(_table("roles", data.get("roles", {}))),
            "motion": {k: _typed_value(f"motion.{k}", v) for k, v in _table("motion", data.get("motion", {})).items()},
            "dimensions": {k: _typed_value(f"dimensions.{k}", v)
                           for k, v in flat_table(_table("dimensions", data.get("dimensions", {})), "dimensions").items()},
        }
    except ThemeError as error:
        raise ThemeError(f"{prefix}{error}") from None


def side_changes(value: object, scheme: str, folder: Path | None) -> str | dict[str, Any]:
    """A ``dark`` or ``light`` entry: a registered theme name (whose side it takes), or a table of changes."""
    if isinstance(value, str):
        return value
    table = _table(scheme, value)
    if "dimensions" in table:
        raise ThemeError(f"{scheme}.dimensions: a {scheme} side keeps the dimensions of the theme it belongs to; set "
                         "[dimensions] on the theme itself")
    unknown = sorted(set(table) - set(SIDE_KEYS))
    if unknown:
        hint = suggest(unknown[0], SIDE_KEYS) or "; tables of your own go on the theme itself, for both sides"
        raise ThemeError(f"{scheme}: unknown key {unknown[0]!r}{hint}; a [{scheme}] table holds {', '.join(SIDE_KEYS)}")
    changes: dict[str, Any] = {key: item for key, item in _changes(table, folder, f"{scheme}.").items()
                               if item and key != "dimensions"}
    if "label" in table:
        changes["label"] = _text(f"{scheme}.label", table["label"])
    return changes
