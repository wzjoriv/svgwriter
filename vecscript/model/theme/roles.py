"""
``Roles`` and ``Role``: a theme's roles read with dots (``theme.roles.sheet.note``) or by name
(``theme.roles["sheet.note"]``), each role's look readable in code and given to ``as_role``.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, TypeVar, overload

from ..._internal._pictured import Pictured
from ...errors import ThemeError
from ._palette import dotted_tables
from ._validate import role_hint

if TYPE_CHECKING:
    from ...types import RoleSource
    from ..attributes.style import Style
    from ..color.color import Color
    from .theme import Theme

__all__ = ["Role", "Roles", "as_role_name"]

T = TypeVar("T")


class Roles(Mapping[str, "Role"]):
    """Every role of a theme, standard roles included: :attr:`Theme.roles <vecscript.Theme.roles>`.

    Parameters
    ----------
    theme : Theme
        The theme whose roles these are.

    See Also
    --------
    Role : One role, its look and the roles below it.
    vecscript.Element.as_role : Marks an element with a role, by name or :class:`Role`.

    Notes
    -----
    Keys are the full dotted names (``"sheet.note"``), as theme files make them from nested tables
    (``[roles.sheet.note]``); each value is a :class:`Role`. Attributes walk the names: ``roles.sheet`` is the
    role ``sheet``, or the group of roles below it when the theme has none of that name, and ``roles.sheet.note``
    the role inside it. Use keys for names a mapping already has (``keys``, ``items``, ``values``, ``get``) and
    for ``sources``.

    A name the theme lacks raises, suggesting the closest names: ``KeyError`` for a key, ``AttributeError``
    for an attribute.

    Examples
    --------
    >>> import vecscript as vs
    >>> theme = vs.Theme.from_toml('[roles.sheet]\\nfill = "white"\\n[roles.sheet.note]\\nstroke = "gold"\\n')
    >>> note = theme.roles.sheet.note
    >>> note.name, str(note.fill), str(note.stroke)
    ('sheet.note', 'white', 'gold')
    >>> theme.roles["sheet.note"] == note, "sheet.note" in theme.roles
    (True, True)
    >>> theme.roles.sheet.nte
    Traceback (most recent call last):
    ...
    AttributeError: theme 'default' has no role 'sheet.nte'; did you mean 'sheet.note' or 'sheet' or 'chart.note'?
    """

    __slots__ = ("_theme",)

    def __init__(self, theme: Theme) -> None:
        self._theme = theme

    @property
    def sources(self) -> Mapping[str, RoleSource]:
        """Every role's source as given: a style mapping, or a function of the theme that returns one.

        Examples
        --------
        >>> import vecscript as vs
        >>> dict(vs.themes.default.replace(roles={"badge": {"fill": "gold"}}).roles.sources["badge"])
        {'fill': 'gold'}
        """
        return self._theme._roles

    def __getitem__(self, name: str) -> Role:
        theme = self._theme
        if name in theme._roles:
            return Role(theme, name)
        raise KeyError(f"theme {theme.name!r} has no role {name!r}{role_hint(name, theme._roles)}")

    def __getattr__(self, name: str) -> Role:
        if name.startswith("_"):
            raise AttributeError(name)
        return Role._node(self._theme, name)

    def __contains__(self, name: object) -> bool:
        return (name.name if isinstance(name, Role) else name) in self._theme._roles

    def __iter__(self) -> Iterator[str]:
        return iter(self._theme._roles)

    def __len__(self) -> int:
        return len(self._theme._roles)

    def __repr__(self) -> str:
        return f"Roles({self._theme.name!r}, {len(self)} roles)"


class Role(Pictured):
    """One role of a theme, read with dots (``theme.roles.sheet.note``) or from :meth:`Theme.resolve <vecscript.Theme.resolve>`.

    A role is a name in a theme's vocabulary. Its properties read its look in that theme, and where each value
    of it comes from (``origins``, ``chain``); wherever a role
    name goes (``el.as_role``, ``role=`` keywords, a layout's ``fill``), the role stands for its name, so what
    it marks follows the theme in effect there, as a name does.

    Parameters
    ----------
    theme : Theme
        The theme the role is read from.
    name : str
        The role's dotted name (``"sheet.note"``), or a group of roles the theme has below that name.

    Raises
    ------
    ThemeError
        If *theme* has no role *name* nor any role below it.

    See Also
    --------
    Roles : Every role of a theme.
    vecscript.Theme.resolve : The role of a name, as ``theme.roles[name]`` but for roles only, not groups.

    Notes
    -----
    The attribute of a role is the role below it (``roles.code.keyword``). A name that is not a Python
    identifier (``chart.series.1``), or that a role already has as a property (``name``, ``style``, ``fill``,
    ...), is reached by key: ``theme.roles["chart.series.1"]``. A group the theme has no role of its own for
    (``roles.chart``) leads to the roles below it but has no style: reading one, or giving it as a role,
    raises ThemeError.

    Given to the element of a document whose theme lacks the role, it raises as that name does: on
    ``as_role`` when the theme is known, else when the document is written.

    Examples
    --------
    >>> import vecscript as vs
    >>> head = vs.themes.default.replace(roles={"man": {"stroke": "black", "head": {"fill": "tan"}}}).roles.man.head
    >>> head.name, str(head.fill), str(head.stroke), str(head.style)
    ('man.head', 'tan', 'black', 'stroke:black;fill:tan')
    >>> head.chain, dict(head.origins)
    (('man', 'man.head'), {'stroke': 'man', 'fill': 'man.head'})
    >>> vs.circle(0, 0, 5).as_role(head).classes
    ['role-man-head']
    """

    __slots__ = ("_name", "_theme")

    def __vecscript__(self) -> Any:
        """A sample in the role's style, the roles it inherits from and a table of its properties (notebook display)."""
        from ..._internal._previews import role_picture

        return role_picture(self)

    def __init__(self, theme: Theme, name: str) -> None:
        if name not in theme._roles and name not in Role._groups(theme):
            raise ThemeError(f"theme {theme.name!r} has no role {name!r}"
                             f"{role_hint(name, dict.fromkeys([*theme._roles, *sorted(Role._groups(theme))]))}")
        self._theme = theme
        self._name = name

    @property
    def name(self) -> str:
        """The dotted name, as ``as_role`` and theme files write it."""
        return self._name

    @property
    def theme(self) -> Theme:
        """The theme the role is read from."""
        return self._theme

    @property
    def source(self) -> RoleSource:
        """The role's own source as the theme gives it, before inheritance: a style mapping or a function.

        Examples
        --------
        >>> import vecscript as vs
        >>> dict(vs.themes.default.roles.line.source)
        {'fill': 'none', 'stroke': '{palette.primary}', 'stroke-width': 2.0}
        """
        return self._theme._roles[self._check()]

    @property
    def style(self) -> Style:
        """The resolved style, inherited values included (a copy, as :meth:`Theme.style <vecscript.Theme.style>`).

        Examples
        --------
        >>> import vecscript as vs
        >>> str(vs.themes.default.roles.line.style)
        'fill:none;stroke:#0f766e;stroke-width:2px'
        """
        return self._theme.style(self._check())

    @property
    def origins(self) -> Mapping[str, str]:
        """Each property of :attr:`style` (``effect`` and ``path-effect`` included) to the role that set it.

        Examples
        --------
        >>> import vecscript as vs
        >>> theme = vs.themes.default.replace(roles={"badge": {"stroke": "red", "icon": {"fill": "blue"}}})
        >>> dict(theme.roles.badge.icon.origins)
        {'stroke': 'badge', 'fill': 'badge.icon'}
        """
        from ._resolve import role_source

        name = self._check()
        theme = self._theme
        found = theme._origins.get(name)
        if found is None and theme._styles.get(name) is not None:
            found = theme._origins.get(name)
        if found is None:
            found = dict.fromkeys(role_source(theme, f"roles.{name}", theme._roles[name]), name)
            theme._origins[name] = found
        return MappingProxyType(found)

    @property
    def chain(self) -> tuple[str, ...]:
        """The roles merged into :attr:`style`, outermost first and this role last.

        A dotted role inherits from each dotted prefix the theme has as a role; a state role (``button.hover``)
        is its own chain, as CSS applies it over its parent's rule.

        Examples
        --------
        >>> import vecscript as vs
        >>> theme = vs.themes.default.replace(roles={"badge": {"stroke": "red", "icon": {"fill": "blue"}}})
        >>> theme.roles.badge.icon.chain
        ('badge', 'badge.icon')
        """
        from .theme import role_chain

        return role_chain(self._check(), self._theme._roles)

    @property
    def fill(self) -> Color | str | None:
        """The resolved ``fill``: a :class:`~vecscript.Color`, a keyword such as ``"none"``, or None when unset.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.default.roles.card.fill.hex, vs.themes.default.roles.line.fill
        ('#f4f6f8', 'none')
        """
        return self.style.get("fill")  # type: ignore[return-value]

    @property
    def stroke(self) -> Color | str | None:
        """The resolved ``stroke``: a :class:`~vecscript.Color`, a keyword such as ``"none"``, or None when unset.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.default.roles.line.stroke.hex
        '#0f766e'
        """
        return self.style.get("stroke")  # type: ignore[return-value]

    @property
    def effect(self) -> Mapping[str, object] | None:
        """The effect the role applies (``name`` and options), or None; see :meth:`Theme.effect <vecscript.Theme.effect>`.

        Examples
        --------
        >>> import vecscript as vs
        >>> dict(vs.themes.default.roles.card.effect)
        {'name': 'elevation', 'level': 1}
        """
        return self._theme.effect(self._check())

    @property
    def path_effect(self) -> Mapping[str, object] | None:
        """The path effect that reshapes the role's shapes, or None; see :meth:`Theme.path_effect <vecscript.Theme.path_effect>`.

        Examples
        --------
        >>> import vecscript as vs
        >>> dict(vs.themes.sketch.roles.box.path_effect)
        {'name': 'roughen', 'segment': 8, 'deviation': 1.0}
        """
        return self._theme.path_effect(self._check())

    @property
    def attributes(self) -> dict[str, object]:
        """The geometry the role sets as attributes (``rx``, ``ry``, ``r``); see :meth:`Theme.attributes <vecscript.Theme.attributes>`.

        Examples
        --------
        >>> import vecscript as vs
        >>> vs.themes.default.roles.card.attributes
        {'rx': 8}
        """
        return self._theme.attributes(self._check())

    def __getattr__(self, name: str) -> Role:
        if name.startswith("_"):
            raise AttributeError(name)
        return Role._node(self._theme, f"{self._name}.{name}")

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Role):
            return NotImplemented
        return self._name == other._name and self._theme == other._theme

    def __hash__(self) -> int:
        return hash(self._name)

    def __repr__(self) -> str:
        return f"Role({self._name!r}, theme={self._theme.name!r})"

    @staticmethod
    def _node(theme: Theme, name: str) -> Role:
        """The role or group *name* of *theme*, for attribute access: AttributeError when it has neither."""
        try:
            return Role(theme, name)
        except ThemeError as error:
            raise AttributeError(str(error)) from None

    @staticmethod
    def _groups(theme: Theme) -> frozenset[str]:
        """The dotted prefixes of *theme*'s role names (``chart``, ``chart.series`` of ``chart.series.1``), cached."""
        found = theme._role_groups
        if found is None:
            found = dotted_tables(theme._roles)
            object.__setattr__(theme, "_role_groups", found)
        return found

    def _check(self) -> str:
        """The name, when the theme has a role of it rather than only roles below it."""
        theme = self._theme
        if self._name not in theme._roles:
            inside = ", ".join(role for role in theme._roles if role.startswith(f"{self._name}."))
            raise ThemeError(f"{self._name!r} is a group of roles of theme {theme.name!r}, not a role; name one "
                             f"of {inside}")
        return self._name


@overload
def as_role_name(value: Role | str) -> str: ...
@overload
def as_role_name(value: Role | str | None) -> str | None: ...
@overload
def as_role_name(value: T) -> T: ...
def as_role_name(value: object) -> object:
    """The role name *value* stands for: a :class:`~vecscript.model.theme.Role`'s name, anything else as given.

    Every parameter that takes a role name takes a role object through this, so a role read from one theme
    marks elements by name and they follow the theme in effect where they are.

    Raises
    ------
    ThemeError
        If *value* is a group of roles rather than a role.

    Examples
    --------
    >>> import vecscript as vs
    >>> from vecscript.model.theme.roles import as_role_name
    >>> as_role_name(vs.themes.default.roles.chart.axis), as_role_name("box"), as_role_name(None)
    ('chart.axis', 'box', None)
    """
    if type(value) is str or value is None:
        return value
    return value._check() if isinstance(value, Role) else value
