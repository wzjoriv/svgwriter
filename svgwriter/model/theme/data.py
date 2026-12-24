"""
``ThemeData``: the tables and keys of your own a theme carries (``[frame] size = "20in"``), read as
``theme.data.frame.size`` or ``theme.data["frame.size"]``.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from typing import TYPE_CHECKING, Any

from ..._internal._messages import suggest
from ...errors import ThemeError
from ._constants import DATA_LENGTH_RE, MAX_MAGNITUDE, REFERENCE_RE, RELATIVE_UNITS, ROLE_NAME_RE
from ._expression import evaluate, is_expression

if TYPE_CHECKING:
    from .theme import Theme

__all__ = ["ThemeData", "check_data", "data_reference", "data_value", "flat_data"]


class ThemeData(Mapping[str, Any]):
    """The tables and keys of a theme that are not the theme's own: data for the code that uses the theme.

    A theme file may hold any table besides ``[palette]``, ``[fonts]``, ``[roles]``, ``[motion]``,
    ``[dimensions]``, ``[dark]`` and ``[light]``, and any top-level key besides ``name``, ``label`` and
    ``extends``; :attr:`Theme.data <svgwriter.Theme.data>` holds them.

    Parameters
    ----------
    theme : Theme
        The theme whose data this is.
    table : str, optional
        The dotted name of one table, for the view of that table. Defaults to ``""``, every key.

    Raises
    ------
    ThemeError
        If the theme has no table *table*.

    See Also
    --------
    svgwriter.Theme.replace : ``data=`` changes keys, merged key by key.

    Notes
    -----
    Keys are dotted (``"frame.size"``), as references write them (``{frame.size}``). Attributes walk the tables
    (``data.frame.size``) and a table's name gives the view of that table, by key or attribute; use keys for names
    a mapping already has (``keys``, ``items``, ``values``, ``get``).

    Values read as written: text, numbers, true or false, and lists of them. Text that is a number with a
    length unit (``"20in"``, ``"4mm"``, ``"1.5em"``) gives a :class:`~svgwriter.Length`, usable wherever a length
    is; ``{section.key}`` references fill in, and ``=`` expressions are worked out, as in the theme's other
    tables. Referenced from a role, a dimension or an expression, a length is a number in user units.

    Examples
    --------
    >>> import svgwriter as svg
    >>> theme = svg.Theme.from_toml('[frame]\\nsize = "20in"\\nmargin = "={dimensions.padding} * 2"\\n'
    ...                             '[frame.title]\\ntext = "Sticker pack"\\nshow = true\\n')
    >>> theme.data.frame.size, theme.data["frame.margin"], theme.data.frame.title.text
    (Length(value=20.0, unit=<Unit.IN: 'in'>), 24, 'Sticker pack')
    >>> list(theme.data), dict(theme.data["frame.title"])
    (['frame.size', 'frame.margin', 'frame.title.text', 'frame.title.show'], {'text': 'Sticker pack', 'show': True})
    """

    __slots__ = ("_table", "_theme")

    def __init__(self, theme: Theme, table: str = "") -> None:
        if table and table not in theme._data_tables:
            raise ThemeError(f"theme {theme.name!r} has no table {table!r}{suggest(table, theme._data_tables)}")
        self._theme = theme
        self._table = table

    def _full(self, key: str) -> str:
        return f"{self._table}.{key}" if self._table else key

    def __getitem__(self, key: str) -> Any:
        full = self._full(key)
        theme = self._theme
        if full in theme._data_sources:
            return data_value(theme, full)
        if full in theme._data_tables:
            return ThemeData(theme, full)
        raise KeyError(f"theme {theme.name!r} has no data {full!r}"
                       f"{suggest(full, [*theme._data_sources, *sorted(theme._data_tables)])}")

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        try:
            return self[name]
        except KeyError as error:
            raise AttributeError(error.args[0]) from None

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and (self._full(key) in self._theme._data_sources
                                         or self._full(key) in self._theme._data_tables)

    def __iter__(self) -> Iterator[str]:
        prefix = f"{self._table}." if self._table else ""
        return (key.removeprefix(prefix) for key in self._theme._data_sources if key.startswith(prefix))

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def __repr__(self) -> str:
        name = f"{self._table!r}, " if self._table else ""
        return f"ThemeData({name}{{" + ", ".join(f"{key!r}: {self[key]!r}" for key in self) + "})"


def flat_data(table: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    """Tables of your own as dotted keys: ``{"frame": {"size": "20in"}}`` gives ``frame.size``; values are kept.

    Raises ThemeError for a key that is not lower-case words, so it can be referenced (``{frame.size}``).

    Examples
    --------
    >>> from svgwriter.model.theme.data import flat_data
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
    >>> from svgwriter.model.theme.data import check_data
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
            values[key] = _resolved(theme, key, theme._data_sources[key])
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


def _resolved(theme: Theme, where: str, source: object) -> Any:
    from ._typed import reference_lookup

    if isinstance(source, list):
        return tuple(_resolved(theme, f"{where}.{index + 1}", item) for index, item in enumerate(source))
    if not isinstance(source, str):
        return source
    lookup = reference_lookup(theme, where)
    whole = REFERENCE_RE.fullmatch(source.strip())
    if whole is not None:
        path = whole.group(1)
        return data_value(theme, path) if path in theme._data_sources else lookup(path)
    if is_expression(source):
        result = evaluate(source, lookup, where)
        return _length(result) if isinstance(result, str) else result
    return _length(REFERENCE_RE.sub(lambda match: _text(
        data_value(theme, match.group(1)) if match.group(1) in theme._data_sources else lookup(match.group(1))), source))


def _text(value: object) -> str:
    from ..color.color import Color

    return value.hex if isinstance(value, Color) else f"{value:g}" if isinstance(value, float) else str(value)


def _length(text: str) -> object:
    from ..units.lengths import Length

    return Length(text) if DATA_LENGTH_RE.fullmatch(text.strip()) else text
