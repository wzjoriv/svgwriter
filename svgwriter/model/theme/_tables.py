"""
A theme's resolved role tables (styles, effects, path effects, paints), each role worked out on first use.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import TYPE_CHECKING, Any, Generic, TypeVar

if TYPE_CHECKING:
    from ..attributes.style import Style
    from ._specs import RoleEffect, RolePaint, RolePathEffect

__all__ = ["LazyRoles", "LazySpecials", "RoleTables"]

V = TypeVar("V")


class RoleTables:
    """The resolved tables of a theme's roles, filled one role at a time by *resolve*.

    Parameters
    ----------
    roles : mapping of str to object
        The theme's role sources, in theme order.
    resolve : callable
        ``resolve(role, tables)`` works out one role and fills its entries.

    Examples
    --------
    >>> from svgwriter.model.theme._tables import RoleTables
    >>> tables = RoleTables({"a": {}, "b": {}}, lambda role, tables: tables.styles.__setitem__(role, role.upper()))
    >>> tables.ensure("b")
    >>> tables.styles
    {'b': 'B'}
    """

    __slots__ = ("_resolve", "complete", "effects", "origins", "paints", "path_effects", "roles", "styles")

    def __init__(self, roles: Mapping[str, object], resolve: Callable[[str, RoleTables], None]) -> None:
        self.roles = roles
        self._resolve = resolve
        self.styles: dict[str, Style] = {}
        self.effects: dict[str, RoleEffect] = {}
        self.path_effects: dict[str, RolePathEffect] = {}
        self.paints: dict[str, dict[str, RolePaint]] = {}
        self.origins: dict[str, dict[str, str]] = {}
        self.complete = False

    def ensure(self, role: str) -> None:
        """Work out *role* unless it is done or the theme lacks it."""
        if role not in self.styles and role in self.roles:
            self._resolve(role, self)

    def ensure_all(self) -> None:
        """Work out every role."""
        if not self.complete:
            for role in self.roles:
                self.ensure(role)
            self.complete = True


class LazyRoles(Mapping[str, "Style"]):
    """Every role's resolved style by name, each worked out when it is first read.

    Examples
    --------
    >>> import svgwriter as svg
    >>> styles = svg.themes.get("default")._styles
    >>> "line" in styles, str(styles["line"])
    (True, 'fill:none;stroke:#0f766e;stroke-width:2px')
    """

    __slots__ = ("_tables",)

    def __init__(self, tables: RoleTables) -> None:
        self._tables = tables

    def __getitem__(self, role: str) -> Style:
        self._tables.ensure(role)
        return self._tables.styles[role]

    def __contains__(self, role: object) -> bool:
        return role in self._tables.roles

    def __iter__(self) -> Iterator[str]:
        return iter(self._tables.roles)

    def __len__(self) -> int:
        return len(self._tables.roles)


class LazySpecials(Mapping[str, V], Generic[V]):
    """The roles that have an effect, a path effect or paints, with them: a role is worked out to answer for it.

    Iterating works out every role.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sketch = svg.themes.get("sketch")
    >>> "card" in sketch._path_effects, "text" in sketch._path_effects
    (True, False)
    """

    __slots__ = ("_name", "_tables")

    def __init__(self, tables: RoleTables, name: str) -> None:
        self._tables = tables
        self._name = name

    def _table(self) -> dict[str, Any]:
        table: dict[str, Any] = getattr(self._tables, self._name)
        return table

    def __getitem__(self, role: str) -> V:
        self._tables.ensure(role)
        found: V = self._table()[role]
        return found

    def __contains__(self, role: object) -> bool:
        if not isinstance(role, str):
            return False
        self._tables.ensure(role)
        return role in self._table()

    def __iter__(self) -> Iterator[str]:
        self._tables.ensure_all()
        return iter(self._table())

    def __len__(self) -> int:
        self._tables.ensure_all()
        return len(self._table())
