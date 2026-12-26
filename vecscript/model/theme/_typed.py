"""
The typed theme tables, ``[dimensions]`` and ``[motion]``: each key worked out once per theme against its
``[schema]`` kind, with ``{section.key}`` references, ``=`` expressions and unit conversion.
"""

from __future__ import annotations

import difflib
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from ..._internal._messages import suggest
from ...errors import ThemeError
from ._constants import TYPED_SECTIONS
from ._expression import evaluate
from ._schema import check_typed
from ._standard import standard

if TYPE_CHECKING:
    from .theme import Theme

__all__ = ["reference_lookup", "resolve_typed", "typed_sources"]


def typed_sources(theme: Theme, section: str) -> Mapping[str, Any]:
    """The sources of *section* (``"dimensions"`` or ``"motion"``) of *theme*, by key."""
    return theme._dimension_sources if section == "dimensions" else theme._motion_sources  # type: ignore[return-value]


def _close(path: str, keys: list[str]) -> str:
    found = difflib.get_close_matches(path, keys, n=2)
    return f"; did you mean {' or '.join('{' + key + '}' for key in found)}?" if found else ""


def reference_lookup(theme: Theme, where: str, local: tuple[str, Callable[[str], object]] | None = None) -> Callable[[str], object]:
    """A function giving the value of a ``{section.key}`` reference for *where*: palette, fonts, dimensions, motion.

    *local* is the section being worked out and how to get one of its keys, which may not be ready on *theme* yet.
    """
    def lookup(path: str) -> object:
        section, _, key = path.partition(".")
        if local is not None and section == local[0]:
            if key in typed_sources(theme, section):
                return local[1](key)
            raise ThemeError(f"{where}: unknown reference {{{path}}}"
                             f"{_close(path, [f'{section}.{k}' for k in typed_sources(theme, section)])}")
        if section == "palette" and theme._palette is None:
            raise ThemeError(f"{where}: {{{path}}} is not ready here; a palette color cannot use a key of your own "
                             "tables that uses the palette")
        if section == "palette" and key in theme.palette:
            return theme.palette[key]
        if section == "fonts":
            try:
                return theme.fonts.lookup(key)
            except ThemeError:
                pass
        if section in TYPED_SECTIONS:
            values = theme._dimensions if section == "dimensions" else theme._motion
            if values is not None and key in values:
                return values[key]
            if values is None and section == "motion":
                raise ThemeError(f"{where}: {{{path}}} is not ready here; dimensions cannot use motion values")
            if values is None:
                raise ThemeError(f"{where}: {{{path}}} is not ready here; a dimension cannot use a key of your own "
                                 "tables that uses dimensions")
            raise ThemeError(f"{where}: unknown reference {{{path}}}{_close(path, [f'{section}.{k}' for k in values])}")
        if path in theme._data_sources:
            from ._data import data_reference

            return data_reference(theme, path)
        raise ThemeError(f"{where}: unknown reference {{{path}}}{_close(path, list(theme._data_sources))}")

    return lookup


def resolve_typed(theme: Theme, section: str) -> dict[str, Any]:
    """Every key of *section* of *theme*, worked out: numbers in their unit, choice names.

    Raises
    ------
    ThemeError
        For a key no ``[schema]`` declares (with the closest ones), a reference cycle, a value of the wrong kind or out
        of range; the message names the key and, for an expression, quotes it with a column.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme._typed import resolve_typed
    >>> theme = vs.themes.default.replace(dimensions={"code": {"padding": "1em"}})
    >>> resolve_typed(theme, "dimensions")["code.padding"]
    14.0
    """
    sources = typed_sources(theme, section)
    specs = standard().schema
    declared = [key.removeprefix(f"{section}.") for key in specs if key.startswith(f"{section}.")]
    for key in sources:
        if f"{section}.{key}" not in specs:
            raise ThemeError(f"{section}: unknown key {key!r}{suggest(key, declared)}")
    values: dict[str, Any] = {}
    em = float(theme.fonts.sizes.get("text", 16.0))

    def value(key: str) -> object:
        if key in values:
            return values[key]
        where = f"{section}.{key}"
        with theme._resolving.entering(where):
            lookup = reference_lookup(theme, where, (section, value))
            values[key] = check_typed(specs[where], where, sources[key],
                                      lambda text, factors: evaluate(text, lookup, where, factors), lookup, em)
        return values[key]

    for key in sources:
        value(key)
    return {key: values[key] for key in sources}
