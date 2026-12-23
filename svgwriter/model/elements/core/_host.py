"""
The state of an ``Element`` that its core mixins reach through ``self``, declared for type checkers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from ....types import Child
    from ._categories import Category, ContentModel
    from ._element import Element

__all__ = ["ElementHost"]


class ElementHost:
    """Fields and lookups of :class:`~svgwriter.model.elements.Element` shared by its mixins.

    Only type checkers see it as a base: the mixins of ``Element`` (attribute
    access, tree editing, queries, display, construction and composition)
    each work on state that another part of ``Element`` defines.

    Notes
    -----
    Every declaration here matches its definition on ``Element`` or a sibling
    mixin, so ``Element`` itself is unchanged.

    Examples
    --------
    >>> from svgwriter.model.elements.core._host import ElementHost
    >>> ElementHost.__slots__
    ()
    """

    __slots__ = ()

    tag: ClassVar[str]
    category: ClassVar[Category]
    content_model: ClassVar[ContentModel]
    _registry: ClassVar[dict[str, type[Element]]]
    attributes: dict[str, Any]
    children: list[Child]
    parent: Element | None

    if TYPE_CHECKING:
        @property
        def root(self) -> Element: ...
        def get_element_by_id(self, element_id: str) -> Element | None: ...
        def _define_references(self, subtree: Element) -> None: ...
