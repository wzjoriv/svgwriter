"""
The built-in theme files: ``builtin/default.toml`` (the standard set every theme starts from, with the component
fragments it includes) and the other families, read from the package on first use and cached per name.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from types import MappingProxyType
from typing import Any

from ...errors import ThemeError
from ._constants import BUILTIN_DIR, DEFAULT_THEME, FRAGMENT_KEYS, THEME_FILE_SUFFIX
from ._schema import KeySpec, read_schema

__all__ = ["Standard", "builtin_data", "builtin_text", "flat_table", "standard"]


@dataclass(frozen=True)
class Standard:
    """The standard set: what ``default.toml`` and its fragments declare, as plain sources.

    Attributes
    ----------
    palette, motion, dimensions : mapping
        The sources of each table, by key (dimensions flat, ``"code.padding"``).
    fonts : mapping
        The ``[fonts]`` table as read.
    roles : mapping
        Every role's properties, by dotted name, in declaration order.
    schema : mapping of str to KeySpec
        The typed keys, by full key (``"dimensions.code.padding"``).
    owners : mapping of str to str
        The file each role and dimension comes from (``"default"``, ``"library/code"``), by full key.
    """

    palette: Mapping[str, Any]
    fonts: Mapping[str, Any]
    roles: Mapping[str, Mapping[str, Any]]
    motion: Mapping[str, Any]
    dimensions: Mapping[str, Any]
    schema: Mapping[str, KeySpec]
    owners: Mapping[str, str]


def _resource(path: str) -> str:
    from importlib.resources import files

    try:
        return (files("svgwriter") / path).read_text(encoding="utf-8")
    except OSError:
        raise ThemeError(f"svgwriter/{path}: the built-in theme file is missing") from None


@cache
def builtin_text(name: str) -> str:
    """The text of built-in theme *name*'s file."""
    return _resource(f"{BUILTIN_DIR}/{name}{THEME_FILE_SUFFIX}")


def _loads(text: str, path: str) -> dict[str, Any]:
    """Parse a package TOML file: with the standard library's ``tomllib`` where it has one (Python 3.11 on)."""
    try:
        import tomllib
    except ImportError:
        import tomlkit
        from tomlkit.exceptions import TOMLKitError

        try:
            return tomlkit.parse(text).unwrap()
        except TOMLKitError as error:
            raise ThemeError(f"svgwriter/{path}: {error}") from None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ThemeError(f"svgwriter/{path}: {error}") from None


@cache
def builtin_data(name: str) -> Mapping[str, Any]:
    """Built-in theme *name*'s file, parsed once."""
    return MappingProxyType(_loads(builtin_text(name), f"{BUILTIN_DIR}/{name}{THEME_FILE_SUFFIX}"))


def flat_table(table: Mapping[str, Any], where: str, prefix: str = "") -> dict[str, Any]:
    """A ``[dimensions]``-style table with nested tables as dotted keys: ``[dimensions.code] padding`` is
    ``code.padding``."""
    from ._resolve import check_role_name

    flat: dict[str, Any] = {}
    for key, value in table.items():
        if isinstance(value, Mapping):
            flat.update(flat_table(value, where, f"{prefix}{key}."))
        else:
            name = f"{prefix}{key}"
            try:
                check_role_name(name)
            except ThemeError:
                raise ThemeError(f"{where}: invalid key {name!r}: use lower-case words joined by dots, like "
                                 "'code.padding'") from None
            flat[name] = value
    return flat


def _layer(data: Mapping[str, Any], owner: str, roles: dict[str, Any], dimensions: dict[str, Any],
           schema: dict[str, KeySpec], owners: dict[str, str]) -> None:
    from ._toml_read import read_roles

    for name, properties in read_roles(data.get("roles", {})).items():
        roles[name] = {**roles.get(name, {}), **properties}
        owners.setdefault(f"roles.{name}", owner)
    for key, value in flat_table(data.get("dimensions", {}), "dimensions").items():
        dimensions[key] = value
        owners.setdefault(f"dimensions.{key}", owner)
    schema.update(read_schema(data.get("schema", {}), owner))


@cache
def standard() -> Standard:
    """The standard set, read once: ``default.toml``, then each fragment it includes, in order.

    Examples
    --------
    >>> from svgwriter.model.theme._standard import standard
    >>> base = standard()
    >>> base.dimensions["code.padding"], base.owners["dimensions.code.padding"]
    ('{dimensions.padding}', 'library/code')
    """
    data = builtin_data(DEFAULT_THEME)
    roles: dict[str, Any] = {}
    dimensions: dict[str, Any] = {}
    schema: dict[str, KeySpec] = {}
    owners: dict[str, str] = {}
    _layer(data, DEFAULT_THEME, roles, dimensions, schema, owners)
    for path in data.get("include", ()):
        fragment = _loads(_resource(path), path)
        unknown = sorted(set(fragment) - FRAGMENT_KEYS)
        if unknown:
            raise ThemeError(f"svgwriter/{path}: a fragment holds only {sorted(FRAGMENT_KEYS)}, not {unknown}")
        _layer(fragment, path.rsplit("/", 1)[0], roles, dimensions, schema, owners)
    for key in (*(f"dimensions.{k}" for k in dimensions), *(f"motion.{k}" for k in data.get("motion", {}))):
        if key not in schema:
            raise ThemeError(f"{key}: declared without a [schema] entry")
    return Standard(MappingProxyType(dict(data.get("palette", {}))), MappingProxyType(dict(data.get("fonts", {}))),
                    MappingProxyType(roles), MappingProxyType(dict(data.get("motion", {}))),
                    MappingProxyType(dimensions), MappingProxyType(schema), MappingProxyType(owners))
