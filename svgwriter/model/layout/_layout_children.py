"""
A layout's children: the slots it places, adding and moving them, pins and placing by hand.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from typing import TYPE_CHECKING, Any, SupportsIndex, TypeVar

from ..._internal._generation import bump
from ..._internal._typing import Self
from ..elements.core import Element
from ..pathdata.data import BBox
from ._lengths import edges, user_scale
from ._measure import _child_bbox, move
from ._pass import open_pass
from ._pins import set_pin

if TYPE_CHECKING:
    from ...types import Child, LayoutLength
from ._layout_box import LayoutBox

__all__ = ['LayoutChildren', 'SlotList']

C = TypeVar("C", bound="Child")
E = TypeVar("E", bound=Element)


class SlotList(list[Element]):
    """A layout's slots, answering "is this element here?" in constant time.

    Parameters
    ----------
    items : iterable of Element, optional
        The slots in layout order. Defaults to none.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._layout_children import SlotList
    >>> dot = svg.circle(0, 0, 1)
    >>> slots = SlotList([dot])
    >>> slots.holds(dot), slots.holds(svg.circle(0, 0, 1))
    (True, False)
    """

    def __init__(self, items: Iterable[Element] = ()) -> None:
        super().__init__(items)
        self._ids = {id(item) for item in self}

    def append(self, item: Element) -> None:
        super().append(item)
        self._ids.add(id(item))

    def remove(self, item: Element) -> None:
        super().remove(item)
        self._ids = {id(each) for each in self}

    def __setitem__(self, index: Any, value: Any) -> None:
        super().__setitem__(index, value)
        self._ids = {id(item) for item in self}

    def __reduce_ex__(self, protocol: SupportsIndex) -> tuple[Any, ...]:
        return type(self), (list(self),)

    def holds(self, item: Element) -> bool:
        """Whether *item* itself (not an equal element) is one of the slots."""
        return id(item) in self._ids


class LayoutChildren(LayoutBox):
    """The children of :class:`Layout`."""

    def add(self, child: C) -> C:
        """Add a child, which takes the last layout slot, and return it.

        Parameters
        ----------
        child : Element or str
            The child to append.

        Returns
        -------
        Element or str
            The appended child.

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 4, 4))
        >>> late = row.add(svg.rect(0, 0, 4, 4))
        >>> late.bbox.x
        4.0
        """
        child = super().add(child)  # type: ignore[assignment, arg-type]
        if isinstance(child, Element) and not self._is_frame(child):
            slots = self._slot_list()
            if slots.holds(child):
                slots.remove(child)
            slots.append(child)
        return child

    def insert(self, index: int, child: C) -> C:
        """Insert a child at *index*, in both drawing and layout order, and return it.

        Parameters
        ----------
        index : int
            Position among the children.
        child : Element or str
            The child to insert.

        Returns
        -------
        Element or str
            The inserted child.

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 4, 4))
        >>> first = row.insert(0, svg.rect(0, 0, 2, 2))
        >>> row[1].bbox.x
        2.0
        """
        child = super().insert(index, child)
        if isinstance(child, Element) and not self._is_frame(child):
            slots = [item for item in self._slot_list() if item is not child]
            position = next(i for i, item in enumerate(self.children) if item is child)
            later = {id(item) for item in self.children[position + 1:]}
            following = next((i for i, item in enumerate(slots) if id(item) in later), len(slots))
            slots.insert(following, child)
            self._slot_list()[:] = slots
        return child

    def __iter__(self) -> Iterator[Element]:
        """The child elements, without the :attr:`box` (``layout[0]`` is the first child).

        ``layout.children`` still lists every node, the box included, in drawing order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.circle(0, 0, 2), padding=2, fill="surface")
        >>> card[0].tag, len(card), card.box.tag, len(card.children)
        ('circle', 1, 'rect', 2)
        """
        return (child for child in self.children if isinstance(child, Element) and not self._is_frame(child))

    def __len__(self) -> int:
        return len(self.children) - (self.box is not None) - (self._border is not None)

    def _slot_list(self) -> SlotList:
        slots: SlotList = vars(self).setdefault("_slots", SlotList())
        return slots

    @property
    def slots(self) -> list[Element]:
        """The laid-out children in layout order (a new list); :meth:`move` changes it.

        Drawing order (the children's order, changed by ``to_front``, ``swap``, ``sort``, ...)
        does not change the layout order. A child put in place of another (``layout[i] = el``,
        a swap with another group) takes over its slot.

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b = svg.rect(0, 0, 4, 4), svg.circle(0, 0, 2)
        >>> row = svg.HStack(a, b)
        >>> _ = a.to_front()
        >>> [child.tag for child in row], [child.tag for child in row.slots]
        (['circle', 'rect'], ['rect', 'circle'])
        """
        current = [child for child in self.children if isinstance(child, Element) and not self._is_frame(child)]
        present = {id(child) for child in current}
        slots = self._slot_list()
        known = {id(child) for child in slots}
        arrived = [child for child in current if id(child) not in known]
        kept: list[Element] = []
        for child in slots:
            if id(child) in present:
                kept.append(child)
            elif arrived:
                kept.append(arrived.pop(0))
        kept.extend(arrived)
        slots[:] = kept
        return list(kept)

    def reorder(self, item: Element, index: int) -> Self:
        """Put *item* in layout slot *index* (negative counts from the end) and return this layout.

        Only the position in the layout changes; the drawing order stays as it is.

        Parameters
        ----------
        item : Element
            A child of this layout.
        index : int
            The new slot among :attr:`slots`; ``-1`` is the last.

        Returns
        -------
        Layout
            This layout.

        Raises
        ------
        ValueError
            If *item* is not laid out by this layout.

        See Also
        --------
        slots : The current layout order.
        svgwriter.Element.to_front : Change only the drawing order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b, c = (svg.rect(0, 0, 4, 4, id=name) for name in "abc")
        >>> row = svg.HStack(a, b, c)
        >>> _ = row.reorder(c, 0)
        >>> c.bbox.x, a.bbox.x, [child.id for child in row]
        (0.0, 4.0, ['a', 'b', 'c'])
        """
        order = self.slots
        if not any(child is item for child in order):
            raise ValueError(f"<{item.tag}> is not laid out by this {type(self).__name__}")
        order = [child for child in order if child is not item]
        if index < 0:
            index = max(len(order) + 1 + index, 0)
        order.insert(index, item)
        self._slot_list()[:] = order
        done = open_pass.get()
        if done is not None:
            done.pop(id(self), None)
        return self

    def box_of(self, child: Element) -> BBox:
        """The box *child* takes up in this layout (what :attr:`sizing` counts), in the layout's coordinates.

        Parameters
        ----------
        child : Element
            A child of this layout.

        Returns
        -------
        BBox
            Its box; an empty one at the origin for a child that paints nothing.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.circle(5, 5, 2)
        >>> svg.VStack(dot).box_of(dot)
        BBox(x=0.0, y=0.0, width=4.0, height=4.0)
        """
        box = _child_bbox(child, self.sizing)
        return BBox(0.0, 0.0, 0.0, 0.0) if box is None else box

    def put(self, child: E, *, x: float = 0.0, y: float = 0.0) -> E:
        """Move *child* so the top-left corner of its box is at ``(x, y)`` in the content box, and return it.

        The content box starts inside the padding, so ``put(child)`` puts the child on the top-left corner a
        layout's content starts at.

        Parameters
        ----------
        child : Element
            A child of this layout.
        x, y : float, optional
            The corner's place, right and down from the content box's corner. Default to 0.

        Returns
        -------
        Element
            `child`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Indent(svg.Layout):
        ...     def arrange(self, children, width, height):
        ...         for child in children:
        ...             self.put(child, x=10)
        ...         return 10 + max(self.box_of(c).width for c in children), max(self.box_of(c).height for c in children)
        >>> dot = svg.circle(0, 0, 2)
        >>> _ = Indent(dot, padding=3).settle()
        >>> dot.bbox.x
        13.0
        """
        box = _child_bbox(child, self.sizing)
        if box is None:
            return child
        pad = self._pad if open_pass.get() is not None else edges(self._padding, user_scale(self))
        move(child, box, pad.left + x, pad.top + y)
        return child

    def pin(self, child: E, point: str | Sequence[str], *, offset: Sequence[LayoutLength] = (0, 0)) -> E:
        """Float *child* on a point of this layout's box instead of laying it out, and return it.

        A pinned child is left out of :meth:`arrange` and of the layout's size; after arranging, its
        point is put on the layout's point (plus `offset`). An element not yet in the layout is added
        first. Pinning again replaces the pin.

        Parameters
        ----------
        child : Element
            A child of this layout, or an element to add to it.
        point : str or (str, str)
            One point for both boxes (``"top-right"`` puts the child's top-right corner on the layout's),
            or a ``(child point, layout point)`` pair (``("center", "top-right")`` puts the child's center
            on the layout's top-right corner). Points: ``"top-left"``, ``"top"``, ``"top-right"``,
            ``"left"``, ``"center"``, ``"right"``, ``"bottom-left"``, ``"bottom"``, ``"bottom-right"``
            (underscores work too).
        offset : (length, length), optional
            Shift right and down. Defaults to ``(0, 0)``.

        Returns
        -------
        Element
            `child`.

        Raises
        ------
        ValueError
            If `child` belongs to another element, or for an unknown point.

        See Also
        --------
        unpin : Put the child back in the flow.

        Examples
        --------
        >>> import svgwriter as svg
        >>> badge = svg.circle(0, 0, 5)
        >>> card = svg.VStack(svg.rect(0, 0, 40, 20))
        >>> _ = card.pin(badge, ("center", "top-right"))
        >>> card.visual_bbox, badge.bbox.center
        (BBox(x=0.0, y=0.0, width=40.0, height=20.0), Point(x=40.0, y=0.0))
        """
        if child.parent is not None and child.parent is not self:
            raise ValueError(f"<{child.tag}> belongs to another element; remove it there first, or pin a clone()")
        set_pin(child, point, offset)
        if child.parent is None:
            self.add(child)
        bump()
        return child

    def unpin(self, child: Element) -> Element:
        """Put a pinned *child* back in the layout's flow, and return it.

        Parameters
        ----------
        child : Element
            A child of this layout.

        Returns
        -------
        Element
            `child`.

        Raises
        ------
        ValueError
            If `child` is not in this layout.

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
        >>> row = svg.HStack(a, b)
        >>> _ = row.pin(b, "top-right")
        >>> _ = row.unpin(b)
        >>> b.bbox.x
        10.0
        """
        if child.parent is not self:
            raise ValueError(f"<{child.tag}> is not a child of this {type(self).__name__}")
        set_pin(child, None)
        bump()
        return child

    def clear(self) -> None:
        """Remove every child but the :attr:`box`.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 10, 10), padding=2, fill="surface")
        >>> card.clear()
        >>> len(card), card.box is not None
        (0, True)
        """
        box, border = self.box, self._border
        super().clear()
        for part in (box, border):
            if part is not None:
                self.add(part)
