"""
Theme roles for library drawings: role names by family, the role class plus caller attributes kept ahead of it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, TypeVar, overload

if TYPE_CHECKING:
    from ..model.elements.core import Element
    from ..model.theme.roles import Role
    from ..model.theme.theme import Theme
    from ..types import RoleLike

__all__ = ["as_role_name", "default_role", "drop_default_role", "role_name", "themed_role", "with_role"]

E = TypeVar("E", bound="Element")
T = TypeVar("T")


@overload
def as_role_name(value: Role) -> str: ...
@overload
def as_role_name(value: T) -> T: ...
def as_role_name(value: object) -> object:
    """The role name *value* stands for: a :class:`~svgwriter.model.theme.Role`'s name, anything else as given.

    Every parameter that takes a role name takes a role object through this, so a role read from one theme
    marks elements by name and they follow the theme in effect where they are.

    Raises
    ------
    ThemeError
        If *value* is a group of roles rather than a role.

    Examples
    --------
    >>> import svgwriter as svg
    >>> as_role_name(svg.themes.default.roles.chart.axis), as_role_name("box"), as_role_name(None)
    ('chart.axis', 'box', None)
    """
    if type(value) is str or value is None:
        return value
    from ..model.theme.roles import Role

    return value._check() if isinstance(value, Role) else value


def role_name(family: str, part: str | None = None) -> str:
    """The theme role of *part* in a family of roles (``mockup.bezel``, ``code.keyword``), or the family's own role.

    Examples
    --------
    >>> role_name("mockup", "bezel"), role_name("code")
    ('mockup.bezel', 'code')
    """
    return family if part is None else f"{family}.{part}"


def with_role(element: E, role: RoleLike | None, given: Iterable[str], fallback: Mapping[str, object] | None = None) -> E:
    """Mark *element* with *role*; presentation attributes the caller *given* move into its inline style.

    The theme rule overrides plain attributes, so the caller's choices are kept in ``style`` where they
    still win. *fallback* attributes apply when no theme sheet is present (an element written on its own).
    """
    from ..model.attributes.names import PRESENTATION_ATTRIBUTES, svg_name

    if role is None:
        return element
    role = as_role_name(role)
    names = {svg_name(key) for key in given} & PRESENTATION_ATTRIBUTES
    style = element.style
    for name in sorted(names):
        if name in element.attributes:
            style[name] = element.attributes.pop(name)
    element.style = style
    for name, value in (fallback or {}).items():
        if name not in style and name not in element.attributes:
            element.attributes[name] = value
    element.add_class(_theme().class_name(role))
    return element


def default_role(element: E, role: RoleLike | None) -> E:
    """Remember *role* as *element*'s builder default, with the plain paint the builder wrote beside it.

    The caller's own values are in the inline style by now (see :func:`with_role`), so the presentation
    attributes left are the builder's: ``fill="none"`` of a line shape. ``as_role`` replaces both.
    """
    from ._constants import DEFAULT_ROLE

    if role is None:
        return element
    painted = tuple(getattr(element, "presentation", {}).items())
    element.__dict__[DEFAULT_ROLE] = (_theme().class_name(role), painted)
    return element


def drop_default_role(element: Element) -> None:
    """Take off the builder's default role and the paint it wrote with it, unless changed since (``as_role``)."""
    from ._constants import DEFAULT_ROLE

    default = element.__dict__.pop(DEFAULT_ROLE, None)
    if default is None:
        return
    name, painted = default
    classes = [found for found in element.classes if found != name]  # type: ignore[attr-defined]
    if classes:
        element.attributes["class"] = " ".join(classes)
    else:
        element.attributes.pop("class", None)
    for key, value in painted:
        if key in element.attributes and element.attributes[key] == value:
            del element.attributes[key]


def themed_role(element: E, role: str, given: Iterable[str] = ()) -> E:
    """:func:`with_role`, with the current theme's look of *role* as the fallback attributes."""
    return with_role(element, role, given, dict(_theme().current().style(role).items()))


def _theme() -> type[Theme]:
    """The Theme class, imported on first use."""
    from ..model.theme.theme import Theme

    return Theme
