"""
Box outlines with a radius per corner, and borders with a width per side, as path data.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from ..._internal._messages import count
from ..._internal._numbers import format_number
from ._lengths import Edges, edges, resolve

if TYPE_CHECKING:
    from ...types import LayoutLength, PaddingLike, RadiusLike

__all__ = ["border_outline", "box_outline", "corner_radii", "is_per_corner", "is_per_side", "radii"]

Corner = tuple[float, float]
"""The horizontal and vertical radius of one corner."""


def corner_radii(value: RadiusLike) -> tuple[LayoutLength, LayoutLength, LayoutLength, LayoutLength]:
    """Check a box radius: one length, or four (top left, top right, bottom right, bottom left).

    Parameters
    ----------
    value : length or sequence of four lengths
        The radius.

    Returns
    -------
    tuple of four lengths
        The corner radii as given.

    Raises
    ------
    ValueError
        If a sequence holds other than four lengths.

    Examples
    --------
    >>> from vecscript.model.layout._corners import corner_radii
    >>> corner_radii(3), corner_radii([8, 8, 0, 0])
    ((3, 3, 3, 3), (8, 8, 0, 0))
    """
    if isinstance(value, str) or not isinstance(value, Sequence):
        resolve(value)
        return value, value, value, value
    if len(value) != 4:
        raise ValueError("radius is one length or four (top left, top right, bottom right, bottom left), "
                         f"not {count(len(value), 'value')}")
    for part in value:
        resolve(part)
    return value[0], value[1], value[2], value[3]


def radii(value: RadiusLike | None, scale: float = 1.0) -> tuple[float, float, float, float]:
    """The four corner radii of a box radius in user units (all zero for None).

    Examples
    --------
    >>> from vecscript.model.layout._corners import radii
    >>> radii((4, 4, 0, 0))
    (4.0, 4.0, 0.0, 0.0)
    """
    if value is None:
        return 0.0, 0.0, 0.0, 0.0
    a, b, c, d = (max(resolve(part, scale), 0.0) for part in corner_radii(value))
    return a, b, c, d


def is_per_corner(value: RadiusLike | None) -> bool:
    """Whether a box radius differs between corners, so the box is a path rather than a rect.

    Examples
    --------
    >>> from vecscript.model.layout._corners import is_per_corner
    >>> is_per_corner(4), is_per_corner((4, 4, 4, 4)), is_per_corner((4, 4, 0, 0))
    (False, False, True)
    """
    return value is not None and len(set(radii(value))) > 1


def is_per_side(value: PaddingLike | None) -> bool:
    """Whether a box stroke width differs between sides, so the outline is a filled border path.

    Examples
    --------
    >>> from vecscript.model.layout._corners import is_per_side
    >>> is_per_side(2), is_per_side((2, 2)), is_per_side((0, 0, 2, 0))
    (False, False, True)
    """
    if value is None or isinstance(value, str) or not isinstance(value, Sequence):
        return False
    sides = edges(value)
    return len({sides.top, sides.right, sides.bottom, sides.left}) > 1


def _fitted(corners: list[Corner], width: float, height: float) -> list[Corner]:
    """Shrink every radius by one factor where adjacent ones overlap along a side."""
    tl, tr, br, bl = corners
    factor = 1.0
    for side, total in ((width, tl[0] + tr[0]), (width, bl[0] + br[0]), (height, tl[1] + bl[1]),
                        (height, tr[1] + br[1])):
        if total > side > 0 and side / total < factor:
            factor = side / total
    return [(rx * factor, ry * factor) for rx, ry in corners]


def _outline(x: float, y: float, width: float, height: float, corners: list[Corner], clockwise: bool = True) -> str:
    if width <= 0 or height <= 0:
        return ""
    (tlx, tly), (trx, try_), (brx, bry), (blx, bly) = _fitted(corners, width, height)
    n = format_number
    right, bottom = x + width, y + height

    sweep = 1 if clockwise else 0

    def arc(rx: float, ry: float, ex: float, ey: float) -> str:
        if rx > 0 and ry > 0:
            return f"A{n(rx)} {n(ry)} 0 0 {sweep} {n(ex)} {n(ey)}"
        return f"L{n(ex)} {n(ey)}" if rx > 0 or ry > 0 else ""

    if not clockwise:
        return "".join((
            f"M{n(x + tlx)} {n(y)}", arc(tlx, tly, x, y + tly), f"V{n(bottom - bly)}",
            arc(blx, bly, x + blx, bottom), f"H{n(right - brx)}", arc(brx, bry, right, bottom - bry),
            f"V{n(y + try_)}", arc(trx, try_, right - trx, y), "Z"))
    return "".join((
        f"M{n(x + tlx)} {n(y)}H{n(right - trx)}", arc(trx, try_, right, y + try_),
        f"V{n(bottom - bry)}", arc(brx, bry, right - brx, bottom),
        f"H{n(x + blx)}", arc(blx, bly, x, bottom - bly),
        f"V{n(y + tly)}", arc(tlx, tly, x + tlx, y), "Z"))


def box_outline(width: float, height: float, corners: Sequence[float]) -> str:
    """Path data of the box ``(0, 0, width, height)`` with a radius per corner.

    Parameters
    ----------
    width, height : float
        The box size.
    corners : sequence of four floats
        Radii of the top-left, top-right, bottom-right and bottom-left corners; radii too large
        for a side all shrink by the same factor, as in CSS.

    Returns
    -------
    str
        The closed outline, clockwise.

    Examples
    --------
    >>> from vecscript.model.layout._corners import box_outline
    >>> box_outline(10, 6, (2, 0, 0, 0))
    'M2 0H10V6H0V2A2 2 0 0 1 2 0Z'
    """
    return _outline(0.0, 0.0, width, height, [(r, r) for r in corners])


def border_outline(width: float, height: float, corners: Sequence[float], sides: Edges) -> str:
    """Path data of a box's border with a width per side, centered on the box edge like a stroke.

    The border is the ring between the box grown and shrunk by half of each side's width, the
    inner outline running the other way so either fill rule leaves the hole; filled with the stroke
    paint, it draws what a stroke of that width
    would on each side. Corners join the widths of their two sides, as CSS borders do.

    Parameters
    ----------
    width, height : float
        The box size.
    corners : sequence of four floats
        The box's corner radii (top left, top right, bottom right, bottom left).
    sides : Edges
        The width of each side.

    Returns
    -------
    str
        The outer outline followed by the inner one.

    Examples
    --------
    >>> from vecscript.model.layout._corners import border_outline
    >>> from vecscript.model.layout._lengths import Edges
    >>> border_outline(10, 10, (0, 0, 0, 0), Edges(2, 0, 0, 0))
    'M0 -1H10V10H0V-1ZM0 1V10H10V1Z'
    """
    t, r, b, left = sides.top / 2, sides.right / 2, sides.bottom / 2, sides.left / 2
    tl, tr, br, bl = corners
    grow = [(tl + left, tl + t), (tr + r, tr + t), (br + r, br + b), (bl + left, bl + b)]
    outer = [(gx, gy) if radius > 0 else (0.0, 0.0) for (gx, gy), radius in zip(grow, corners, strict=True)]
    inner = [(max(tl - left, 0.0), max(tl - t, 0.0)), (max(tr - r, 0.0), max(tr - t, 0.0)),
             (max(br - r, 0.0), max(br - b, 0.0)), (max(bl - left, 0.0), max(bl - b, 0.0))]
    return (_outline(-left, -t, width + left + r, height + t + b, outer)
            + _outline(left, t, width - left - r, height - t - b, inner, clockwise=False))
