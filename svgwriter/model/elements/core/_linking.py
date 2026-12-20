"""
``Linking``: ``el.link(href)`` wraps an element in a hyperlink, ``el.unlink()`` takes it out.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from ...._internal._constants import LINK_WRAPPER
from ...._internal._registry import chainable

if TYPE_CHECKING:
    from ...._internal._typing import Self
    from ._element import Element
    from ._host import ElementHost as _Host
else:
    _Host = object

__all__ = ["Linking"]


def _link_of(element: Element) -> Element | None:
    """The ``<a>`` that wraps *element* alone, if any."""
    parent = element.parent
    return parent if parent is not None and parent.tag == "a" and len(parent) == 1 else None


class Linking(_Host):
    """Mixin giving every element ``link`` and ``unlink``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(100, 100)
    >>> button = doc.rect(0, 0, 40, 20).link("https://example.com")
    >>> button.parent.tag, button.parent.href
    ('a', 'https://example.com')
    """

    __slots__ = ()

    @chainable
    def link(self, href: str | Element, target: str | None = None) -> Self:
        """Make this element a hyperlink by wrapping it in an ``<a>`` that takes its place.

        An element that is already linked keeps its ``<a>``, which gets the new
        `href` (and `target`, when given), so links never nest. On a document,
        ``doc.link(...)`` instead adds a new :class:`~svgwriter.A`.

        Parameters
        ----------
        href : str or Element
            A URL, ``"#id"`` or an element to jump to, which gets an id if it has none.
            PDF and PowerPoint exports turn a target in the document into a jump.
        target : str, optional
            Where a browser opens the link, such as ``"_blank"``. Defaults to None, which leaves
            it as it was.

        Returns
        -------
        Element
            This element, still the one to style and move; its parent is now the ``<a>``.

        See Also
        --------
        unlink : Take the element out of its link.
        svgwriter.A : The hyperlink element.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 100)
        >>> there = doc.circle(80, 80, 5)
        >>> doc.rect(0, 0, 40, 20).link("https://example.com", target="_blank").parent.get("target")
        '_blank'
        >>> doc.rect(0, 40, 40, 20).link(there).parent.href.element is there
        True
        >>> [child.tag for child in doc.root]
        ['a', 'circle', 'a']
        """
        from ..structure import A

        me = cast("Element", self)
        existing = _link_of(me)
        if existing is not None:
            existing.href = href
            if target is not None:
                existing.set("target", target)
            return self
        wrapper = A(href=href, target=target)
        parent = me.parent
        if parent is None:
            vars(wrapper)[LINK_WRAPPER] = True
            wrapper.add(me)
            return self
        index = next(i for i, child in enumerate(parent) if child is me)
        parent.remove(me)
        wrapper.add(me)
        parent.insert(index, wrapper)
        return self

    @chainable
    def unlink(self) -> Self:
        """Take this element out of its hyperlink, back into the link's place. Does nothing when it is not linked.

        Returns
        -------
        Element
            This element.

        See Also
        --------
        link : Wrap the element in a hyperlink.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(100, 100)
        >>> box = doc.rect(0, 0, 40, 20).link("https://example.com")
        >>> [child.tag for child in doc.root]
        ['a']
        >>> _ = box.unlink()
        >>> [child.tag for child in doc.root]
        ['rect']
        """
        me = cast("Element", self)
        wrapper = me.parent
        if wrapper is None or wrapper.tag != "a":
            return self
        outer = wrapper.parent
        if outer is None:
            wrapper.remove(me)
            return self
        index = next(i for i, child in enumerate(outer) if child is wrapper)
        wrapper.remove(me)
        outer.insert(index, me)
        if not len(wrapper):
            outer.remove(wrapper)
        return self
