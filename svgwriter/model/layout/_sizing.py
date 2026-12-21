"""
How layouts size a child: wrapping, the child layout's own limits, percentages and clamping.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..elements.core import Element
from ..pathdata.data import BBox
from ._constants import TOLERANCE
from ._lengths import relative
from ._measure import _child_bbox, release, resizable, resize

if TYPE_CHECKING:
    from ...types import SizingMode

__all__ = ["clamp", "constrain", "explicit", "limits", "prepare", "wraps"]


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
    >>> from svgwriter.model.layout._sizing import wraps
    >>> wraps(svg.TextBlock("a b")), wraps(svg.rect(0, 0, 1, 1))
    (True, False)
    """
    return bool(getattr(type(child), "wraps", False))


def explicit(child: Element, axis: int) -> bool:
    """Whether *child* was given an explicit size along *axis* (0 the width, 1 the height), which stacks keep.

    Parameters
    ----------
    child : Element
        A child of a layout group.
    axis : int
        0 for the width, 1 for the height.

    Returns
    -------
    bool
        True for a layout or text block with a ``width`` or ``height``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._sizing import explicit
    >>> explicit(svg.TextBlock("a b", width=40), 0), explicit(svg.TextBlock("a b"), 0)
    (True, False)
    """
    return getattr(child, ("_width", "_height")[axis], None) is not None


def limits(child: Element, axis: int, reference: float | None, scale: float) -> tuple[float, float]:
    """The smallest and largest size the layout may give *child* along *axis* (0 across, 1 down).

    A child layout's own ``min_width``, ``max_width``, ``min_height`` and ``max_height`` set them; other
    children have none.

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
    >>> from svgwriter.model.layout._sizing import limits
    >>> limits(svg.VStack(svg.rect(0, 0, 1, 1), max_width="50%"), 0, 40, 1.0)
    (0.0, 20.0)
    """
    own = getattr(child, "_limits", None)
    if own is None or not getattr(type(child), "_arranges_children", False):
        return 0.0, float("inf")
    low, high = own[axis]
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
    >>> from svgwriter.model.layout._sizing import clamp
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
    >>> from svgwriter.model.layout._sizing import prepare
    >>> half = svg.VStack(svg.rect(0, 0, 4, 4), width="50%")
    >>> prepare(half, (80.0, None))
    >>> half.bbox.width
    40.0
    """
    if hasattr(child, "_reference"):
        child._reference = reference  # type: ignore[attr-defined]
    release(child)


def constrain(child: Element, box: BBox, reference: tuple[float | None, float | None], scale: float,
              measure: SizingMode, fit: tuple[float | None, float | None] = (None, None)) -> BBox:
    """Apply a child layout's limits, and fit wrapping children into *fit*, returning the child's new box.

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
    >>> from svgwriter.model.layout._sizing import constrain
    >>> block = svg.TextBlock("a few words to wrap")
    >>> constrain(block, block.bbox, (None, None), 1.0, "geometry", (40.0, None)).width <= 40
    True
    """
    if not hasattr(child, "_limits") and not wraps(child):
        return box
    if not resizable(child):
        return box
    own = getattr(child, "_size", None) if hasattr(child, "_limits") else None
    sizes = (box.width, box.height) if own is None else (own[0], own[1])
    targets: list[float | None] = [None, None]
    final = list(sizes)
    for axis in (0, 1):
        target: float = sizes[axis]
        room = fit[axis]
        if room is not None and wraps(child) and not explicit(child, axis) and target > room + TOLERANCE:
            target = room
        target = clamp(target, limits(child, axis, reference[axis], scale))
        if abs(target - sizes[axis]) > TOLERANCE:
            targets[axis] = final[axis] = target
    if targets == [None, None]:
        return box
    if own is not None:
        child._stretch = (targets[0], targets[1])  # type: ignore[attr-defined]
    else:
        resize(child, box, targets[0], targets[1])
    measured = _child_bbox(child, measure)
    if measured is None or not wraps(child):
        return BBox(box.x, box.y, final[0], final[1])
    return measured
