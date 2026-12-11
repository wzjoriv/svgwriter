"""
Stacks: ``VStack``, ``HStack`` and the ``Spacer`` that fills their free space.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, TypeVar

from ..._internal._component import keeps_constructor
from ..elements import Group
from ..elements.core import Element
from ..pathdata.data import BBox
from ._constants import (
    ALIGN_SHARE,
    ALIGNMENTS,
    CENTER,
    DISTRIBUTIONS,
    END,
    SPACE_AROUND,
    SPACE_BETWEEN,
    SPACE_EVENLY,
    SPACER_GROW,
    STACK_ALIGN,
    START,
    STRETCH,
    TOLERANCE,
)
from ._frame import Frame
from ._items import clamp, constrain, limits, options, prepare, wraps
from ._lengths import Edges, resolve
from ._measure import _child_bbox, move, resizable, resize

if TYPE_CHECKING:
    from ...types import Child, LayoutLength, LayoutMeasure

__all__ = ["HStack", "Spacer", "Stack", "VStack", "check_choice"]

SLOT_EXTRA = "_layout_slot_extra"
C = TypeVar("C", bound=str)


def check_choice(value: str, choices: tuple[C, ...], what: str) -> C:
    """*value* if it is one of *choices*, else a ValueError naming them.

    Parameters
    ----------
    value : str
        The name given.
    choices : tuple of str
        The valid names.
    what : str
        What the name sets, for the message.

    Returns
    -------
    str
        `value`.

    Raises
    ------
    ValueError
        If `value` is not in `choices`.

    Examples
    --------
    >>> from svgwriter.model.layout._stack import check_choice
    >>> check_choice("end", ("start", "end"), "align")
    'end'
    >>> check_choice("space-between", ("start", "space_between"), "justify")
    'space_between'
    """
    spelled = value.replace("-", "_") if isinstance(value, str) else value
    if spelled not in choices:
        raise ValueError(f"unknown {what} {value!r}; choose one of {', '.join(choices)}")
    return choices[choices.index(spelled)]


class Spacer(Group, component="spacer"):
    """Flexible empty space in a stack: spacers share the free space along the main axis.

    Parameters
    ----------
    grow : float, optional
        This spacer's share relative to the other spacers. Defaults to 1.

    Notes
    -----
    A stack with spacers fills its fixed size, so its ``justify`` has nothing left to
    distribute. In the output a spacer is an empty ``<g/>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> a, b = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
    >>> _ = svg.HStack(a, svg.Spacer(), b, width=100)
    >>> b.bbox.x
    90.0
    """

    def __init__(self, grow: float = SPACER_GROW, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.grow = grow

    def to_params(self) -> dict[str, Any] | None:
        """The current share, as the constructor takes it (saved in files).

        Returns
        -------
        dict or None
            ``{"grow": ...}``; None for a subclass with its own constructor.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Spacer(2).to_params()
        {'grow': 2.0}
        """
        return {"grow": self.grow} if keeps_constructor(self) else None

    @property
    def grow(self) -> float:
        """Share of the free space, relative to the other spacers.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.Spacer(2).grow
        2.0
        """
        return self._grow

    @grow.setter
    def grow(self, value: float) -> None:
        if value < 0:
            raise ValueError(f"a spacer's grow cannot be negative, got {value}")
        self._grow = float(value)


def _distribution(justify: str, free: float, count: int) -> tuple[float, float]:
    """Leading space and extra space between items for *justify* (negative free space falls back like CSS)."""
    if free < 0 and justify in (SPACE_BETWEEN, SPACE_AROUND, SPACE_EVENLY):
        justify = START if justify == SPACE_BETWEEN else CENTER
    if justify == CENTER:
        return free / 2, 0.0
    if justify == END:
        return free, 0.0
    if justify == SPACE_BETWEEN:
        return 0.0, free / (count - 1) if count > 1 else 0.0
    if justify == SPACE_AROUND:
        return free / count / 2, free / count
    if justify == SPACE_EVENLY:
        return free / (count + 1), free / (count + 1)
    return 0.0, 0.0


class Stack(Frame):
    """Children in a row or column, with a gap, alignment across and distribution along the axis.

    Use :class:`VStack` or :class:`HStack`; see :class:`Frame` for `padding`, `width`, `height`
    and the box parameters (`fill`, `stroke`, `radius`, `shadow`).

    Parameters
    ----------
    *children : Element
        The content, in order; :class:`Spacer` children take the free space.
    gap : length, optional
        Space between neighbours. Defaults to 0.
    align : {"start", "center", "end", "stretch"}, optional
        Placement across the axis, like CSS ``align-items``. ``"stretch"`` resizes rects,
        images and layout groups to the stack's cross size; other children stay at the start.
        Defaults to ``"start"``.
    justify : {"start", "center", "end", "space_between", "space_around", "space_evenly"}, optional
        Distribution of free space along the axis when the stack is larger than its content,
        like CSS ``justify-content``. Defaults to ``"start"``.
    **kwargs
        `padding`, `width`, `height`, the box parameters (`fill`, `stroke`, `stroke_width`, `radius`, `shadow`) and ``<g>`` attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> row = svg.HStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 4), gap=5, align="center")
    >>> row[1].bbox
    BBox(x=15.0, y=3.0, width=10.0, height=4.0)
    """

    axis: ClassVar[int] = 0
    """0 lays children out left to right, 1 top to bottom."""
    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "gap": ("gap", 0), "align": ("align_items", STACK_ALIGN), "justify": ("justify_content", START)}

    def __init__(
        self,
        *children: Child,
        gap: LayoutLength = 0,
        align: str = STACK_ALIGN,
        justify: str = START,
        **kwargs: Any,
    ) -> None:
        self._gap = gap
        self.align_items = align
        self.justify_content = justify
        super().__init__(*children, **kwargs)

    @property
    def gap(self) -> LayoutLength:
        """Space between neighbouring children.

        Examples
        --------
        >>> import svgwriter as svg
        >>> column = svg.VStack(svg.rect(0, 0, 4, 4), svg.rect(0, 0, 4, 4))
        >>> column.gap = 6
        >>> column.bbox.height
        14.0
        """
        return self._gap

    @gap.setter
    def gap(self, value: LayoutLength) -> None:
        resolve(value)
        self._gap = value

    @property
    def align_items(self) -> str:
        """Placement across the axis (the `align` argument): start, center, end or stretch.

        Examples
        --------
        >>> import svgwriter as svg
        >>> column = svg.VStack(svg.rect(0, 0, 20, 4), svg.rect(0, 0, 10, 4))
        >>> column.align_items = "end"
        >>> column[1].bbox.x
        10.0
        """
        return self._align

    @align_items.setter
    def align_items(self, value: str) -> None:
        self._align = check_choice(value, ALIGNMENTS, "align")

    @property
    def justify_content(self) -> str:
        """Distribution along the axis (the `justify` argument).

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 10, 4), width=30)
        >>> row.justify_content = "center"
        >>> row[0].bbox.x
        10.0
        """
        return self._justify

    @justify_content.setter
    def justify_content(self, value: str) -> None:
        self._justify = check_choice(value, DISTRIBUTIONS, "justify")

    def _position_items(self, items: list[Element], width: float | None, height: float | None, pad: Edges,
               scale: float) -> tuple[float, float]:
        main, cross = self.axis, 1 - self.axis
        gap = resolve(self._gap, scale)
        given = (width, height)
        measure = self.measure
        fit: list[float | None] = [None, None]
        fit[cross] = given[cross]
        entries: list[list[Any]] = []
        for child in items:
            child.__dict__.pop(SLOT_EXTRA, None)
            if isinstance(child, Spacer):
                entries.append([child, None, child.grow])
                continue
            prepare(child, given)
            box = _child_bbox(child, measure)
            if box is not None:
                box = constrain(child, box, given, scale, measure, (fit[0], fit[1]))
                entries.append([child, box, options(child).grow])
        given_along, given_across = given[main], given[cross]
        if main == 1 and given_across is None:
            self._wrap_to_siblings(entries, given, scale, measure)
        if given_along is not None:
            self._flex(entries, given_along - self._content(entries, gap), given, scale, measure)
        sizes = [(box.width, box.height) if box is not None else (0.0, 0.0) for _, box, _ in entries]
        across = given_across if given_across is not None else max((size[cross] for size in sizes), default=0.0)
        for entry in entries:
            child, box = entry[0], entry[1]
            if box is None or self._alignment(child) != STRETCH or not resizable(child):
                continue
            target = clamp(across, limits(child, cross, given_across, scale))
            sides: list[float | None] = [None, None]
            sides[cross] = target
            resize(child, box, sides[0], sides[1])
            stretched = _child_bbox(child, measure) if wraps(child) else None
            entry[1] = stretched if stretched is not None else BBox(
                box.x, box.y, *((box.width, target) if main == 0 else (target, box.height)))
        sizes = [(box.width, box.height) if box is not None else (0.0, 0.0) for _, box, _ in entries]
        content = self._content(entries, gap)
        along = given_along if given_along is not None else content
        free = along - content
        growth = sum(grow for child, _, grow in entries if isinstance(child, Spacer))
        lead, extra = (0.0, 0.0) if growth else _distribution(self._justify, free, len(entries))
        origin = (pad.left, pad.top)
        cursor = origin[main] + lead
        for (child, box, grow), size in zip(entries, sizes, strict=True):
            if box is None:
                cursor += max(free, 0.0) * grow / growth + gap + extra
                continue
            length, thickness = size[main], size[cross]
            share = ALIGN_SHARE[self._alignment(child)]
            offset = origin[cross] + (across - thickness) * share
            move(child, box, *((cursor, offset) if main == 0 else (offset, cursor)))
            cursor += length + gap + extra + child.__dict__.get(SLOT_EXTRA, 0.0)
        return (along, across) if main == 0 else (across, along)

    def _wrap_to_siblings(self, entries: list[list[Any]], given: tuple[float | None, float | None], scale: float,
                          measure: LayoutMeasure) -> None:
        """In a column sized by its content, wrap text blocks to the widest other child instead of widening it."""
        wrapping = [entry for entry in entries if entry[1] is not None and wraps(entry[0])
                    and options(entry[0]).width is None]
        others = [entry[1].width for entry in entries if entry[1] is not None and not wraps(entry[0])]
        if not wrapping or not others:
            return
        room = max(others)
        for entry in wrapping:
            if entry[1].width > room + TOLERANCE:
                floor = entry[0]._narrowest(0)
                entry[1] = constrain(entry[0], entry[1], given, scale, measure, (max(room, floor), None))

    def _alignment(self, child: Element) -> str:
        own = options(child).align
        return self._align if own is None else check_choice(own, ALIGNMENTS, "align")

    def _content(self, entries: list[list[Any]], gap: float) -> float:
        main = self.axis
        lengths = [0.0 if box is None else (box.width, box.height)[main] for _, box, _ in entries]
        lengths = [length + child.__dict__.get(SLOT_EXTRA, 0.0) for (child, _, _), length in zip(entries, lengths,
                                                                                                   strict=True)]
        return sum(lengths) + gap * max(len(entries) - 1, 0)

    def _flex(self, entries: list[list[Any]], free: float, given: tuple[float | None, float | None], scale: float,
              measure: LayoutMeasure) -> None:
        """Grow children with a ``grow`` share into *free* space, or narrow text blocks when it is negative."""
        main = self.axis
        for child, _, _ in entries:
            child.__dict__.pop(SLOT_EXTRA, None)
        if free > TOLERANCE:
            growing = [entry for entry in entries if entry[1] is not None and entry[2] > 0]
            if not growing:
                return
            spacers = sum(grow for child, box, grow in entries if box is None)
            caps = {id(entry[0]): (limits(entry[0], main, given[main], scale)[1] - (entry[1].width, entry[1].height)[main]
                                   if resizable(entry[0]) else float("inf")) for entry in growing}
            added = {id(entry[0]): 0.0 for entry in growing}
            remaining, active = free, list(growing)
            while active and remaining > TOLERANCE:
                total = spacers + sum(entry[2] for entry in active)
                capped = [entry for entry in active
                          if added[id(entry[0])] + remaining * entry[2] / total > caps[id(entry[0])] + TOLERANCE]
                if not capped:
                    for entry in active:
                        added[id(entry[0])] += remaining * entry[2] / total
                    break
                for entry in capped:
                    remaining -= caps[id(entry[0])] - added[id(entry[0])]
                    added[id(entry[0])] = caps[id(entry[0])]
                    active.remove(entry)
            for entry in growing:
                self._lengthen(entry, added[id(entry[0])], given, measure)
        elif free < -TOLERANCE:
            narrowing = [entry for entry in entries if entry[1] is not None and wraps(entry[0])
                         and options(entry[0]).width is None]
            room = {}
            for entry in narrowing:
                length = (entry[1].width, entry[1].height)[main]
                floor = max(entry[0]._narrowest(main), limits(entry[0], main, given[main], scale)[0])
                room[id(entry[0])] = max(length - floor, 0.0)
            total = sum(room.values())
            if total <= TOLERANCE:
                return
            take = min(-free, total)
            for entry in narrowing:
                self._lengthen(entry, -take * room[id(entry[0])] / total, given, measure)

    def _lengthen(self, entry: list[Any], amount: float, given: tuple[float | None, float | None],
                  measure: LayoutMeasure) -> None:
        if abs(amount) <= TOLERANCE:
            return
        main = self.axis
        child, box = entry[0], entry[1]
        if not resizable(child):
            object.__setattr__(child, SLOT_EXTRA, amount)
            return
        length = (box.width, box.height)[main] + amount
        sides: list[float | None] = [None, None]
        sides[main] = length
        resize(child, box, sides[0], sides[1])
        measured = _child_bbox(child, measure) if wraps(child) else None
        entry[1] = measured if measured is not None else BBox(
            box.x, box.y, *((length, box.height) if main == 0 else (box.width, length)))


class HStack(Stack, component="hstack"):
    """Children left to right; see :class:`Stack` for the arguments.

    Examples
    --------
    >>> import svgwriter as svg
    >>> row = svg.HStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), gap=4, padding=2)
    >>> row.bbox, row[1].bbox.x
    (BBox(x=0.0, y=0.0, width=28.0, height=14.0), 16.0)
    """

    axis: ClassVar[int] = 0


class VStack(Stack, component="vstack"):
    """Children top to bottom; see :class:`Stack` for the arguments.

    Examples
    --------
    >>> import svgwriter as svg
    >>> card = svg.VStack(svg.text("Total", font_size=12), svg.rect(0, 0, 80, 20, rx=4),
    ...                   gap=6, padding=10, align="stretch", fill="surface")
    >>> card.bbox.width, card[1].bbox.width
    (100.0, 80.0)
    """

    axis: ClassVar[int] = 1
