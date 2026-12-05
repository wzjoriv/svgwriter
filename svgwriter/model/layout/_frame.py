"""
``Frame``: the base of layout groups (padding, size, background, lazy arranging) and ``settle``.
"""

from __future__ import annotations

from collections.abc import Generator, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, ClassVar, TypeVar, cast

from ..._internal._generation import LAYOUT_PASS, generation
from ..._internal._smart import keeps_constructor
from ..._internal._typing import Self
from ..attributes.rules import frozen_rules
from ..elements import Group, Rect
from ..elements.core import Element
from ..pathdata.data import BBox, PathData
from ..transform.matrix import Matrix
from ._constants import GEOMETRY, MEASURES, TOLERANCE, VISUAL
from ._items import clamp, constrain, options, pin_point, prepare
from ._lengths import Edges, edges, relative, resolve, user_scale
from ._measure import _child_bbox, measuring, move, resizable, resize

if TYPE_CHECKING:
    from ...types import Child, LayoutLength, LayoutMeasure, PaddingLike, PaintLike

__all__ = ["Frame", "settle", "settled"]


def _limit(value: LayoutLength | None) -> LayoutLength | None:
    if value is not None:
        resolve(value, reference=0.0)
    return value

C = TypeVar("C", bound="Child")

class _Pass(dict[int, Element]):
    """The groups arranged in one pass, by id (holding them keeps their ids from being reused).

    It also watches the generation: the pass is clean while the generation moves only inside
    arranging, so once it ends with nothing else changed, its groups are stamped as current.
    """

    __slots__ = ("clean", "depth", "last")

    def __init__(self) -> None:
        super().__init__()
        self.clean = True
        self.depth = 0
        self.last = generation()


_DONE = cast("ContextVar[_Pass | None]", LAYOUT_PASS)
"""The open pass."""


def _environment() -> tuple[object, ...]:
    """The context outside the tree that layout reads: the active theme and the static-fonts switch."""
    from ..._internal._typography._font_match import STATIC_FONTS
    from ..theme.theme import active_theme

    return active_theme(), STATIC_FONTS.get()


def _current(stamp: tuple[object, tuple[object, ...]] | None) -> bool:
    """Whether an arrangement stamped *stamp* still holds: nothing changed and the context is the same."""
    if stamp is None or stamp[0] is not generation():
        return False
    return all(old is new for old, new in zip(stamp[1], _environment(), strict=True))


