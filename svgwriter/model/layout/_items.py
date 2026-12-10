"""
Per-child layout options (``item``): growing, size limits, percentages, own alignment and pinning.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, TypeVar

from ..._internal._component import CHILD_STATES
from ..._internal._generation import bump
from ..elements.core import Element
from ..pathdata.data import BBox
from ._constants import ALIGNMENTS, POINTS, TOLERANCE
from ._lengths import relative, resolve
from ._measure import _child_bbox, release, resizable, resize

if TYPE_CHECKING:
    from ...types import LayoutLength, LayoutMeasure

__all__ = ["Item", "clamp", "constrain", "item", "limits", "options", "pin_point", "prepare", "wraps"]

E = TypeVar("E", bound=Element)
ITEM = "_layout_item"
SIDES = ("width", "height")


def _point(value: str) -> str:
    spelled = value.replace("-", "_") if isinstance(value, str) else value
    if spelled not in POINTS:
        raise ValueError(f"unknown point {value!r}; choose one of {', '.join(POINTS)}")
    return spelled


@dataclass(frozen=True)
class Item:
    """The layout options of one child, set with :func:`item`.

    Attributes
    ----------
    grow : float
        Share of a stack's free space along its axis.
    width, height : length or None
        Size the layout gives the child; a percentage refers to the parent's inner box.
    min_width, max_width, min_height, max_height : length or None
        Limits on the size the layout gives the child.
    align : str or None
        The child's own alignment, in place of the parent's.
    justify : str or None
        The child's own horizontal placement in a grid cell.
    pin : (str, str) or None
        The child's point and the parent's point it is pinned to.
    offset : (length, length)
        Shift of a pinned child.

    Examples
    --------
    >>> from svgwriter.model.layout._items import Item
    >>> Item(grow=1).grow
    1.0
    """

    grow: float = 0.0
    width: LayoutLength | None = None
    height: LayoutLength | None = None
    min_width: LayoutLength | None = None
    max_width: LayoutLength | None = None
    min_height: LayoutLength | None = None
    max_height: LayoutLength | None = None
    align: str | None = None
    justify: str | None = None
    pin: tuple[str, str] | None = None
    offset: tuple[LayoutLength, LayoutLength] = (0, 0)

    def __post_init__(self) -> None:
        object.__setattr__(self, "grow", float(self.grow))


NO_ITEM = Item()


def item(
    child: E,
    *,
    grow: float = 0.0,
    width: LayoutLength | None = None,
    height: LayoutLength | None = None,
    min_width: LayoutLength | None = None,
    max_width: LayoutLength | None = None,
    min_height: LayoutLength | None = None,
    max_height: LayoutLength | None = None,
    align: str | None = None,
    justify: str | None = None,
    pin: str | tuple[str, str] | None = None,
    offset: tuple[LayoutLength, LayoutLength] = (0, 0),
) -> E:
    """Set how layouts size and place *child*, and return it.

    The options stay with the child, so it can be set before or after the child joins a layout,
    inline (``svg.HStack(a, svg.layout.item(b, grow=1))``). Each call replaces the earlier
    options; ``item(child)`` clears them.

    Parameters
    ----------
    child : Element
        Any element a layout may hold.
    grow : float, optional
        Share of a stack's free space along its axis, shared with the other growing children and
        :class:`~svgwriter.Spacer` children by their shares. Rects, images, text blocks and layout
        groups stretch; other shapes keep their size and the space goes to their slot. Defaults to 0.
    width, height : length, optional
        The size the layout gives the child (resizable children only); ``"50%"`` is half of the
        parent's inner width or height, and is ignored while the parent sizes to its content.
        Defaults to None.
    min_width, max_width, min_height, max_height : length, optional
        Limits on the size the layout gives a resizable child, when it grows, stretches or
        starts outside them; percentages as for `width`. Defaults to None.
    align : str, optional
        The child's own alignment in place of the parent's: ``"start"``, ``"center"``,
        ``"end"`` or ``"stretch"`` across a stack (vertically in a grid cell), or a point such
        as ``"top_right"`` in an :class:`~svgwriter.Overlay`. Defaults to None.
    justify : {"start", "center", "end", "stretch"}, optional
        The child's own horizontal placement in a grid cell. Defaults to None.
    pin : str or (str, str), optional
        Float the child over its parent instead of laying it out: ``"top_right"`` puts the
        child's top-right corner on the parent's, ``("center", "top_right")`` the child's centre
        on the parent's top-right corner. Points: ``"top_left"``, ``"top"``, ``"top_right"``,
        ``"left"``, ``"center"``, ``"right"``, ``"bottom_left"``, ``"bottom"``,
        ``"bottom_right"``. A pinned child does not change the parent's size. Defaults to None.
    offset : (length, length), optional
        Shift of a pinned child, right and down. Defaults to ``(0, 0)``.

    Returns
    -------
    Element
        `child`.

    Raises
    ------
    ValueError
        For a negative `grow`, an unknown alignment or point, or a minimum above its maximum.

    See Also
    --------
    svgwriter.Spacer : Empty space that grows.

    Notes
    -----
    The parent reads the options each time it arranges; changing them re-lays the parent out on
    the next measure.

    Examples
    --------
    >>> import svgwriter as svg
    >>> field = svg.rect(0, 0, 10, 10)
    >>> row = svg.HStack(svg.rect(0, 0, 20, 10), svg.layout.item(field, grow=1), width=100, gap=4)
    >>> field.bbox.width
    76.0
    >>> badge = svg.layout.item(svg.circle(0, 0, 4), pin=("center", "top_right"))
    >>> card = svg.Overlay(svg.rect(0, 0, 40, 20), badge)
    >>> card.bbox.width, badge.bbox.x
    (40.0, 36.0)
    """
    if grow < 0:
        raise ValueError(f"grow cannot be negative, got {grow}")
    if align is not None:
        spelled = align.replace("-", "_")
        if spelled not in ALIGNMENTS and spelled not in POINTS:
            raise ValueError(f"unknown align {align!r}; choose one of {', '.join(ALIGNMENTS)} "
                             f"or a point ({', '.join(POINTS)})")
        align = spelled
    if justify is not None:
        from ._stack import check_choice

        justify = check_choice(justify, ALIGNMENTS, "justify")
    pinned = None
    if pin is not None:
        pinned = (_point(pin), _point(pin)) if isinstance(pin, str) else (_point(pin[0]), _point(pin[1]))
    for low, high in ((min_width, max_width), (min_height, max_height)):
        if low is not None and high is not None and not isinstance(low, str) and not isinstance(high, str) \
                and resolve(low) > resolve(high):
            raise ValueError(f"a minimum ({low}) cannot exceed its maximum ({high})")
    for value in (width, height, min_width, max_width, min_height, max_height):
        if value is not None:
            resolve(value, reference=0.0)
    if not isinstance(offset, Sequence) or len(offset) != 2:
        raise ValueError(f"offset is an (x, y) pair, got {offset!r}")
    options = Item(grow, width, height, min_width, max_width, min_height, max_height, align, justify, pinned,
                   (offset[0], offset[1]))
    if options == NO_ITEM:
        child.__dict__.pop(ITEM, None)
    else:
        object.__setattr__(child, ITEM, options)
    bump()
    return child


def _item_state(child: Element) -> dict[str, Any] | None:
    """The item options of *child* that differ from the defaults, for saving with a layout component."""
    found = child.__dict__.get(ITEM)
    if found is None:
        return None
    return {name: getattr(found, name) for name in Item.__dataclass_fields__
            if getattr(found, name) != getattr(NO_ITEM, name)}


def _apply_item_state(child: Element, state: Any) -> None:
    if not isinstance(state, dict):
        raise TypeError("item options are a set of names")
    item(child, **state)


CHILD_STATES["item"] = (_item_state, _apply_item_state)


def options(child: Element) -> Item:
    """The :class:`Item` options of *child* (defaults when none were set).

    Parameters
    ----------
    child : Element
        A child of a layout group.

    Returns
    -------
    Item
        Its options.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._items import options
    >>> options(svg.layout.item(svg.rect(0, 0, 1, 1), grow=2)).grow, options(svg.rect(0, 0, 1, 1)).grow
    (2.0, 0.0)
    """
    found: Item = child.__dict__.get(ITEM, NO_ITEM)
    return found


def wraps(child: Element) -> bool:
    """Whether *child* gets narrower to fit (a text block, which wraps its lines).

    Parameters
    ----------
    child : Element
        A child of a layout group.

    Returns
    -------
    bool
        True for children that may shrink below their natural width.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._items import wraps
    >>> wraps(svg.TextBlock("a b")), wraps(svg.rect(0, 0, 1, 1))
    (True, False)
    """
    return bool(getattr(type(child), "wraps", False))


def limits(child: Element, axis: int, reference: float | None, scale: float) -> tuple[float, float]:
    """The smallest and largest size the layout may give *child* along *axis* (0 across, 1 down).

    The child's :func:`item` limits win; a layout group's own ``min_width`` and the like apply
    otherwise.

    Parameters
    ----------
    child : Element
        A child of a layout group.
    axis : int
        0 for the width, 1 for the height.
    reference : float or None
        The parent's inner size along *axis*, for percentages.
    scale : float
        User units per CSS pixel.

    Returns
    -------
    (float, float)
        The minimum (0 without one) and maximum (infinity without one).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._items import limits
    >>> limits(svg.layout.item(svg.rect(0, 0, 1, 1), max_width="50%"), 0, 40, 1.0)
    (0.0, 20.0)
    """
    found = options(child)
    own = (found.min_width, found.max_width) if axis == 0 else (found.min_height, found.max_height)
    frame_own = getattr(type(child), "arranges_children", False) and hasattr(child, "_limits")
    low, high = own
    if frame_own:
        mine = child._limits[axis]  # type: ignore[attr-defined]
        low = mine[0] if low is None else low
        high = mine[1] if high is None else high
    lowest = relative(low, scale, reference)
    highest = relative(high, scale, reference)
    return (0.0 if lowest is None else lowest, float("inf") if highest is None else max(highest, lowest or 0.0))


def clamp(value: float, bounds: tuple[float, float]) -> float:
    """*value* kept within ``(low, high)``.

    Parameters
    ----------
    value : float
        A size.
    bounds : (float, float)
        The minimum and maximum.

    Returns
    -------
    float
        The clamped size.

    Examples
    --------
    >>> from svgwriter.model.layout._items import clamp
    >>> clamp(5.0, (0.0, 3.0)), clamp(5.0, (8.0, float("inf")))
    (3.0, 8.0)
    """
    return min(max(value, bounds[0]), bounds[1])


def prepare(child: Element, reference: tuple[float | None, float | None]) -> None:
    """Tell a layout group child its parent's inner size (for percentages) and undo earlier stretches.

    Parameters
    ----------
    child : Element
        A child of a layout group.
    reference : (float or None, float or None)
        The parent's inner width and height, None where it sizes to its content.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._items import prepare
    >>> half = svg.VStack(svg.rect(0, 0, 4, 4), width="50%")
    >>> prepare(half, (80.0, None))
    >>> half.bbox.width
    40.0
    """
    if hasattr(child, "_reference"):
        child._reference = reference  # type: ignore[attr-defined]
    release(child)


def constrain(child: Element, box: BBox, reference: tuple[float | None, float | None], scale: float,
              measure: LayoutMeasure, fit: tuple[float | None, float | None] = (None, None)) -> BBox:
    """Apply *child*'s sizes and limits, and fit wrapping children into *fit*, returning its new box.

    Parameters
    ----------
    child : Element
        A child of a layout group, measured at *box*.
    box : BBox
        Its current box.
    reference : (float or None, float or None)
        The parent's inner width and height, for percentages.
    scale : float
        User units per CSS pixel.
    measure : {"visual", "geometry"}
        The box to measure again after resizing.
    fit : (float or None, float or None), optional
        Room a wrapping child (:func:`wraps`) narrows to when it is wider. Defaults to
        ``(None, None)``.

    Returns
    -------
    BBox
        The box after resizing (*box* when nothing changed).

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._items import constrain
    >>> r = svg.layout.item(svg.rect(0, 0, 10, 10), width="50%", max_height=4)
    >>> constrain(r, r.bbox, (60.0, 20.0), 1.0, "geometry")
    BBox(x=0.0, y=0.0, width=30.0, height=4.0)
    """
    found = options(child)
    if found is NO_ITEM and not hasattr(child, "_limits") and not wraps(child):
        return box
    if not resizable(child):
        return box
    sizes = (box.width, box.height)
    targets: list[float | None] = [None, None]
    final = list(sizes)
    for axis, fixed in enumerate((found.width, found.height)):
        target: float = sizes[axis]
        given = relative(fixed, scale, reference[axis])
        if given is not None:
            target = given
        room = fit[axis]
        if room is not None and wraps(child) and target > room + TOLERANCE:
            target = room
        target = clamp(target, limits(child, axis, reference[axis], scale))
        if abs(target - sizes[axis]) > TOLERANCE:
            targets[axis] = final[axis] = target
    if targets == [None, None]:
        return box
    resize(child, box, targets[0], targets[1])
    measured = _child_bbox(child, measure)
    if measured is None or not wraps(child):
        return BBox(box.x, box.y, final[0], final[1])
    return measured


def pin_point(child: Element) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """The fractions of the child's and the parent's boxes a pinned child joins, or None.

    Parameters
    ----------
    child : Element
        A child of a layout group.

    Returns
    -------
    ((float, float), (float, float)) or None
        The child's point and the parent's point, as fractions of width and height.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._items import pin_point
    >>> pin_point(svg.layout.item(svg.circle(0, 0, 2), pin=("center", "top_right")))
    ((0.5, 0.5), (1.0, 0.0))
    """
    pin = options(child).pin
    return None if pin is None else (POINTS[pin[0]], POINTS[pin[1]])
