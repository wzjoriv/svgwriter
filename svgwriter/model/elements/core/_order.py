"""
Drawing order for ``Element``: moving an element among its siblings, sorting children and ``z``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ...._internal._constants import NON_CONTENT
from ...._internal._typing import Self

if TYPE_CHECKING:
    from ....types import SortKey
    from ._element import Element

__all__ = ["DrawingOrder"]


def _orderable(parent: Element) -> list[int]:
    """Positions of *parent*'s children that take part in drawing order.

    Text nodes, ``<defs>``, ``<style>``, ``<title>`` and the other non-content children, and a
    layout frame's box, keep their places.
    """
    from ._element import Element

    frame = [parent.__dict__.get("_box_child"), parent.__dict__.get("_border_child")]
    return [index for index, child in enumerate(parent.children)
            if isinstance(child, Element) and child.tag not in NON_CONTENT and not any(child is part for part in frame)]


def _reorder(parent: Element, order: list[Element]) -> None:
    """Write *order* back into the orderable positions of *parent*'s children."""
    for index, child in zip(_orderable(parent), order, strict=True):
        parent.children[index] = child


def _siblings(element: Element) -> tuple[Element, list[Element]]:
    """*element*'s parent and the orderable children it is among."""
    parent = element.parent
    if parent is None:
        raise ValueError(f"<{element.tag}> has no parent, so it has no drawing order to change")
    siblings = [parent.children[index] for index in _orderable(parent)]
    if not any(child is element for child in siblings):
        raise ValueError(f"<{element.tag}> is not drawn in order among its siblings")
    return parent, siblings  # type: ignore[return-value]


def _position(children: list[Any], element: Element) -> int:
    return next(index for index, child in enumerate(children) if child is element)


def _attribute_key(name: str) -> Callable[[Element], Any]:
    return lambda element: getattr(element, name)