@contextmanager
def _layout_pass() -> Generator[_Pass, None, None]:
    """One pass in which each layout group arranges at most once (joins an open pass).

    When the outermost pass ends and nothing but arranging changed the tree during it, every group
    it arranged is stamped with the generation, so later reads reuse the arrangement until the
    next change.
    """
    done = _DONE.get()
    if done is not None:
        yield done
        return
    done = _Pass()
    token = _DONE.set(done)
    try:
        with frozen_rules(), measuring():
            yield done
    finally:
        _DONE.reset(token)
    if done.clean and done.last is generation():
        stamp = (done.last, _environment())
        for group in done.values():
            object.__setattr__(group, "_stamp", stamp)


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
        Fixed outer size; None sizes the frame to its content. A percentage (``"50%"``) is a
        share of the parent layout's inner box, and fits the content while the parent itself
        sizes to its content. Defaults to None.
    min_width, max_width, min_height, max_height : length, optional
        Limits on the outer size, whether it fits the content, is fixed, grows or is stretched
        by the parent; percentages as for `width`. Defaults to None.
    aspect_ratio : float, optional
        Width divided by height: a frame given one side takes the other from it, and a frame
        fitting its content grows the short side to the ratio. Defaults to None.
    clip : bool, optional
        Clip the content to the frame's box, so nothing paints outside it and the parent
        measures the frame by its box alone. Defaults to False.
    background : Element, str, Color or paint, optional
        A shape sized to the frame and drawn behind the children, or a plain rect filled with
        a paint: a theme role name (``"surface"``), a colour (``"#eef"``, ``"tomato"``, a
        :class:`~svgwriter.Color`) or a gradient or pattern. A string that parses as a colour
        is a colour; any other string is a role name. Defaults to None.
    fill, stroke : str, Color or paint, optional
        Box shorthands: the frame draws its own background rect in this fill and outline
        (``fill="white", stroke="#ddd"``), with no `background` needed. With a role name or
        colour `background` they style the rect it makes (`fill` with a colour `background`
        raises: give the colour once); an element `background` is drawn as given. On a
        :class:`~svgwriter.TextBlock` they are the text's paint instead. Defaults to None.
    stroke_width : length, optional
        Outline width of the background rect. Defaults to None.
    radius : length, optional
        Corner radius of the background rect the frame makes (from `fill`, `stroke` or a role
        name, colour or paint `background`). Defaults to None (square corners).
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

    A rounded card from the box shorthands:

    >>> tile = svg.VStack(svg.rect(0, 0, 40, 10), padding=6, fill="white", stroke="#ddd", radius=8)
    >>> tile.background.rx, tile.background.bbox.width
    (8.0, 52.0)
    """

    arranges_children: ClassVar[bool] = True
    _line_boxes: ClassVar[bool] = False
    made: ClassVar[bool] = False
    _size: tuple[float, float] = (0.0, 0.0)
    _arranging: bool = False
    _stamp: tuple[object, tuple[object, ...]] | None = None
    """The generation and context of the last clean arrangement; it holds while both are unchanged."""
    _background_child: Element | None = None
    _background_value: Any = None
    """What `background` was given (role name, paint or element), so the box shorthands can rebuild the rect."""
    _box: ClassVar[dict[str, Any]] = {}
    """The box shorthands that are set (`fill`, `stroke`, `stroke_width`, `radius`); replaced, never mutated."""
    _box_paints: ClassVar[bool] = True
    """Whether `fill`, `stroke` and `stroke_width` paint the frame's box; False keeps them the group's own
    presentation attributes (a text block, whose fill is its text colour)."""
    _stretched: tuple[float | None, float | None] = (None, None)
    _referred: tuple[float | None, float | None] = (None, None)
    _min_width: LayoutLength | None = None
    _max_width: LayoutLength | None = None
    _min_height: LayoutLength | None = None
    _max_height: LayoutLength | None = None
    _aspect_ratio: float | None = None
    _clip: bool = False
    _clip_box: Rect | None = None
    _takes_children: ClassVar[bool] = True
    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "padding": ("padding", 0), "width": ("width", None), "height": ("height", None),
        "min_width": ("min_width", None), "max_width": ("max_width", None), "min_height": ("min_height", None),
        "max_height": ("max_height", None), "aspect_ratio": ("aspect_ratio", None), "clip": ("clipped", False),
        "background": ("_background_parameter", None), "fill": ("_box_fill", None),
        "stroke": ("_box_stroke", None), "stroke_width": ("_box_stroke_width", None), "radius": ("radius", None),
        "measure": ("measure", VISUAL)}
    """Each constructor argument a layout saves: the property holding it and its default (left out when equal)."""

    def __init__(
        self,
        *children: Child,
        padding: PaddingLike = 0,
        width: LayoutLength | None = None,
        height: LayoutLength | None = None,
        min_width: LayoutLength | None = None,
        max_width: LayoutLength | None = None,
        min_height: LayoutLength | None = None,
        max_height: LayoutLength | None = None,
        aspect_ratio: float | None = None,
        clip: bool = False,
        background: Element | str | None = None,
        fill: PaintLike = None,
        stroke: PaintLike = None,
        stroke_width: LayoutLength | None = None,
        radius: LayoutLength | None = None,
        measure: LayoutMeasure = VISUAL,
        **kwargs: Any,
    ) -> None:
        Frame.made = True
        self.measure = measure
        box: dict[str, Any] = {"fill": fill, "stroke": stroke, "stroke_width": stroke_width}
        if not self._box_paints:
            kwargs.update((name, value) for name, value in box.items() if value is not None)
            box = {}
        box["radius"] = radius
        super().__init__(*children, **kwargs)
        edges(padding)
        self._padding = padding
        self._width = width
        self._height = height
        if min_width is not None:
            self.min_width = min_width
        if max_width is not None:
            self.max_width = max_width
        if min_height is not None:
            self.min_height = min_height
        if max_height is not None:
            self.max_height = max_height
        if aspect_ratio is not None:
            self.aspect_ratio = aspect_ratio
        if clip:
            self.clipped = True
        self._box = {name: value for name, value in box.items() if value is not None}  # type: ignore[misc]
        self.background = background

    def to_params(self) -> dict[str, Any] | None:
        """The current options and children in layout order, as the constructor takes them (saved in files).

        Item options (:func:`~svgwriter.layout.item`) travel with the children.

        Returns
        -------
        dict or None
            Argument names and values, defaults left out; None for a subclass with its own constructor,
            which is saved by its own arguments.

        Examples
        --------
        >>> import svgwriter as svg
        >>> column = svg.VStack(svg.rect(0, 0, 4, 4), gap=3)
        >>> column.gap = 5
        >>> params = column.to_params()
        >>> params["gap"], len(params["children"])
        (5, 1)
        """
        if not keeps_constructor(self):
            return None
        params: dict[str, Any] = {"children": self.slots} if self._takes_children else {}
        for klass in reversed(type(self).__mro__):
            for name, (attribute, default) in klass.__dict__.get("_parameters", {}).items():
                if not self._box_paints and name in BOX_PAINTS:
                    continue
                value = getattr(self, attribute)
                if value is default or (type(value) is type(default) and value == default):
                    params.pop(name, None)
                else:
                    params[name] = value
        return params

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
    def min_width(self) -> LayoutLength | None:
        """Smallest outer width, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 10, 10), min_width=30)
        >>> row.bbox.width
        30.0
        """
        return self._min_width

    @min_width.setter
    def min_width(self, value: LayoutLength | None) -> None:
        self._min_width = _limit(value)

    @property
    def max_width(self) -> LayoutLength | None:
        """Largest outer width, or None; text blocks inside wrap to fit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 50, 10), max_width=30)
        >>> row.bbox.width
        30.0
        """
        return self._max_width

    @max_width.setter
    def max_width(self, value: LayoutLength | None) -> None:
        self._max_width = _limit(value)

    @property
    def min_height(self) -> LayoutLength | None:
        """Smallest outer height, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 10, 10), min_height=25).bbox.height
        25.0
        """
        return self._min_height

    @min_height.setter
    def min_height(self, value: LayoutLength | None) -> None:
        self._min_height = _limit(value)

    @property
    def max_height(self) -> LayoutLength | None:
        """Largest outer height, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 10, 40), max_height=25).bbox.height
        25.0
        """
        return self._max_height

    @max_height.setter
    def max_height(self, value: LayoutLength | None) -> None:
        self._max_height = _limit(value)

    @property
    def aspect_ratio(self) -> float | None:
        """Width divided by height, or None for no ratio.

        Examples
        --------
        >>> import svgwriter as svg
        >>> tile = svg.VStack(svg.rect(0, 0, 10, 10), width=40, aspect_ratio=2)
        >>> tile.bbox.height
        20.0
        """
        return self._aspect_ratio

    @aspect_ratio.setter
    def aspect_ratio(self, value: float | None) -> None:
        if value is not None and not value > 0:
            raise ValueError(f"an aspect ratio must be positive, got {value}")
        self._aspect_ratio = None if value is None else float(value)

    @property
    def clipped(self) -> bool:
        """Whether the content is clipped to the frame's box (the `clip` argument).

        Examples
        --------
        >>> import svgwriter as svg
        >>> window = svg.VStack(svg.rect(0, 0, 50, 50), width=20, height=20, clip=True)
        >>> window.clipped, window.visual_bbox.width
        (True, 20.0)
        """
        return self._clip

    @clipped.setter
    def clipped(self, value: bool) -> None:
        self._clip = bool(value)
        if not value and self._clip_box is not None:
            region = self.clip_region
            if region is not None and any(child is self._clip_box for child in region.children):
                self.unclip()
            self._clip_box = None

    @property
    def _limits(self) -> tuple[tuple[LayoutLength | None, LayoutLength | None],
                               tuple[LayoutLength | None, LayoutLength | None]]:
        return (self._min_width, self._max_width), (self._min_height, self._max_height)

    @property
    def _reference(self) -> tuple[float | None, float | None]:
        return self._referred

    @_reference.setter
    def _reference(self, value: tuple[float | None, float | None]) -> None:
        if value != self._referred:
            self._referred = value
            done = _DONE.get()
            if done is not None:
                done.pop(id(self), None)

    @property
    def measure(self) -> LayoutMeasure:
        """The box children take up: ``"visual"`` (stroke and effects included) or ``"geometry"``.

        With ``"visual"`` (the default) an effect on a child, such as a glow on a label, grows
        this frame by the effect's reach; ``"geometry"`` keeps the frame at its children's
        geometric size and lets the effect paint over the padding.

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
        child = super().append(child)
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
        child = super().insert(index, child)
        if isinstance(child, Element) and child is not self._background_child:
            slots = [item for item in self._slot_list() if item is not child]
            position = next(i for i, item in enumerate(self.children) if item is child)
            later = {id(item) for item in self.children[position + 1:]}
            following = next((i for i, item in enumerate(slots) if id(item) in later), len(slots))
            slots.insert(following, child)
            self._slot_list()[:] = slots
        return child

    def __iter__(self) -> Iterator[Element]:
        """The child elements, without the :attr:`background` (``frame[0]`` is the first child).

        ``frame.children`` still lists every node, background included, in drawing order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.circle(0, 0, 2), padding=2, background="surface")
        >>> card[0].tag, len(card), card.background.tag, len(card.children)
        ('circle', 1, 'rect', 2)
        """
        background = self.background
        return (child for child in self.children if isinstance(child, Element) and child is not background)

    def __len__(self) -> int:
        return len(self.children) - (self.background is not None)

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
        if "fill" in self._box and value is not None and not isinstance(value, Element) and (
                not isinstance(value, str) or _is_color(value)):
            raise ValueError(f"background={value!r} and fill={self._box['fill']!r} both colour the box; "
                             "give the colour once")
        self._background_value = value
        self._build_background()

    def _build_background(self) -> None:
        """Make the background child from the given `background` and the box shorthands."""
        old = self.background
        if old is not None:
            self.remove(old)
        value = _background_shape(self._background_value, self._box)
        self._background_child = value
        if value is not None:
            self.insert(0, value)

    @property
    def _background_parameter(self) -> Any:
        """The `background` to save: None or a role name or colour as given, else the drawn shape."""
        value = self._background_value
        return value if value is None or isinstance(value, str) else self.background

    def _box_value(self, name: str) -> Any:
        return self._box.get(name) if self._box_paints else self.get(name)

    def _set_box(self, name: str, value: Any) -> None:
        if name != "radius" and not self._box_paints:
            self.set(name, value)
            return
        box = {key: item for key, item in self._box.items() if key != name}
        if value is not None:
            box[name] = value
        if name == "fill" and value is not None and self._background_value is not None:
            background = self._background_value
            if not isinstance(background, Element) and (not isinstance(background, str) or _is_color(background)):
                raise ValueError(f"fill={value!r} and background={background!r} both colour the box; "
                                 "give the colour once")
        self._box = box  # type: ignore[misc]
        self._build_background()

    @property
    def _box_fill(self) -> Any:
        return self._box.get("fill")

    @property
    def _box_stroke(self) -> Any:
        return self._box.get("stroke")

    @property
    def _box_stroke_width(self) -> Any:
        return self._box.get("stroke_width")

    @property
    def fill(self) -> Any:  # type: ignore[override]
        """Fill of the frame's background rect (a box shorthand), or None.

        On a :class:`~svgwriter.TextBlock` it is the text colour instead (the ``fill`` attribute).

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 10, 10), padding=2)
        >>> card.fill = "white"
        >>> str(card.background.fill), card.background.bbox.width
        ('white', 14.0)
        """
        return self._box_value("fill")

    @fill.setter
    def fill(self, value: Any) -> None:
        self._set_box("fill", value)

    @property
    def stroke(self) -> Any:  # type: ignore[override]
        """Outline of the frame's background rect (a box shorthand), or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 10, 10), stroke="#ddd")
        >>> str(card.background.stroke), str(card.background.fill)
        ('#dddddd', 'none')
        """
        return self._box_value("stroke")

    @stroke.setter
    def stroke(self, value: Any) -> None:
        self._set_box("stroke", value)

    @property
    def stroke_width(self) -> Any:  # type: ignore[override]
        """Outline width of the frame's background rect (a box shorthand), or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 10, 10), stroke="black", stroke_width=2).background.stroke_width
        2.0
        """
        return self._box_value("stroke_width")

    @stroke_width.setter
    def stroke_width(self, value: Any) -> None:
        self._set_box("stroke_width", value)

    @property
    def radius(self) -> LayoutLength | None:
        """Corner radius of the background rect the frame makes, or None for square corners.

        It rounds the rect made from the box shorthands or from a role name, colour or paint
        `background`; an element given as `background` is drawn as given.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 30, 10), padding=5, background="surface", radius=6)
        >>> card.background.rx
        6.0
        """
        return self._box.get("radius")

    @radius.setter
    def radius(self, value: LayoutLength | None) -> None:
        self._set_box("radius", value)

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
        if self._arranging or _current(self._stamp):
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
            if done.depth == 0 and done.last is not generation():
                done.clean = False  # something besides arranging changed the tree inside the pass
            done.depth += 1
            object.__setattr__(self, "_arranging", True)
            try:
                self._arrange_now()
            finally:
                object.__setattr__(self, "_arranging", False)
                done.depth -= 1
                if not done.depth:
                    done.last = generation()
            done[id(self)] = self
        return self

    def _arrange_now(self) -> None:
        scale = user_scale(self)
        pad = edges(self._padding, scale)
        reference = self._referred
        outer = [self._stretched[axis] if self._stretched[axis] is not None
                 else relative(fixed, scale, reference[axis])
                 for axis, fixed in enumerate((self._width, self._height))]
        bounds = [self._bounds(axis, reference[axis], scale) for axis in (0, 1)]
        constrained = bounds != [None, None] or self._aspect_ratio is not None
        if constrained:
            outer = self._constrain_outer(outer, bounds)
        background = self.background
        items = self.slots
        flowing = [child for child in items if pin_point(child) is None]
        content = self._lay_out(flowing, outer, pad, scale)
        size = [outer[0] if outer[0] is not None else content[0] + pad.horizontal,
                outer[1] if outer[1] is not None else content[1] + pad.vertical]
        if constrained and None in outer:
            fitted = self._constrain_fit(size, outer, bounds)
            if any(abs(a - b) > TOLERANCE for a, b in zip(fitted, size, strict=True)):
                self._lay_out(flowing, [fitted[0], fitted[1]], pad, scale)
                size = fitted
        self._size = (size[0], size[1])
        if background is not None:
            self._fit_background(background)
        if len(flowing) != len(items):
            self._place_pinned([child for child in items if pin_point(child) is not None], pad, scale)
        if self._clip:
            self._clip_to_box()
        for child in items:
            if isinstance(child, Frame):
                child.arrange()

    def _lay_out(self, items: list[Element], outer: list[float | None], pad: Edges,
                 scale: float) -> tuple[float, float]:
        inner = [None if side is None else max(side - extra, 0.0)
                 for side, extra in zip(outer, (pad.horizontal, pad.vertical), strict=True)]
        return self._position_items(items, inner[0], inner[1], pad, scale)

    def _bounds(self, axis: int, reference: float | None, scale: float) -> tuple[float, float] | None:
        low, high = self._limits[axis]
        if low is None and high is None:
            return None
        lowest = relative(low, scale, reference) or 0.0
        highest = relative(high, scale, reference)
        return lowest, float("inf") if highest is None else max(highest, lowest)

    def _constrain_outer(self, outer: list[float | None],
                         bounds: list[tuple[float, float] | None]) -> list[float | None]:
        sides: list[float | None] = []
        for side, limit in zip(outer, bounds, strict=True):
            sides.append(side if side is None or limit is None else clamp(side, limit))
        ratio = self._aspect_ratio
        if ratio is not None and (sides[0] is None) != (sides[1] is None):
            if sides[0] is not None:
                sides[1] = sides[0] / ratio
            elif sides[1] is not None:
                sides[0] = sides[1] * ratio
        return sides

    def _constrain_fit(self, size: list[float], outer: list[float | None],
                       bounds: list[tuple[float, float] | None]) -> list[float]:
        fitted = []
        for side, given, limit in zip(size, outer, bounds, strict=True):
            fitted.append(side if given is not None or limit is None else clamp(side, limit))
        ratio = self._aspect_ratio
        if ratio is not None and outer == [None, None]:
            width = max(fitted[0], fitted[1] * ratio)
            if bounds[0] is not None:
                width = clamp(width, bounds[0])
            fitted = [width, width / ratio]
        return fitted

    def _place_pinned(self, pinned: list[Element], pad: Edges, scale: float) -> None:
        width, height = self._size
        inner = (max(width - pad.horizontal, 0.0), max(height - pad.vertical, 0.0))
        measure = self.measure
        for child in pinned:
            prepare(child, (inner[0], inner[1]))
            box = _child_bbox(child, measure)
            if box is None:
                continue
            box = constrain(child, box, (inner[0], inner[1]), scale, measure)
            points = pin_point(child)
            if points is None:
                continue
            (cx, cy), (px, py) = points
            shift = options(child).offset
            dx, dy = resolve(shift[0], scale, width), resolve(shift[1], scale, height)
            move(child, box, px * width - cx * box.width + dx, py * height - cy * box.height + dy)

    def _clip_to_box(self) -> None:
        width, height = self._size
        box = self._clip_box
        region = self.clip_region
        if box is None or region is None or not any(child is box for child in region.children):
            box = Rect(0, 0, width, height)
            self._clip_box = box
            self.clip(box)
            return
        for name, value in (("width", width), ("height", height)):
            if box.attributes.get(name) != value:
                box.attributes[name] = value

    @property
    def visual_bbox(self) -> BBox | None:
        """Bounding box of what is painted, in parent coordinates, leaving out pinned children.

        A frame that is :attr:`clipped` paints only inside its box. Pinned children float over
        the frame without changing its size, so its parent leaves no room for them.

        Returns
        -------
        BBox or None
            The box.

        Examples
        --------
        >>> import svgwriter as svg
        >>> badge = svg.layout.item(svg.circle(0, 0, 5), pin=("center", "top_right"))
        >>> card = svg.VStack(svg.rect(0, 0, 40, 20), badge)
        >>> card.visual_bbox
        BBox(x=0.0, y=0.0, width=40.0, height=20.0)
        """
        return super().visual_bbox

    def _visual_bbox(self) -> BBox | None:
        with self._held():
            return self._painted_box((False, False))

    def _layout_box(self) -> BBox | None:
        """The box a parent layout gives this frame: :attr:`visual_bbox`, held to the frame's own
        box on the axes its background or fixed size bounds, so children's effects paint outside."""
        with self._held():
            return self._painted_box(self._held_axes())

    def _held_axes(self) -> tuple[bool, bool]:
        """Axes on which the frame's own box (with its background's painting) bounds it in a parent layout:
        both with a background, else the fixed sides."""
        if self.background is not None:
            return True, True
        return self._width is not None, self._height is not None

    def _painted_box(self, held: tuple[bool, bool]) -> BBox | None:
        if not any(held) and not self._clip and not self._line_boxes and not any(
                isinstance(child, Element) and pin_point(child) is not None for child in self.children):
            return super()._visual_bbox()
        from ..._internal._visual import filter_box

        geometry = self._local_bbox()
        painted = geometry
        if not self._clip:
            for child in self.children:
                if not isinstance(child, Element) or pin_point(child) is not None or (
                        self._line_boxes and child.tag == "text"):
                    continue
                part = getattr(child, "visual_bbox", None)
                if part is not None:
                    painted = painted.union(part)
            if any(held):
                own = geometry
                background = self.background
                drawn = getattr(background, "visual_bbox", None) if background is not None else None
                if drawn is not None:
                    own = own.union(drawn)    # the background's own stroke and effects still count
                if held[0]:
                    painted = BBox(own.x, painted.y, own.width, painted.height)
                if held[1]:
                    painted = BBox(painted.x, own.y, painted.width, own.height)
        box = filter_box(self, geometry, painted)
        if box is None:
            return None
        m = self.matrix
        if m.is_identity:
            return box
        corners = [(box.x, box.y), (box.x + box.width, box.y), (box.x, box.y + box.height),
                   (box.x + box.width, box.y + box.height)]
        return BBox.from_points(m.map(*p) for p in corners)

    def _edges(self) -> Edges:
        """The padding in user units (for exporters that write it as their own insets)."""
        return edges(self._padding, user_scale(self))

    def _position_items(self, items: list[Element], width: float | None, height: float | None, pad: Edges,
               scale: float) -> tuple[float, float]:
        """Place *items* in the content box and return its size; subclasses implement the layout."""
        raise NotImplementedError

    def _fit_background(self, background: Element) -> None:
        width, height = self._size
        if resizable(background):
            box = _child_bbox(background, GEOMETRY)
            if box is not None:
                resize(background, box, width, height)
                move(background, BBox(box.x, box.y, width, height), 0.0, 0.0)
            return
        local = background.local_bbox if hasattr(background, "local_bbox") else None
        if local is None or local.width < TOLERANCE or local.height < TOLERANCE:
            return
        sx, sy = width / local.width, height / local.height
        background.matrix = Matrix(sx, 0.0, 0.0, sy, -local.x * sx, -local.y * sy)  # type: ignore[attr-defined]

    def _local_bbox(self) -> BBox:
        """The frame's box: its local origin to its outer size.

        Returns
        -------
        BBox
            ``(0, 0, width, height)`` after arranging.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.HStack(svg.rect(0, 0, 10, 4), svg.rect(0, 0, 6, 8), padding=1).local_bbox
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
        with self._held():
            return super().local_outline()

    @contextmanager
    def _held(self) -> Generator[None, None, None]:
        """Arrange the whole layout tree this frame is in and keep it for the block.

        Measuring each child on its own would lay the tree out again per child (quadratic);
        inside the block every group arranges at most once.
        """
        if _DONE.get() is not None:
            self.arrange()
            yield
            return
        top: Element = self
        while top.parent is not None and top.parent.arranges_children:
            top = top.parent
        with _layout_pass():
            top.arrange()  # type: ignore[attr-defined]
            yield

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
            if self._background_value is background:
                duplicate._background_value = duplicate._background_child
        if isinstance(duplicate, Frame):
            positions = {id(child): i for i, child in enumerate(self.children)}
            duplicate._slot_list()[:] = [duplicate.children[positions[id(child)]]  # type: ignore[misc]
                                         for child in self.slots]
        return duplicate
    """Same as :meth:`clone`."""


BOX_PAINTS = ("fill", "stroke", "stroke_width")
"""The box shorthands that are paints (a text block keeps them as its own attributes)."""


def _is_color(value: str) -> bool:
    from ..color.color import parse_color

    try:
        parse_color(value)
    except ValueError:
        return False
    return True


def _background_shape(value: object, box: dict[str, Any] | None = None) -> Element | None:
    """The background child for *value* and the box shorthands in *box*.

    A shape is used as is; a role name or paint becomes a rect, which the shorthands (``fill``,
    ``stroke``, ``stroke_width``, ``radius``) style; with *value* None they make a rect of their own.
    """
    from ..elements import Gradient, Pattern

    box = box or {}
    if isinstance(value, Element) and not isinstance(value, (Gradient, Pattern)):
        return value
    if value is None:
        if not any(name in box for name in BOX_PAINTS):
            return None
        rect = Rect(0, 0, 1, 1, fill=box.get("fill", "none"))
    elif isinstance(value, str) and not _is_color(value):
        rect = Rect(0, 0, 1, 1).as_role(value)
        if "fill" in box:
            rect.fill = box["fill"]
    else:
        rect = Rect(0, 0, 1, 1, fill=value)  # type: ignore[arg-type]
    for name in ("stroke", "stroke_width"):
        if name in box:
            rect.set(name, box[name])
    if "radius" in box:
        rect.rx = box["radius"]
    return rect
