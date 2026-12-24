"""
Pinned children: kept out of a layout's flow and placed on a point of its box after it arranges.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from ..._internal._component import CHILD_STATES
from ..._internal._messages import suggest
from .._box_points import BOX_POINTS
from .._box_points import point_name as box_point_name
from ..elements.core import Element
from ._constants import POINTS
from ._lengths import resolve

if TYPE_CHECKING:
    from ...types import LayoutLength

__all__ = ["PIN", "pin_of", "pin_points", "set_pin"]

_SAME_POINT = {name: next(short for short, at in POINTS.items() if at == fractions)
               for name, fractions in BOX_POINTS.items() if name not in POINTS}
"""Box point names spelled another way in :data:`POINTS` (``"top_center"`` is ``"top"``)."""

PIN = "_layout_pin"
"""The instance field holding a pinned child's points and offset: ``(child point, layout point, offset)``."""


def point_name(value: str) -> str:
    """*value* as a point name (``"top_right"``, or ``"top-right"`` alike), else a ValueError naming them.

    Every name :meth:`BBox.point <svgwriter.BBox.point>` reads works: ``"top_center"`` is ``"top"`` and
    ``"centre"`` is ``"center"``.

    Parameters
    ----------
    value : str
        A point of a box.

    Returns
    -------
    str
        The name with underscores.

    Raises
    ------
    ValueError
        For an unknown point.

    Examples
    --------
    >>> from svgwriter.model.layout._pins import point_name
    >>> point_name("top-right"), point_name("center_left"), point_name("bottom-middle")
    ('top_right', 'left', 'bottom')
    """
    spelled = box_point_name(value.replace("-", "_")) if isinstance(value, str) else value
    spelled = _SAME_POINT.get(spelled, spelled)
    if spelled not in POINTS:
        hint = suggest(spelled, POINTS, n=1) if isinstance(spelled, str) else ""
        raise ValueError(f"unknown point {value!r}{hint or '; choose one of ' + ', '.join(map(repr, POINTS))}")
    return spelled


def set_pin(child: Element, point: str | Sequence[str] | None, offset: Sequence[LayoutLength] = (0, 0)) -> None:
    """Pin *child* at *point* (one name for both boxes, or a ``(child point, layout point)`` pair), or unpin it.

    Parameters
    ----------
    child : Element
        The child.
    point : str or (str, str) or None
        The point, the pair, or None to unpin.
    offset : (length, length), optional
        Shift right and down. Defaults to ``(0, 0)``.

    Raises
    ------
    ValueError
        For an unknown point, a pair of the wrong size or an offset that is not two lengths.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._pins import pin_of, set_pin
    >>> dot = svg.circle(0, 0, 2)
    >>> set_pin(dot, ("center", "top_right"), (2, 0))
    >>> pin_of(dot)
    ('center', 'top_right', (2, 0))
    """
    if point is None:
        child.__dict__.pop(PIN, None)
        return
    if isinstance(point, str):
        points = (point_name(point), point_name(point))
    elif len(point) == 2:
        points = (point_name(point[0]), point_name(point[1]))
    else:
        raise ValueError(f"a pin is a point name or a (child point, layout point) pair, got {point!r}")
    if isinstance(offset, str) or len(offset) != 2:
        raise ValueError(f"offset is an (x, y) pair, got {offset!r}")
    for value in offset:
        resolve(value, reference=0.0)
    object.__setattr__(child, PIN, (*points, (offset[0], offset[1])))


def pin_of(child: Element) -> tuple[str, str, tuple[LayoutLength, LayoutLength]] | None:
    """The pin of *child*: its point, the layout's point and the offset, or None.

    Parameters
    ----------
    child : Element
        A child of a layout.

    Returns
    -------
    (str, str, (length, length)) or None
        The pin.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._pins import pin_of
    >>> pin_of(svg.circle(0, 0, 2)) is None
    True
    """
    found: tuple[str, str, tuple[LayoutLength, LayoutLength]] | None = child.__dict__.get(PIN)
    return found


def pin_points(child: Element) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """The fractions of the child's and the layout's boxes a pinned child joins, or None.

    Parameters
    ----------
    child : Element
        A child of a layout.

    Returns
    -------
    ((float, float), (float, float)) or None
        The child's point and the layout's point, as fractions of width and height.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._pins import pin_points, set_pin
    >>> dot = svg.circle(0, 0, 2)
    >>> set_pin(dot, ("center", "top_right"))
    >>> pin_points(dot)
    ((0.5, 0.5), (1.0, 0.0))
    """
    found = child.__dict__.get(PIN)
    return None if found is None else (POINTS[found[0]], POINTS[found[1]])


def _state(child: Element) -> Any:
    found = pin_of(child)
    return None if found is None else [found[0], found[1], found[2]]


def _apply(child: Element, state: Any) -> None:
    if not isinstance(state, list) or len(state) != 3:
        raise TypeError("a saved pin is [child point, layout point, offset]")
    set_pin(child, (state[0], state[1]), state[2])


CHILD_STATES["pin"] = (_state, _apply)
