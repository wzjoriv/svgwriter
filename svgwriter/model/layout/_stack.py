"""
Stacks: ``VStack``, ``HStack`` and the ``Spacer`` that fills their free space.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Literal, TypeVar

from ..._internal._component import listed
from .._box_points import side_choice
from ..elements.core import Element
from ..pathdata.data import BBox
from ._constants import (
    ALIGN_SHARE,
    BASELINE,
    DISTRIBUTIONS,
    STACK_ALIGN,
    STACK_ALIGNMENTS,
    START,
    STRETCH,
    VISUAL,
)
from ._flow import SLOT_EXTRA, StackFlow, distribution
from ._layout import Layout
from ._lengths import resolve
from ._measure import _child_bbox, move, resizable, resize
from ._overflow import note_need
from ._sizing import clamp, constrain, explicit, limits, prepare, wraps
from ._spacer import Spacer

if TYPE_CHECKING:
    from ...document import Document
    from ...types import Child, LayoutLength, SizingMode

__all__ = ["HStack", "Stack", "VStack", "check_choice"]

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


class Stack(Layout, StackFlow):
    """Children in a row or column, with a gap, alignment across and distribution along the axis.

    Use :class:`VStack` or :class:`HStack`; see :class:`Layout` for `padding`, `width`, `height`
    and the box parameters (`fill`, `stroke`, `corner_radius`, `shadow`).

    Parameters
    ----------
    *children : Element
        The content, in order; :class:`Spacer` children take the free space.
    gap : length, optional
        Space between neighbors. Defaults to 0.
    align : {"start", "center", "end", "stretch", "baseline"}, optional
        Placement across the axis, like CSS ``align-items``. The sides across the axis say the same:
        ``"left"`` and ``"right"`` for a :class:`VStack`, ``"top"`` and ``"bottom"`` for an :class:`HStack`
        (stored as ``"start"`` and ``"end"``). ``"stretch"`` resizes rects,
        images and layout groups to the stack's cross size; other children stay at the start.
        ``"baseline"`` (an :class:`HStack` only) lines the first baseline of text children up, so labels of
        different sizes or with descenders sit on one line; children without text sit on that line with their
        bottom edge. Defaults to ``"start"``.
    justify : {"start", "center", "end", "space_between", "space_around", "space_evenly"}, optional
        Distribution of free space along the axis when the stack is larger than its content,
        like CSS ``justify-content``; the sides along the axis say ``"start"`` and ``"end"`` too
        (``"left"``/``"right"`` in an :class:`HStack`, ``"top"``/``"bottom"`` in a :class:`VStack`). Defaults to
        ``"start"``.
    sizing : {"visual", "geometry"}, optional
        The box children take up: ``"visual"`` counts stroke, markers and shadows so neighbors
        keep clear of them, ``"geometry"`` the bare :attr:`~svgwriter.Rect.bbox`. Defaults to ``"visual"``.
    **kwargs
        `padding`, `width`, `height`, the box parameters (`fill`, `stroke`, `stroke_width`, `corner_radius`, `shadow`) and ``<g>`` attributes.

    Examples
    --------
    >>> import svgwriter as svg
    >>> row = svg.HStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 4), gap=5, align="center")
    >>> row[1].bbox
    BBox(x=15.0, y=3.0, width=10.0, height=4.0)

    A stroked child takes up its stroke too; ``sizing="geometry"`` aligns the bare shapes:

    >>> thick = svg.rect(0, 0, 10, 10, stroke="black", stroke_width=8)
    >>> svg.HStack(thick, svg.rect(0, 0, 10, 10))[0].bbox.x
    4.0
    >>> svg.HStack(thick, svg.rect(0, 0, 10, 10), sizing="geometry")[0].bbox.x
    0.0
    """

    axis: ClassVar[int] = 0
    """0 lays children out left to right, 1 top to bottom."""
    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "gap": ("gap", 0), "align": ("align_items", STACK_ALIGN), "justify": ("justify_content", START)}

    def __init__(
        self,
        *children: Child | Document,
        gap: LayoutLength = 0,
        align: Literal["start", "center", "middle", "end", "stretch", "baseline", "left", "right", "top", "bottom"] = STACK_ALIGN,
        justify: Literal["start", "center", "middle", "end", "space_between", "space_around", "space_evenly", "space-between", "space-around", "space-evenly", "left", "right", "top", "bottom"] = START,
        sizing: SizingMode = VISUAL,
        **kwargs: Any,
    ) -> None:
        self._gap = gap
        self.align_items = align
        self.justify_content = justify
        super().__init__(*children, sizing=sizing, **kwargs)

    @property
    def gap(self) -> LayoutLength:
        """Space between neighboring children.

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
        """Placement across the axis (the `align` argument): start, center, end, stretch or baseline.

        Assigning a side across the axis (``"left"`` on a :class:`VStack`, ``"bottom"`` on an :class:`HStack`)
        stores it as ``"start"`` or ``"end"``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> column = svg.VStack(svg.rect(0, 0, 20, 4), svg.rect(0, 0, 10, 4))
        >>> column.align_items = "end"
        >>> column[1].bbox.x
        10.0
        >>> column.align_items = "left"
        >>> column.align_items, column[1].bbox.x
        ('start', 0.0)
        """
        return self._align

    @align_items.setter
    def align_items(self, value: str) -> None:
        choice = side_choice(value, 1 - self.axis, STACK_ALIGNMENTS, type(self).__name__)
        if choice == BASELINE and self.axis != 0:
            raise ValueError("align='baseline' lines up the text of a row: use it on an HStack")
        self._align = choice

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
        self._justify = side_choice(value, self.axis, DISTRIBUTIONS, type(self).__name__, "justify")

    @staticmethod
    def _baseline_drops(entries: list[list[Any]]) -> list[float]:
        """How far each child sits below the top of the row so the first baselines line up.

        A child without text counts its bottom edge as its baseline.
        """
        rises = []
        for child, box, _ in entries:
            if box is None or isinstance(child, Spacer):
                rises.append(0.0)
            elif child._has_baseline():  # type: ignore[attr-defined]
                rises.append(child.matrix.map(*child._baseline_point()).y - box.y)  # type: ignore[attr-defined]
            else:
                rises.append(box.height)
        line = max(rises, default=0.0)
        return [line - rise for rise in rises]

    def arrange(self, children: list[Element], width: float | None, height: float | None) -> tuple[float, float]:
        """Place the children in the content box and return its size (see :meth:`Layout.arrange`)."""
        pad, scale = self._pad, self._scale
        main, cross = self.axis, 1 - self.axis
        gap = resolve(self._gap, scale)
        given = (width, height)
        measure = self.sizing
        fit: list[float | None] = [None, None]
        fit[cross] = given[cross]
        entries: list[list[Any]] = []
        shared: list[float | None] = list(given)
        length = given[main]
        if length is not None:
            shared[main] = max(length - gap * max(len(children) - 1, 0), 0.0)
        reference = (shared[0], shared[1])
        for child in children:
            child.__dict__.pop(SLOT_EXTRA, None)
            if isinstance(child, Spacer):
                sizes = [0.0 if side is None else resolve(side, scale) for side in (child.width, child.height)]
                fixed = (child.width, child.height)[main] is not None
                entries.append([child, BBox(0.0, 0.0, *sizes), 0.0 if fixed else child.grow])
                continue
            prepare(child, reference)
            box = _child_bbox(child, measure)
            if box is not None:
                box = constrain(child, box, reference, scale, measure, (fit[0], fit[1]))
                entries.append([child, box, 0.0])
        given_along, given_across = given[main], given[cross]
        if main == 1 and given_across is None:
            self._wrap_to_siblings(entries, given, scale, measure)
        if given_along is not None:
            self._flex(entries, given_along - self._content(entries, gap), given, scale, measure)
        sizes = [(box.width, box.height) if box is not None else (0.0, 0.0) for _, box, _ in entries]
        drops = self._baseline_drops(entries) if self._align == BASELINE else [0.0] * len(entries)
        across = given_across if given_across is not None else max(
            (size[cross] + drop for size, drop in zip(sizes, drops, strict=True)), default=0.0)
        for entry in entries:
            child, box = entry[0], entry[1]
            if (box is None or self._align != STRETCH or isinstance(child, Spacer) or not resizable(child)
                    or explicit(child, cross)):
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
        if given_along is not None or given_across is not None:
            thick = max((size[cross] + drop for size, drop in zip(sizes, drops, strict=True)), default=0.0)
            note_need(self, (content, thick) if main == 0 else (thick, content), (width, height))
        else:
            note_need(self, (content, 0.0), (None, None))
        free = along - content
        growth = sum(grow for child, _, grow in entries if isinstance(child, Spacer))
        lead, extra = (0.0, 0.0) if growth else distribution(self._justify, free, len(entries))
        origin = (pad.left, pad.top)
        cursor = origin[main] + lead
        for (child, box, grow), size, drop in zip(entries, sizes, drops, strict=True):
            length, thickness = size[main], size[cross]
            if isinstance(child, Spacer):
                cursor += length + (max(free, 0.0) * grow / growth if grow else 0.0) + gap + extra
                continue
            if box is None:
                continue
            share = ALIGN_SHARE[self._align]
            offset = origin[cross] + (across - thickness) * share + drop
            move(child, box, *((cursor, offset) if main == 0 else (offset, cursor)))
            cursor += length + gap + extra + child.__dict__.get(SLOT_EXTRA, 0.0)
        return (along, across) if main == 0 else (across, along)


@listed("hstack")
class HStack(Stack):
    """Children left to right; see :class:`Stack` for the arguments.

    Examples
    --------
    >>> import svgwriter as svg
    >>> row = svg.HStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), gap=4, padding=2)
    >>> row.bbox, row[1].bbox.x
    (BBox(x=0.0, y=0.0, width=28.0, height=14.0), 16.0)

    Labels of different sizes share a baseline with ``align="baseline"``:

    >>> small, large = svg.text("Pricing", font_size=12), svg.text("Plan", font_size=30)
    >>> _ = svg.HStack(small, large, gap=4, align="baseline")
    >>> small.baseline_left.y == large.baseline_left.y
    True
    """

    axis: ClassVar[int] = 0


@listed("vstack")
class VStack(Stack):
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