class DrawingOrder:
    """Drawing order of an element among its siblings; mixed into :class:`~svgwriter.model.elements.Element`.

    SVG draws children in document order, so later siblings paint over earlier ones.
    """

    __slots__ = ()

    _z: float = 0

    @property
    def z_index(self) -> float:
        """A depth for ordering, 0 unless set; ``parent.sort(key="z_index")`` draws higher values in front.

        It lives on the Python object only and is never written to the SVG output. Assigning
        None resets it to 0.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.circle(0, 0, 1)
        >>> dot.z_index
        0
        >>> dot.z_index = 2
        >>> dot.z_index, "z=" in str(dot)
        (2, False)
        """
        return self._z

    @z_index.setter
    def z_index(self, value: float | None) -> None:
        object.__setattr__(self, "_z", 0 if value is None else value)

    def _move(self, index: int) -> Self:
        parent, siblings = _siblings(self)  # type: ignore[arg-type]
        siblings.pop(_position(siblings, self))  # type: ignore[arg-type]
        siblings.insert(max(0, min(index, len(siblings))), self)  # type: ignore[arg-type]
        _reorder(parent, siblings)
        return self

    def to_front(self) -> Self:
        """Move this element in front of its siblings (last among them) and return it.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If the element has no parent.

        See Also
        --------
        to_back, bring_forward, send_backward, swap
        Element.sort : Reorder all the children at once.

        Notes
        -----
        Text nodes and non-drawing children (``<defs>``, ``<style>``, ``<title>``, ...) keep their
        places. In a layout group (:class:`~svgwriter.HStack`, :class:`~svgwriter.Grid`, ...) the
        layout order is kept apart: only the drawing order changes (``frame.move`` changes the slot).

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b, c = svg.rect(0, 0, 1, 1), svg.circle(0, 0, 1), svg.line(0, 0, 1, 1)
        >>> g = svg.group(a, b, c)
        >>> _ = a.to_front()
        >>> [child.tag for child in g]
        ['circle', 'line', 'rect']
        """
        return self._move(len(self.parent.children) if self.parent is not None else 0)  # type: ignore[attr-defined]

    def to_back(self) -> Self:
        """Move this element behind its siblings (first among them) and return it.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If the element has no parent.

        See Also
        --------
        to_front : Notes on what keeps its place.

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b, c = svg.rect(0, 0, 1, 1), svg.circle(0, 0, 1), svg.line(0, 0, 1, 1)
        >>> g = svg.group(a, b, c)
        >>> _ = c.to_back()
        >>> [child.tag for child in g]
        ['line', 'rect', 'circle']
        """
        return self._move(0)

    def bring_forward(self, n: int = 1) -> Self:
        """Move this element *n* places towards the front, stopping at the front, and return it.

        Parameters
        ----------
        n : int, optional
            How many siblings to step over. Defaults to 1.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If the element has no parent.

        See Also
        --------
        send_backward, to_front

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b, c = svg.rect(0, 0, 1, 1), svg.circle(0, 0, 1), svg.line(0, 0, 1, 1)
        >>> g = svg.group(a, b, c)
        >>> _ = a.bring_forward()
        >>> [child.tag for child in g]
        ['circle', 'rect', 'line']
        >>> _ = a.bring_forward(5)
        >>> [child.tag for child in g]
        ['circle', 'line', 'rect']
        """
        _, siblings = _siblings(self)  # type: ignore[arg-type]
        return self._move(_position(siblings, self) + n)  # type: ignore[arg-type]

    def send_backward(self, n: int = 1) -> Self:
        """Move this element *n* places towards the back, stopping at the back, and return it.

        Parameters
        ----------
        n : int, optional
            How many siblings to step over. Defaults to 1.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If the element has no parent.

        See Also
        --------
        bring_forward, to_back

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b, c = svg.rect(0, 0, 1, 1), svg.circle(0, 0, 1), svg.line(0, 0, 1, 1)
        >>> g = svg.group(a, b, c)
        >>> _ = c.send_backward()
        >>> [child.tag for child in g]
        ['rect', 'line', 'circle']
        """
        _, siblings = _siblings(self)  # type: ignore[arg-type]
        return self._move(_position(siblings, self) - n)  # type: ignore[arg-type]

    def swap(self, other: Element) -> Self:
        """Exchange the places of this element and *other*, and return this element.

        Siblings swap positions. Elements with different parents each take the other's place:
        this element moves into *other*'s parent at *other*'s position, and *other* into this
        element's old one.

        Parameters
        ----------
        other : Element
            The element to trade places with.

        Returns
        -------
        Element
            This element.

        Raises
        ------
        ValueError
            If either element has no parent, or one contains the other.
        OtherDocumentError
            If the two elements are in different documents.

        See Also
        --------
        to_front, to_back

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b, c = svg.rect(0, 0, 1, 1), svg.circle(0, 0, 1), svg.line(0, 0, 1, 1)
        >>> g = svg.group(a, b, c)
        >>> _ = a.swap(c)
        >>> [child.tag for child in g]
        ['line', 'circle', 'rect']
        >>> left, right = svg.group(svg.rect(0, 0, 1, 1)), svg.group(svg.circle(0, 0, 1))
        >>> _ = left[0].swap(right[0])
        >>> left[0].tag, right[0].tag
        ('circle', 'rect')
        """
        this: Element = self  # type: ignore[assignment]
        for element in (this, other):
            if element.parent is None:
                raise ValueError(f"<{element.tag}> has no parent, so it has no place to swap")
        if other is this:
            return self
        if any(node is other for node in this.iter()) or any(node is this for node in other.iter()):
            raise ValueError("cannot swap an element with one it contains")
        mine, theirs = this.parent, other.parent
        assert mine is not None and theirs is not None
        if mine is not theirs:
            from ._tree import check_same_document

            check_same_document(this, theirs)
            check_same_document(other, mine)
        here, there = _position(mine.children, this), _position(theirs.children, other)
        if mine is theirs:
            mine.children[here], mine.children[there] = other, this
            return self
        mine.remove(this)
        theirs.remove(other)
        mine.insert(here, other)
        theirs.insert(there, this)
        return self

    def sort(self, key: SortKey | None = None, *, reverse: bool = False) -> Self:
        """Reorder the children by *key*, back to front, and return this element.

        The sort is stable: children with equal keys keep their order. Text nodes and
        non-drawing children (``<defs>``, ``<style>``, ...) keep their places. ``key="z_index"`` orders
        by :attr:`z`, children without one counting as 0.

        Parameters
        ----------
        key : callable or str, optional
            A function of a child, or the name of an attribute read from each child
            (``"z_index"``, ``"r"``, ...). Defaults to None, which compares the children themselves.
        reverse : bool, optional
            Sort front to back instead. Defaults to False.

        Returns
        -------
        Element
            This element.

        See Also
        --------
        to_front : Move one child.

        Examples
        --------
        >>> import svgwriter as svg
        >>> g = svg.group(svg.circle(0, 0, 3), svg.circle(0, 0, 1), svg.circle(0, 0, 2))
        >>> _ = g.sort(key="r", reverse=True)
        >>> [child.r for child in g]
        [3.0, 2.0, 1.0]
        >>> near, far, plain = svg.circle(0, 0, 1), svg.circle(0, 0, 2), svg.circle(0, 0, 3)
        >>> near.z_index, far.z_index = 5, -1
        >>> [child.r for child in svg.group(near, far, plain).sort(key="z_index")]
        [2.0, 3.0, 1.0]
        """
        this: Element = self  # type: ignore[assignment]
        function = _attribute_key(key) if isinstance(key, str) else key
        children = [this.children[index] for index in _orderable(this)]
        _reorder(this, sorted(children, key=function, reverse=reverse))  # type: ignore[arg-type, type-var]
        return self
