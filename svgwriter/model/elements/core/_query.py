"""
Tree queries shared by every element: length, iteration, find, ids and the root.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import TYPE_CHECKING, Any, TypeVar, cast, overload

from ...._internal._generation import id_epoch

if TYPE_CHECKING:
    from ._element import Element

E = TypeVar("E", bound="Element")


if TYPE_CHECKING:
    from ._host import ElementHost as _Host
else:
    _Host = object


class Queryable(_Host):
    """Read-only tree navigation; mixed into :class:`~svgwriter.model.elements.Element`."""

    __slots__ = ()

    def __len__(self) -> int:
        return len(self.children)

    def __iter__(self) -> Iterator[Element]:
        from ._element import Element

        return (c for c in self.children if isinstance(c, Element))

    def __bool__(self) -> bool:
        return True

    def iter(self, tag: str | None = None, *, max_depth: float = float("inf")) -> Iterator[Element]:
        """Depth-first walk over this element and its descendants.

        Parameters
        ----------
        tag : str, optional
            Yield only elements with this tag. Defaults to None (all).
        max_depth : float, optional
            Deepest level to descend to; ``0`` is this element only.
            Defaults to infinity.

        Yields
        ------
        Element
            Elements in document order, starting with this one.

        Notes
        -----
        A compact :class:`~svgwriter.model.batch.Batch` holds its items as columns: a walk with
        *tag* naming its item tag expands it and visits the items; a walk over every element
        visits the batch only.

        Examples
        --------
        >>> import svgwriter as svg
        >>> g = svg.group(svg.circle(0, 0, 1), svg.rect(0, 0, 1, 1))
        >>> [e.tag for e in g.iter()]
        ['g', 'circle', 'rect']
        """
        if tag is not None:
            yield from self._matching(tag, max_depth)
            return
        from ._element import Element

        stack: list[tuple[Element, int]] = [(cast("Element", self), 0)]
        while stack:
            element, depth = stack.pop()
            yield element
            if depth < max_depth:
                stack.extend(
                    (child, depth + 1) for child in reversed(element.children) if isinstance(child, Element)
                )

    def _matching(self, match: type[Element] | str, max_depth: float = float("inf")) -> Iterator[Element]:
        """The elements of :meth:`iter` matching a tag or class, expanding compact batches whose items match."""
        from ._element import Element

        stack: list[tuple[Element, int]] = [(cast("Element", self), 0)]
        by_tag = isinstance(match, str)
        while stack:
            element, depth = stack.pop()
            if element.tag == match if by_tag else isinstance(element, match):  # type: ignore[arg-type]
                yield element
            if depth < max_depth:
                reveal = getattr(type(element), "_reveal", None)
                if reveal is not None:
                    reveal(element, match)
                stack.extend(
                    (child, depth + 1) for child in reversed(element.children) if isinstance(child, Element)
                )

    @overload
    def find(self, match: type[E]) -> E | None: ...
    @overload
    def find(self, match: str) -> Element | None: ...
    def find(self, match: type[Element] | str) -> Element | None:
        """First descendant (or self) matching a tag or class.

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
        >>> g = svg.group(svg.circle(0, 0, 1))
        >>> g.find("circle").tag, g.find("rect")
        ('circle', None)
        """
        return next(self._matching(match), None)

    @overload
    def find_all(self, match: type[E]) -> list[E]: ...
    @overload
    def find_all(self, match: str) -> list[Element]: ...
    def find_all(self, match: type[Element] | str) -> list[Any]:
        """Every descendant (and self) matching a tag or class.

        Parameters
        ----------
        match : str or type
            A tag name or an element class.

        Returns
        -------
        list of Element
            The matches in document order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> g = svg.group(svg.circle(0, 0, 1), svg.circle(1, 1, 1))
        >>> len(g.find_all("circle"))
        2
        """
        return list(self._matching(match))

    def get_element_by_id(self, element_id: str) -> Element | None:
        """Find the element with the given id in this subtree.

        Parameters
        ----------
        element_id : str
            The id to look for.

        Returns
        -------
        Element or None
            The matching element, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> g = svg.group(svg.circle(0, 0, 1, id="dot"))
        >>> g.get_element_by_id("dot").tag
        'circle'
        """
        stamp, index, _ = self.__dict__.get("_id_index", (None, None, None))
        if index is not None:
            found = index.get(element_id)
            if found is not None and found.get("id") == element_id and _within(found, cast("Element", self)):
                return found
            if found is None and stamp is id_epoch():
                return None
        return id_index(cast("Element", self), rebuild=True).get(element_id)  # type: ignore[union-attr]

    @property
    def root(self) -> Element:
        """The topmost ancestor, or this element if it has no parent.

        Returns
        -------
        Element
            The root of the tree this element belongs to.

        Examples
        --------
        >>> import svgwriter as svg
        >>> c = svg.circle(0, 0, 1)
        >>> g = svg.group(c)
        >>> c.root is g
        True
        """
        node = cast("Element", self)
        while node.parent is not None:
            node = node.parent
        return node


def _within(element: Element, ancestor: Element) -> bool:
    """Whether *element* is *ancestor* or lies below it."""
    node: Element | None = element
    while node is not None:
        if node is ancestor:
            return True
        node = node.parent
    return False


def id_index(root: Element, *, rebuild: bool = False) -> dict[str, Element] | None:
    """*root*'s id index when it is current (made again with *rebuild*), else None.

    It maps each id to the first element holding it in document order; it stays current until an id is
    written or a child list edited anywhere, and :func:`note_ids` and :func:`write_id` keep it current
    through appends and renames.
    """
    stamp, index, _ = root.__dict__.get("_id_index", (None, None, None))
    if index is not None and stamp is id_epoch():
        return index
    if not rebuild:
        return None
    index = {}
    shared = set()
    for element in root.iter():
        key = element.get("id")
        if key is not None:
            if str(key) in index:
                shared.add(str(key))
            index.setdefault(str(key), element)
    root.__dict__["_id_index"] = (id_epoch(), index, shared)
    return index


def note_ids(root: Element, index: dict[str, Element] | None, elements: Iterable[Element]) -> None:
    """Record the ids *elements* now hold in *index*, *root*'s index from before they were placed.

    An id another element already holds drops the index, to be made again, as document order decides
    which of the two it names.
    """
    if index is None:
        return
    for element in elements:
        key = element.get("id")
        if key is None:
            continue
        held = index.setdefault(str(key), element)
        if held is not element:
            root.__dict__.pop("_id_index", None)
            return
    root.__dict__["_id_index"] = (id_epoch(), index, root.__dict__["_id_index"][2])


def write_id(root: Element, element: Element, value: str) -> None:
    """Set *element*'s id to *value*, keeping *root*'s id index current."""
    index = id_index(root)
    old = element.get("id")
    element.attributes["id"] = value
    if index is None:
        return
    if old is not None and index.get(str(old)) is element:
        if str(old) in root.__dict__["_id_index"][2]:
            root.__dict__.pop("_id_index", None)
            return
        del index[str(old)]
    note_ids(root, index, (element,))
