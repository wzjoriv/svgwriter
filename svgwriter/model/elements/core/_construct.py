"""
Class-level construction for ``Element``: tag lookup, the registry and batch creation.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

from ._categories import Category
from ._constants import LAZY_TAGS

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ._element import Element

__all__ = ["Construction"]


if TYPE_CHECKING:
    from ._host import ElementHost as _Host
else:
    _Host = object


class Construction(_Host):
    """Tag lookup, registry queries and ``many``; mixed into :class:`~svgwriter.model.elements.Element`."""

    __slots__ = ()

    @classmethod
    def lookup(cls, tag: str) -> type[Element] | None:
        """Return the registered class for *tag*.

        Parameters
        ----------
        tag : str
            An SVG tag name.

        Returns
        -------
        type[Element] or None
            The class registered for the tag, or None if there is none.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Element.lookup("rect").__name__
        'Rect'
        """
        found = cls._registry.get(tag)
        if found is None and tag in LAZY_TAGS:
            importlib.import_module(LAZY_TAGS[tag])
            found = cls._registry.get(tag)
        return found

    @classmethod
    def registered(cls, category: Category | None = None) -> dict[str, type[Element]]:
        """Registered element classes, optionally filtered by category.

        Parameters
        ----------
        category : Category, optional
            Keep only classes of this category. Defaults to None (all).

        Returns
        -------
        dict[str, type[Element]]
            Registered classes keyed by tag.

        Examples
        --------
        >>> import svgwriter as svg
        >>> "circle" in svg.Element.registered()
        True
        """
        for module in sorted(set(LAZY_TAGS.values())):
            importlib.import_module(module)
        return {
            tag: klass for tag, klass in cls._registry.items()
            if category is None or klass.category is category
        }

    @classmethod
    def from_attributes(cls, attributes: Mapping[str, str]) -> Self:
        """Build an instance from raw SVG attributes, bypassing ``__init__``.

        Parameters
        ----------
        attributes : mapping of str to str
            Attributes by SVG name, stored as given.

        Returns
        -------
        Element
            A new instance of this class.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Rect.from_attributes({"width": "5"}).attributes
        {'width': '5'}
        """
        from ._element import Element

        obj = cls.__new__(cls)
        Element.__init__(cast("Element", obj))
        obj.attributes.update(attributes)
        return obj
