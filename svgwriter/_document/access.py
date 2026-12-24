"""
Document content access: ``+=``, iteration, ``len``, indexing by position or id, membership.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import TYPE_CHECKING, Any, TypeVar, overload

from .._internal._constants import NON_CONTENT, PAGE_BACKGROUND_KEY
from .._internal._editor import by_label
from .._internal._tree import element_list
from .._internal._typing import Self
from ..model.elements.core import Element
from .ingest import SupportsSVG, to_element

E = TypeVar("E", bound=Element)

if TYPE_CHECKING:
    from ..model.elements.structure import Svg
    from ..types import SortKey

__all__ = ["Access"]


class Access:
    """Sequence-like access to the top-level content; mixed into :class:`~svgwriter.Document`."""

    root: Svg

    def __iadd__(self, elements: Element | SupportsSVG | Iterable[Element]) -> Self:
        for element in element_list(to_element(elements)):
            self._place(element)  # type: ignore[type-var]
        return self

    def _content(self) -> list[Element]:
        return [c for c in self.root if c.tag not in NON_CONTENT and PAGE_BACKGROUND_KEY not in c.attributes]

    def __iter__(self) -> Iterator[Element]:
        """Top-level content elements (``<defs>``, ``<style>``, ``<title>``, ``<desc>`` and the page :attr:`background` skipped).

        Use ``doc.root.iter()`` to walk the whole tree.
        """
        return iter(self._content())

    def __len__(self) -> int:
        return len(self._content())

    @overload
    def __getitem__(self, key: int) -> Element: ...
    @overload
    def __getitem__(self, key: slice) -> list[Element]: ...
    @overload
    def __getitem__(self, key: str) -> Element: ...
    def __getitem__(self, key: int | slice | str) -> Element | list[Element]:
        """``doc[0]`` (top-level content by position), ``doc[1:3]`` or ``doc["logo"]`` (any element by id or label).

        A string is looked up as an id first; when no element has that id, the
        element whose label (``inkscape:label``, the name Inkscape shows in its
        Objects panel) matches is returned.

        Parameters
        ----------
        key : int, slice or str
            A position or slice among the top-level content, or an element id or label.

        Returns
        -------
        Element or list of Element
            The element, or a list for a slice.

        Raises
        ------
        IndexError, KeyError
            When nothing is at that position or has that id or label, or when
            several elements share the label.

        Examples
        --------
        >>> from svgwriter import Document
        >>> doc = Document(10, 10)
        >>> _ = doc.rect(0, 0, 5, 5, id="logo")
        >>> _ = doc.circle(5, 5, 2, inkscape_label="Sun")
        >>> doc[0] is doc["logo"], doc["Sun"].tag
        (True, 'circle')
        """
        if isinstance(key, str):
            element = self.root.get_element_by_id(key)
            if element is None:
                element = by_label(self.root, key)
            if element is None:
                raise KeyError(f"no element with id or label {key!r}")
            return element
        return self._content()[key]

    def __setitem__(self, key: int | str, element: Element) -> None:
        """``doc[0] = el`` or ``doc["logo"] = el``: put *el* where that element is (an explicit id moves to *el*).

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> _ = doc.rect(0, 0, 5, 5, id="logo")
        >>> doc["logo"] = svg.circle(5, 5, 2)
        >>> doc[0].tag, doc[0].id
        ('circle', 'logo')
        """
        from .._internal._tree import replace_in_parent

        replace_in_parent(self[key], to_element(element))

    def __contains__(self, item: object) -> bool:
        if isinstance(item, str):
            return self.root.get_element_by_id(item) is not None or by_label(self.root, item) is not None
        return isinstance(item, Element) and any(e is item for e in self.root.iter())

    def sort(self, key: SortKey | None = None, *, reverse: bool = False) -> Self:
        """Reorder the top-level content by *key*, back to front, and return the document.

        Parameters
        ----------
        key : callable or str, optional
            A function of an element, or the name of an attribute read from each one (``"z"``
            for the depth). Defaults to None, which compares the elements themselves.
        reverse : bool, optional
            Sort front to back instead. Defaults to False.

        Returns
        -------
        Document
            This document.

        See Also
        --------
        svgwriter.model.elements.Element.sort : The same for any group.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> _ = doc.circle(5, 5, 4), doc.circle(5, 5, 2)
        >>> [c.r for c in doc.sort(key="r")]
        [2.0, 4.0]
        >>> doc[0].z_index = 1
        >>> [c.r for c in doc.sort(key="z_index")]
        [4.0, 2.0]
        """
        self.root.sort(key, reverse=reverse)
        return self

    def get_element_by_id(self, element_id: str) -> Element | None:
        """Find an element anywhere in the tree by its id.

        Parameters
        ----------
        element_id : str
            The id to look for.

        Returns
        -------
        Element or None
            The element, or None when no element has that id.

        See Also
        --------
        __getitem__ : ``doc["id"]`` raises instead of returning None.

        Examples
        --------
        >>> from svgwriter import Document
        >>> doc = Document(10, 10)
        >>> _ = doc.rect(0, 0, 5, 5, id="logo")
        >>> doc.get_element_by_id("logo").tag, doc.get_element_by_id("none")
        ('rect', None)
        """
        return self.root.get_element_by_id(element_id)

    @overload
    def find(self, match: type[E]) -> E | None: ...
    @overload
    def find(self, match: str) -> Element | None: ...
    def find(self, match: type[Element] | str) -> Element | None:
        """The first element of the drawing matching a tag or class.

        Parameters
        ----------
        match : str or type
            A tag name or an element class.

        Returns
        -------
        Element or None
            The first match in document order, or None.

        See Also
        --------
        find_all : Every match.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> _ = doc.circle(5, 5, 2)
        >>> doc.find("circle").tag, doc.find(svg.Rect)
        ('circle', None)
        """
        return self.root.find(match)

    @overload
    def find_all(self, match: type[E]) -> list[E]: ...
    @overload
    def find_all(self, match: str) -> list[Element]: ...
    def find_all(self, match: type[Element] | str) -> list[Any]:
        """Every element of the drawing matching a tag or class, in document order.

        Parameters
        ----------
        match : str or type
            A tag name or an element class.

        Returns
        -------
        list of Element
            The matches; empty when there are none.

        See Also
        --------
        find : The first match.

        Examples
        --------
        >>> import svgwriter as svg
        >>> doc = svg.Document(10, 10)
        >>> _ = doc.circle(2, 5, 1), doc.circle(8, 5, 1)
        >>> [c.cx for c in doc.find_all(svg.Circle)]
        [2.0, 8.0]
        """
        return self.root.find_all(match)
