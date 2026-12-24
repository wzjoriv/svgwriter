"""
``ThemeData``: the tables and keys of your own a theme carries (``[frame] size = "20in"``), read as
``theme.data.frame.size`` or ``theme.data["frame.size"]``.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import TYPE_CHECKING, Any

from ..._internal._messages import suggest
from ...errors import ThemeError
from ._data import data_value

if TYPE_CHECKING:
    from .theme import Theme

__all__ = ["ThemeData"]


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
