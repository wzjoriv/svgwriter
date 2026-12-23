"""
Theme roles for library drawings: role names by family, the role class plus caller attributes kept ahead of it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, TypeVar

if TYPE_CHECKING:
    from ..model.elements.core import Element
    from ..model.theme.theme import Theme

__all__ = ["role_name", "themed_role", "with_role"]

E = TypeVar("E", bound="Element")


def role_name(family: str, part: str | None = None) -> str:
    """The theme role of *part* in a family of roles (``mockup.bezel``, ``code.keyword``), or the family's own role.

    Examples
    --------
    >>> role_name("mockup", "bezel"), role_name("code")
    ('mockup.bezel', 'code')
    """
    return family if part is None else f"{family}.{part}"


def with_role(element: E, role: str | None, given: Iterable[str], fallback: Mapping[str, object] | None = None) -> E:
    """Mark *element* with *role*; presentation attributes the caller *given* move into its inline style.

    The theme rule overrides plain attributes, so the caller's choices are kept in ``style`` where they
    still win. *fallback* attributes apply when no theme sheet is present (an element written on its own).
    """
    from ..model.attributes.names import PRESENTATION_ATTRIBUTES, svg_name

    if role is None:
        return element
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


def themed_role(element: E, role: str, given: Iterable[str] = ()) -> E:
    """:func:`with_role`, with the current theme's look of *role* as the fallback attributes."""
    return with_role(element, role, given, dict(_theme().current().style(role).items()))


def _theme() -> type[Theme]:
    """The Theme class, imported on first use."""
    from ..model.theme.theme import Theme

    return Theme
