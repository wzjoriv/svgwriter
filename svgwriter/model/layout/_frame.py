"""
``Frame``: the base of layout groups (padding, size, background, lazy arranging) and ``settle``.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, ClassVar, TypeVar

from ..._internal._typing import Self
from ..attributes.rules import frozen_rules
from ..elements import Group, Rect
from ..elements.core import Element
from ..pathdata.data import BBox, PathData
from ..transform.matrix import Matrix
from ._constants import MEASURES, TOLERANCE, VISUAL
from ._lengths import Edges, edges, resolve, user_scale
from ._measure import extent, measuring, move, resizable, resize

if TYPE_CHECKING:
    from ...types import Child, LayoutLength, LayoutMeasure, PaddingLike

__all__ = ["Frame", "settle", "settled"]

C = TypeVar("C", bound="Child")

_DONE: ContextVar[dict[int, Element] | None] = ContextVar("svgwriter_layout_pass", default=None)
"""The groups arranged in the open pass, by id; holding them keeps their ids from being reused."""


@contextmanager
def _layout_pass() -> Generator[dict[int, Element], None, None]:
    """One pass in which each layout group arranges at most once (joins an open pass)."""
    done = _DONE.get()
    if done is not None:
        yield done
        return
    token = _DONE.set({})
    try:
        with frozen_rules(), measuring():
            yield _DONE.get()  # type: ignore[misc]
    finally:
        _DONE.reset(token)


def settle(root: Element) -> None:
    """Arrange every layout group under *root* (included) now.

    Output (strings, files, rendering and every exporter) calls this, and a group arranges itself
    whenever it or one of its children is measured, so calling it is only needed to read
    children's transforms (``child.matrix``) directly.

    Parameters
    ----------
    root : Element
        The tree to arrange.

    Examples
    --------
    >>> import svgwriter as svg
    >>> a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
    >>> stack = svg.VStack(a, b, gap=5)
    >>> svg.layout.settle(stack)
    >>> b.matrix.map(0, 0)
    Point(x=0.0, y=15.0)
    """
    if not Frame.made:
        return
    with _layout_pass():
        for element in root.iter():
            if isinstance(element, Frame):
                element.arrange()


@contextmanager
def settled(root: Element) -> Generator[None, None, None]:
    """Arrange every layout group under *root* and keep that arrangement for the block.

    Measuring inside the block (output asks each group for its box while writing) reuses the
    arrangement instead of laying the tree out again, so the tree must not change inside it.
    Joins an enclosing block.

    Parameters
    ----------
    root : Element
        The tree to arrange.

    Yields
    ------
    None

    See Also
    --------
    settle : Arrange once, without holding the arrangement.

    Examples
    --------
    >>> import svgwriter as svg
    >>> stack = svg.VStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), gap=5)
    >>> with svg.layout.settled(stack):
    ...     stack.bbox.height
    25.0
    """
    with _layout_pass():
        settle(root)
        yield


class Frame(Group):
    """A ``<g>`` that places its children itself; the base of :class:`VStack`, :class:`HStack` and :class:`Grid`.

    The frame's box starts at its local origin and is sized by its content plus padding, unless
    `width` or `height` fix it. Children are moved with transforms (and stretched children
    resized), so the output is plain SVG. Arranging is lazy: it runs when the frame or a child is
    measured and before any output, and never on attribute writes.

    Parameters
    ----------
    *children : Element
        The content, in order.
    padding : length or sequence of lengths, optional
        Space inside the edges, like CSS: one length, ``(vertical, horizontal)`` or
        ``(top, right, bottom, left)``. Defaults to 0.
    width, height : length, optional
        Fixed outer size; None sizes the frame to its content. Defaults to None.
    background : Element, str, Color or paint, optional
        A shape sized to the frame and drawn behind the children, or a plain rect filled with
        a paint: a theme role name (``"surface"``), a colour (``"#eef"``, ``"tomato"``, a
        :class:`~svgwriter.Color`) or a gradient or pattern. A string that parses as a colour
        is a colour; any other string is a role name. Defaults to None.
    measure : {"visual", "geometry"}, optional
        The box children take up: ``"visual"`` includes what paints outside the geometry
        (stroke, markers, shadows, glows; see :attr:`~svgwriter.Rect.visual_bbox`) so effects
        keep clear of neighbours, ``"geometry"`` the bare :attr:`~svgwriter.Rect.bbox`.
        Defaults to ``"visual"``.
    **kwargs
        Presentation, core and other ``<g>`` attributes in Python spelling.

    Notes
    -----
    Lengths are numbers of user units, or lengths with units (``"2mm"``, ``svg.mm(2)``). In a
    document whose ``viewBox`` counts in a physical unit (``Document(size="a4")``), lengths with
    units convert to that unit, so ``gap=svg.mm(2)`` is 2 mm on paper.

    The layout order of the children (their :attr:`slots`) is kept apart from their drawing
    order: :meth:`~svgwriter.Element.to_front`, :meth:`~svgwriter.Element.swap`,
    :meth:`~svgwriter.Element.sort` and the other drawing-order methods change only which child
    paints over which, never where it sits. :meth:`move` changes the slot.

    Examples
    --------
    >>> import svgwriter as svg
    >>> card = svg.VStack(svg.rect(0, 0, 40, 10), padding=(4, 8), background="surface")
    >>> card.bbox
    BBox(x=0.0, y=0.0, width=56.0, height=18.0)
    """

    arranges_children: ClassVar[bool] = True
    made: ClassVar[bool] = False
    _size: tuple[float, float] = (0.0, 0.0)
    _arranging: bool = False
    _background_child: Element | None = None
    _stretched: tuple[float | None, float | None] = (None, None)

    def __init__(
        self,
        *children: Child,
        padding: PaddingLike = 0,
        width: LayoutLength | None = None,
        height: LayoutLength | None = None,
        background: Element | str | None = None,
        measure: LayoutMeasure = VISUAL,
        **kwargs: Any,
    ) -> None:
        Frame.made = True
        self.measure = measure
        super().__init__(*children, **kwargs)
        edges(padding)
        self._padding = padding
        self._width = width
        self._height = height
        self.background = background

    @property
    def padding(self) -> PaddingLike:
        """Space inside the edges: one length, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> box = svg.VStack(svg.rect(0, 0, 10, 10))
        >>> box.padding = (2, 4)
        >>> box.bbox.width
        18.0
        """
        return self._padding

    @padding.setter
    def padding(self, value: PaddingLike) -> None:
        edges(value)
        self._padding = value

    @property
    def width(self) -> LayoutLength | None:
        """Fixed outer width, or None to fit the content.

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 10, 10))
        >>> row.width = 50
        >>> row.bbox.width
        50.0
        """
        return self._width

    @width.setter
    def width(self, value: LayoutLength | None) -> None:
        self._width = value

    @property
    def height(self) -> LayoutLength | None:
        """Fixed outer height, or None to fit the content.

        Examples
        --------
        >>> import svgwriter as svg
        >>> column = svg.VStack(svg.rect(0, 0, 10, 10), height=40)
        >>> column.bbox.height
        40.0
        """
        return self._height

    @height.setter
    def height(self, value: LayoutLength | None) -> None:
        self._height = value

    @property
    def measure(self) -> LayoutMeasure:
        """The box children take up: ``"visual"`` (stroke and effects included) or ``"geometry"``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> ringed = svg.rect(0, 0, 10, 10, stroke="black", stroke_width=2)
        >>> row = svg.HStack(ringed, svg.rect(0, 0, 10, 10))
        >>> row[1].bbox.x
        12.0
        >>> row.measure = "geometry"
        >>> row[1].bbox.x
        10.0
        """
        return self._measure

    @measure.setter
    def measure(self, value: LayoutMeasure) -> None:
        from ._stack import check_choice

        self._measure: LayoutMeasure = check_choice(value, MEASURES, "measure")

    def append(self, child: C) -> C:
        """Append a child, which takes the last layout slot, and return it.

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
        >>> late = row.append(svg.rect(0, 0, 4, 4))
        >>> late.bbox.x
        4.0
        """
        super().append(child)
        if isinstance(child, Element) and child is not self._background_child:
            slots = self._slot_list()
            if any(item is child for item in slots):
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
        super().insert(index, child)
        if isinstance(child, Element) and child is not self._background_child:
            slots = [item for item in self._slot_list() if item is not child]
            position = next(i for i, item in enumerate(self.children) if item is child)
            later = {id(item) for item in self.children[position + 1:]}
            following = next((i for i, item in enumerate(slots) if id(item) in later), len(slots))
            slots.insert(following, child)
            self._slot_list()[:] = slots
        return child

    def _slot_list(self) -> list[Element]:
        slots: list[Element] = vars(self).setdefault("_slots", [])
        return slots

    @property
    def slots(self) -> list[Element]:
        """The laid-out children in layout order (a new list); :meth:`move` changes it.

        Drawing order (the children's order, changed by ``to_front``, ``swap``, ``sort``, ...)
        does not change the layout order. A child put in place of another (``frame[i] = el``,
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
        background = self.background
        current = [child for child in self.children if isinstance(child, Element) and child is not background]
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

    def move(self, item: Element, index: int) -> Self:
        """Put *item* in layout slot *index* (negative counts from the end) and return this frame.

        Only the position in the layout changes; the drawing order stays as it is.

        Parameters
        ----------
        item : Element
            A child of this frame.
        index : int
            The new slot among :attr:`slots`; ``-1`` is the last.

        Returns
        -------
        Frame
            This frame.

        Raises
        ------
        ValueError
            If *item* is not laid out by this frame.

        See Also
        --------
        slots : The current layout order.
        svgwriter.Element.to_front : Change only the drawing order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b, c = (svg.rect(0, 0, 4, 4, id=name) for name in "abc")
        >>> row = svg.HStack(a, b, c)
        >>> _ = row.move(c, 0)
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
        done = _DONE.get()
        if done is not None:
            done.pop(id(self), None)
        return self

    @property
    def background(self) -> Element | None:
        """The shape behind the children, sized to the frame; assign a shape, a paint or None.

        A rect or image takes the frame's size; any other shape is scaled to fill it. A role
        name, colour, gradient or pattern becomes a plain rect in that role or fill; a string
        that parses as a colour (``"#eef"``, ``"tomato"``) is a colour, any other a role name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 30, 10), padding=5)
        >>> card.background = svg.rect(0, 0, 1, 1, rx=4, fill="white")
        >>> card.background.bbox
        BBox(x=0.0, y=0.0, width=40.0, height=20.0)
        >>> card.background = "#eef"
        >>> str(card.background.fill)
        '#eeeeff'
        """
        child = self._background_child
        return child if child is not None and child.parent is self else None

    @background.setter
    def background(self, value: Element | str | Any | None) -> None:
        old = self.background
        if old is not None:
            self.remove(old)
        value = _background_shape(value)
        self._background_child = value
        if value is not None:
            self.insert(0, value)

    @property
    def _stretch(self) -> tuple[float | None, float | None]:
        return self._stretched

    @_stretch.setter
    def _stretch(self, value: tuple[float | None, float | None]) -> None:
        if value != self._stretched:
            self._stretched = value
            done = _DONE.get()
            if done is not None:
                done.pop(id(self), None)

    def arrange(self) -> Frame:
        """Place the children now (it also happens on its own before any measuring or output).

        Returns
        -------
        Frame
            This frame.

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b = svg.rect(0, 0, 10, 4), svg.rect(0, 0, 10, 4)
        >>> _ = svg.HStack(a, b, gap=2).arrange()
        >>> b.matrix.map(0, 0)
        Point(x=12.0, y=0.0)
        """
        if self._arranging:
            return self
        if _DONE.get() is None:
            top: Element = self
            while top.parent is not None and top.parent.arranges_children:
                top = top.parent
            if top is not self:
                with _layout_pass():
                    top.arrange()  # type: ignore[attr-defined]
                    return self.arrange()
        with _layout_pass() as done:
            if done.get(id(self)) is self:
                return self
            self._arranging = True
            try:
                self._arrange_now()
            finally:
                self._arranging = False
            done[id(self)] = self
        return self

    def _arrange_now(self) -> None:
        scale = user_scale(self)
        pad = edges(self._padding, scale)
        outer = [self._stretched[axis] if self._stretched[axis] is not None
                 else None if fixed is None else resolve(fixed, scale)
                 for axis, fixed in enumerate((self._width, self._height))]
        inner = [None if side is None else max(side - extra, 0.0)
                 for side, extra in zip(outer, (pad.horizontal, pad.vertical), strict=True)]
        background = self.background
        items = self.slots
        content = self._position_items(items, inner[0], inner[1], pad, scale)
        self._size = (outer[0] if outer[0] is not None else content[0] + pad.horizontal,
                      outer[1] if outer[1] is not None else content[1] + pad.vertical)
        if background is not None:
            self._fit_background(background)
        for child in items:
            if isinstance(child, Frame):
                child.arrange()

    def _position_items(self, items: list[Element], width: float | None, height: float | None, pad: Edges,
               scale: float) -> tuple[float, float]:
        """Place *items* in the content box and return its size; subclasses implement the layout."""
        raise NotImplementedError

    def _fit_background(self, background: Element) -> None:
        width, height = self._size
        if resizable(background):
            box = extent(background, visual=False)
            if box is not None:
                resize(background, box, width, height)
                move(background, BBox(box.x, box.y, width, height), 0.0, 0.0)
            return
        local = background.local_bbox() if hasattr(background, "local_bbox") else None
        if local is None or local.width < TOLERANCE or local.height < TOLERANCE:
            return
        sx, sy = width / local.width, height / local.height
        background.matrix = Matrix(sx, 0.0, 0.0, sy, -local.x * sx, -local.y * sy)  # type: ignore[attr-defined]

    def local_bbox(self) -> BBox:
        """The frame's box: its local origin to its outer size.

        Returns
        -------
        BBox
            ``(0, 0, width, height)`` after arranging.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.HStack(svg.rect(0, 0, 10, 4), svg.rect(0, 0, 6, 8), padding=1).local_bbox()
        BBox(x=0.0, y=0.0, width=18.0, height=10.0)
        """
        self.arrange()
        return BBox(0.0, 0.0, *self._size)

    def local_outline(self) -> PathData:
        """Union of the arranged children's outlines.

        Returns
        -------
        PathData
            The combined outline.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 4, 4), svg.rect(0, 0, 4, 4), gap=2).local_outline().bbox
        BBox(x=0.0, y=0.0, width=4.0, height=10.0)
        """
        self.arrange()
        return super().local_outline()

    def _duplicate(self) -> Element:
        """The deep copy behind :meth:`clone`, keeping the layout settings and the background.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 10, 10), padding=2, background="surface")
        >>> twin = card.clone()
        >>> twin.background is twin.children[0], twin.bbox == card.bbox
        (True, True)
        """
        duplicate = super()._duplicate()
        background = self.background
        if isinstance(duplicate, Frame) and background is not None:
            index = next(i for i, child in enumerate(self.children) if child is background)
            duplicate._background_child = duplicate.children[index]  # type: ignore[assignment]
        if isinstance(duplicate, Frame):
            positions = {id(child): i for i, child in enumerate(self.children)}
            duplicate._slot_list()[:] = [duplicate.children[positions[id(child)]]  # type: ignore[misc]
                                         for child in self.slots]
        return duplicate
    """Same as :meth:`clone`."""


def _background_shape(value: object) -> Element | None:
    """The background child for *value*: a shape as is, a role name or paint as a filled rect."""
    from ..color.color import parse_color
    from ..elements import Gradient, Pattern

    if value is None or (isinstance(value, Element) and not isinstance(value, (Gradient, Pattern))):
        return value  # type: ignore[return-value]
    if isinstance(value, str):
        try:
            parse_color(value)
        except ValueError:
            return Rect(0, 0, 1, 1).as_role(value)
    return Rect(0, 0, 1, 1, fill=value)  # type: ignore[arg-type]
