"""
``Composable``: ``a + b`` builds a group.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, cast

from ...._internal._constants import ANIMATION_TAGS

if TYPE_CHECKING:
    from ..structure import Group
    from ._element import Element

__all__ = ["Composable"]


if TYPE_CHECKING:
    from ._host import ElementHost as _Host
else:
    _Host = object


class Composable(_Host):
    """Mixin giving every element ``+`` and reflected ``+``.

    The operands are moved into the new group, not copied. Animations are the
    exception: ``shape += svg.Animate(...)`` puts the animation inside *shape*,
    which is what it then animates.

    Examples
    --------
    >>> import svgwriter as svg
    >>> pair = svg.circle(0, 0, 1) + svg.text("dot")
    >>> pair.tag, len(pair)
    ('g', 2)
    """

    __slots__ = ()

    def __add__(self, other: Element | Iterable[Element]) -> Any:
        """``a + b``: a new ``<g>`` holding both (or *a* with *b* inside, when *b* is animations); operands already in a tree are copied, never moved."""
        from ...._internal._tree import element_list
        from ..structure import Group

        try:
            items = element_list(other)
        except TypeError:
            return NotImplemented
        if any(isinstance(item, str) or not getattr(item, "_groupable", True) for item in items):
            return NotImplemented
        elements = [item for item in items if not isinstance(item, str)]  # none, after the check above
        if _animations(elements):
            host = _free(cast("Element", self))
            host.extend([_free(item) for item in elements])
            return host
        return Group(*(_free(item) for item in (cast("Element", self), *elements)))

    def __iadd__(self, other: Element | Iterable[Element]) -> Any:
        """``a += b``: a ``<g>`` holding *a* and *b* takes *a*'s place in its parent; animations go inside *a*."""
        from ...._internal._tree import element_list, replace_in_parent
        from ..structure import Group

        try:
            items = element_list(other)
        except TypeError:
            return NotImplemented
        if any(isinstance(item, str) or not getattr(item, "_groupable", True) for item in items):
            return NotImplemented
        elements = [item for item in items if not isinstance(item, str)]  # none, after the check above
        if _animations(elements):
            cast("Element", self).extend([_free(item) for item in elements])
            return self
        group = Group()
        replace_in_parent(cast("Element", self), group)
        group.extend([cast("Element", self), *(_free(item) for item in elements)])
        return group

    def __radd__(self, other: Iterable[Element]) -> Group:
        """``[a, b] + c``: a new ``<g>`` holding all three."""
        from ...._internal._tree import element_list
        from ..structure import Group

        try:
            items = element_list(other)
        except TypeError:
            return NotImplemented
        if any(isinstance(item, str) or not getattr(item, "_groupable", True) for item in items):
            return NotImplemented
        elements = [item for item in items if not isinstance(item, str)]  # none, after the check above
        return Group(*(_free(item) for item in (*elements, cast("Element", self))))


def _free(element: Element) -> Element:
    """*element* itself when detached, else a copy, so operators never take elements out of a tree."""
    return element.clone() if element.parent is not None else element


def _animations(elements: list[Any]) -> bool:
    """Whether *elements* are all animations (``animate``, ``set``, ...), which belong inside what they animate."""
    return bool(elements) and all(getattr(item, "tag", None) in ANIMATION_TAGS for item in elements)
