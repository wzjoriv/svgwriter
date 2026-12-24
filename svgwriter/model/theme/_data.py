"""
Reading the tables of your own a theme carries: flattening, checking and resolving their values.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from ...errors import ThemeError
from ._constants import DATA_LENGTH_RE, MAX_MAGNITUDE, REFERENCE_RE, RELATIVE_UNITS, ROLE_NAME_RE
from ._expression import evaluate, is_expression

if TYPE_CHECKING:
    from .theme import Theme

__all__ = ["check_data", "data_length", "data_reference", "data_text", "data_value", "flat_data", "resolved_data"]


def flat_data(table: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Tables of your own as dotted keys: ``{"frame": {"size": "20in"}}`` gives ``frame.size``; values are kept.

    Raises ThemeError for a key that is not lower-case words, so it can be referenced (``{frame.size}``).

    Examples
    --------
    >>> from svgwriter.model.theme._data import flat_data
    >>> flat_data({"frame": {"size": "20in", "title": {"show": True}}, "version": 2})
    {'frame.size': '20in', 'frame.title.show': True, 'version': 2}
    """
    flat: dict[str, Any] = {}
    for key, value in table.items():
        name = f"{prefix}{key}"
        if not isinstance(key, str) or ROLE_NAME_RE.fullmatch(name) is None:
            raise ThemeError(f"{name}: invalid key {key!r}; use lower-case words and underscores, joined by dots "
                             "(frame.page_size)")
        if isinstance(value, Mapping):
            flat.update(flat_data(value, f"{name}."))
        else:
            flat[name] = value
    return flat


def check_data(where: str, value: object) -> object:
    """One value of your own tables as a theme keeps it: text, a finite number, true or false, or a list of them
    (a :class:`~svgwriter.Length` is kept as its text).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.theme._data import check_data
    >>> check_data("frame.sizes", [svg.Length("2in"), 3, "a"])
    ['2in', 3, 'a']
    """
    from ..units.lengths import Length

    if isinstance(value, Length):
        return str(value)
    if isinstance(value, (list, tuple)):
        return [check_data(f"{where}.{index + 1}", item) for index, item in enumerate(value)]
    if isinstance(value, (bool, str)):
        return value
    if isinstance(value, (int, float)):
        if not math.isfinite(value) or abs(value) > MAX_MAGNITUDE:
            raise ThemeError(f"{where}: {value} is not a finite number up to {MAX_MAGNITUDE:g}")
        return value
    raise ThemeError(f"{where}: unsupported value {value!r}; use text, a number, true or false, or a list of them")


def data_value(theme: Theme, key: str) -> Any:
    """The value of the data *key* of *theme*, worked out once: references filled in, expressions evaluated, lengths
    read as :class:`~svgwriter.Length`."""
    values = theme._data_values
    if key not in values:
        with theme._resolving.entering(key):
            values[key] = resolved_data(theme, key, theme._data_sources[key])
    return values[key]


def data_reference(theme: Theme, path: str) -> object:
    """The data key *path* of *theme* as a reference gives it to a role, a dimension or an expression: a length as a
    number in user units (a percentage as its text), other values as they are."""
    from ..units.lengths import Length

    value = data_value(theme, path)
    if isinstance(value, Length):
        if value.unit.value in RELATIVE_UNITS - {"em", "ex"}:
            return str(value)
        result = value.to_user_units(font_size=float(theme.fonts.sizes.get("text", 16.0)))
        return int(result) if result.is_integer() else result
    return value


def resolved_data(theme: Theme, where: str, source: object) -> Any:
    from ._typed import reference_lookup

    if isinstance(source, list):
        return tuple(resolved_data(theme, f"{where}.{index + 1}", item) for index, item in enumerate(source))
    if not isinstance(source, str):
        return source
    lookup = reference_lookup(theme, where)
    whole = REFERENCE_RE.fullmatch(source.strip())
    if whole is not None:
        path = whole.group(1)
        return data_value(theme, path) if path in theme._data_sources else lookup(path)
    if is_expression(source):
        result = evaluate(source, lookup, where)
        return data_length(result) if isinstance(result, str) else result
    return data_length(REFERENCE_RE.sub(lambda match: data_text(
        data_value(theme, match.group(1)) if match.group(1) in theme._data_sources else lookup(match.group(1))), source))


def data_text(value: object) -> str:
    from ..color.color import Color

    return value.hex if isinstance(value, Color) else f"{value:g}" if isinstance(value, float) else str(value)


def data_length(text: str) -> object:
    from ..units.lengths import Length

    return Length(text) if DATA_LENGTH_RE.fullmatch(text.strip()) else text
