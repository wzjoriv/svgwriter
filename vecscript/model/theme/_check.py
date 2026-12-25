"""
Checking a theme file for every problem at once (``Theme.check``, ``vecscript theme check``), where reading it
stops at the first.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..._internal._messages import suggest
from ...errors import ThemeError
from ._constants import FILE_KEYS, PACKAGE_KEYS, REFERENCE_RE, TYPED_SECTIONS

if TYPE_CHECKING:
    from ...types import PathLike
    from .theme import Theme

__all__ = ["Problem", "check_file"]

_COLUMN_RE = re.compile(r" at column (\d+) in ")


@dataclass(frozen=True)
class Problem:
    """One problem of a theme file.

    Attributes
    ----------
    key : str
        The key it is about (``"palette.accent"``, ``"dimensions.code.radius"``), or ``"file"``.
    message : str
        What is wrong, without the key.
    column : int or None
        The column in the written expression, when the problem is in one.

    Examples
    --------
    >>> from vecscript.model.theme._check import Problem
    >>> str(Problem("palette.accent", "uses palette.primary, which has an error"))
    'palette.accent: uses palette.primary, which has an error'
    """

    key: str
    message: str
    column: int | None = None

    def __str__(self) -> str:
        return f"{self.key}: {self.message}"


def _problem(key: str, error: ThemeError) -> Problem:
    """The problem *error* reports for *key*, or for the key inside it that the message names (``roles.box.fil``)."""
    message = str(error)
    inner, colon, rest = message.partition(": ")
    if colon and inner.startswith(f"{key}.") and " " not in inner:
        key, message = inner, rest
    for prefix in (f"{key}: ", f"{key.partition('.')[0]}: "):
        if message.startswith(prefix):
            message = message[len(prefix):]
            break
    found = _COLUMN_RE.search(message)
    return Problem(key, message, int(found.group(1)) if found else None)


class _Checker:
    """Works out each key of a table on its own, so one bad key does not hide the others."""

    def __init__(self) -> None:
        self.problems: list[Problem] = []
        self.failed: set[str] = set()

    def fail(self, problem: Problem) -> None:
        self.problems.append(problem)
        self.failed.add(problem.key)

    def table(self, section: str, sources: Mapping[str, object], check: Callable[[str], None]) -> list[str]:
        """The keys of *section* that work, in order; *check* raises ThemeError for one that does not.

        Keys are worked out after the keys they use, and a key using a failed key reports that instead of its own
        error. An empty *section* is the tables of your own, whose keys are their full names.
        """
        state: dict[str, bool | None] = {}

        def visit(key: str) -> bool:
            if key in state:
                return state[key] is not False
            state[key] = None
            source = sources[key]
            full = f"{section}.{key}" if section else key
            for path in REFERENCE_RE.findall(source) if isinstance(source, str) else ():
                head, _, name = path.partition(".")
                if head == section and name in sources:
                    visit(name)
                if not section and path in sources:
                    visit(path)
                if path in self.failed:
                    self.fail(Problem(full, f"uses {path}, which has an error"))
                    state[key] = False
                    return False
            try:
                check(key)
                state[key] = True
            except ThemeError as error:
                self.fail(_problem(full, error))
                state[key] = False
            return bool(state[key])

        return [key for key in sources if visit(key)]


def _read(checker: _Checker, section: str, table: Mapping[str, Any],
          read: Callable[[str, Any], object]) -> dict[str, object]:
    values: dict[str, object] = {}
    for key, value in table.items():
        full = f"{section}.{key}" if section else key
        try:
            values[key] = read(full, value)
        except ThemeError as error:
            checker.fail(_problem(full, error))
    return values


def _own_keys(checker: _Checker, table: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """The tables of your own as dotted keys, each invalid key reported and left out."""
    from ._data import flat_data

    flat: dict[str, Any] = {}
    for key, value in table.items():
        name = f"{prefix}{key}"
        try:
            flat_data({key: None}, prefix)
        except ThemeError as error:
            checker.fail(_problem(name, error))
            continue
        if isinstance(value, Mapping):
            flat.update(_own_keys(checker, value, f"{name}."))
        else:
            flat[name] = value
    return flat


def _working_data(checker: _Checker, theme: Theme, owned: Mapping[str, object]) -> dict[str, object]:
    """The keys of your own *owned* that work over *theme*, each problem reported to *checker*."""
    kept: dict[str, object] = {}

    def check(key: str) -> None:
        theme.replace(data={**kept, key: owned[key]})
        kept[key] = owned[key]

    checker.table("", owned, check)
    return kept


def _table(checker: _Checker, data: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    value = data.get(key, {})
    if isinstance(value, Mapping):
        return value
    checker.fail(Problem(key, f"expected a table, got {value!r}"))
    return {}


def check_file(path: PathLike) -> list[Problem]:
    """Every problem of the theme file at *path*; see :meth:`Theme.check <vecscript.Theme.check>`."""
    from ._palette import flat_palette
    from ._resolve import resolve_role
    from ._standard import flat_table, standard
    from ._toml_read import (
        _fonts,
        _typed_value,
        parse_document,
        read_data_value,
        read_roles,
        read_value,
        side_changes,
        theme_from_data,
        typo_hint,
    )

    file = Path(os.fspath(path))
    try:
        data = parse_document(file.read_text(encoding="utf-8")).unwrap()
    except OSError as error:
        return [Problem("file", str(error.strerror or error))]
    except ThemeError as error:
        return [Problem("file", str(error))]
    checker = _Checker()
    for key in sorted(set(data) & PACKAGE_KEYS):
        checker.fail(Problem(key, "only the built-in theme files use it"))
    own = {key: value for key, value in data.items() if key not in FILE_KEYS | PACKAGE_KEYS}
    for key, value in own.items():
        hint = typo_hint(key, value)
        if hint:
            checker.fail(Problem(key, f"read as a table of your own{hint}"))
    owned = _read(checker, "", _own_keys(checker, own), read_data_value)
    try:
        theme: Theme = theme_from_data({key: data[key] for key in ("name", "extends") if key in data}, file.parent)
    except ThemeError as error:
        checker.fail(_problem("extends", error))
        return checker.problems
    if "fonts" in data:
        try:
            theme = theme.replace(fonts=_fonts(_table(checker, data, "fonts"), file.parent))
        except ThemeError as error:
            checker.fail(_problem("fonts", error))
    theme = theme.replace(data=_working_data(_Checker(), theme, owned))
    schema = standard().schema
    for section in ("palette", *TYPED_SECTIONS):
        table = _table(checker, data, section)
        try:
            flat = flat_table(table, section) if section == "dimensions" else flat_palette(table) \
                if section == "palette" else dict(table)
        except ThemeError as error:
            checker.fail(_problem(section, error))
            continue
        if section != "palette":
            declared = [key.removeprefix(f"{section}.") for key in schema if key.startswith(f"{section}.")]
            for key in [key for key in flat if f"{section}.{key}" not in schema]:
                checker.fail(Problem(f"{section}.{key}", f"unknown key{suggest(key, declared)}"))
                del flat[key]
        values = _read(checker, section, flat, read_value if section == "palette" else _typed_value)
        kept: dict[str, object] = {}

        def check(key: str, section: str = section, values: dict[str, object] = values,
                  kept: dict[str, object] = kept, base: Theme = theme) -> None:
            base.replace(**{section: {**kept, key: values[key]}})  # type: ignore[arg-type]
            kept[key] = values[key]

        checker.table(section, values, check)
        theme = theme.replace(**{section: kept})  # type: ignore[arg-type]
    theme = theme.replace(data=_working_data(checker, theme, owned))
    try:
        roles = read_roles(_table(checker, data, "roles"))
    except ThemeError as error:
        checker.fail(_problem("roles", error))
        roles = {}
    for name, properties in roles.items():
        used = [found for value in properties.values() if isinstance(value, str)
                for found in REFERENCE_RE.findall(value) if found in checker.failed]
        if used:
            checker.fail(Problem(f"roles.{name}", f"uses {used[0]}, which has an error"))
            continue
        try:
            resolve_role(theme, name, properties, specials={})
        except ThemeError as error:
            checker.fail(_problem(f"roles.{name}", error))
    for scheme in ("dark", "light"):
        if scheme in data:
            try:
                changes = side_changes(data[scheme], scheme, file.parent)
                paired = theme.replace(dark=changes) if scheme == "dark" else theme.replace(light=changes)
                built = paired.side(scheme)
                for key in built.palette:
                    built.palette[key]
            except ThemeError as error:
                checker.fail(_problem(scheme, error))
    return checker.problems
