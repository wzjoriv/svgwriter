"""
The built-in markers: arrow, open_arrow, dot, bar, diamond and square.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ..._internal._roles import with_role
from ...model.elements import Circle, Marker, Polygon, Rect
from ...model.elements.core import Element
from ..registry import marker
from ._constants import BAR_WIDTH, BOX, CHEVRON_WIDTH, FALLBACK_INK, MARKER_SIZE, REF_DIGITS, ROLE

if TYPE_CHECKING:
    from ...types import ColorLike, RoleLike

__all__ = ["arrow", "bar", "diamond", "dot", "open_arrow", "square"]

MIDDLE = BOX / 2


def _marker(shape: Element, size: float, color: ColorLike | None, role: RoleLike | None, tip: float,
            kwargs: dict[str, Any]) -> Marker:
    """A marker drawing *shape* (in a ``BOX`` square) *size* stroke widths wide, anchored at ``(tip, middle)``."""
    if color is not None or role is None:
        shape.fill = color if color is not None else FALLBACK_INK
    else:
        with_role(shape, role, (), {"fill": FALLBACK_INK})
    kwargs.setdefault("orient", "auto")
    return Marker(shape, ref_x=tip, ref_y=MIDDLE, marker_width=size, marker_height=size, view_box=(0, 0, BOX, BOX),
                  **kwargs)


def _line_end(size: float) -> float:
    """Where a head pointing right meets the line's end: far enough back from its tip to cover that end.

    The head narrows to nothing at the tip, so a line ending there pokes out beside it. The line is
    ``BOX / size`` wide in the drawing box (the marker is *size* stroke widths across); its end, butt or
    round, is covered where a circle that wide fits between the head's two edges. The tip then reaches
    about one stroke width (1.12) past the line's end.
    """
    if size <= 0:
        return BOX
    half_stroke = BOX / size / 2
    return round(max(0.0, BOX - half_stroke * math.hypot(BOX, MIDDLE) / MIDDLE), REF_DIGITS)


@marker
def arrow(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
          **kwargs: Any) -> Marker:
    """A filled triangular arrowhead pointing past the line's end.

    The head covers the end of the line (butt or round), so a thick line does not show beside its
    narrowing tip: the tip reaches about one stroke width past the line's end. At the start of a line
    (``marker_start``) the head points backwards, away from the line (``orient="auto-start-reverse"``).

    Every marker is sized in stroke widths, so a thicker line gets a proportionally larger head, and
    turns with the line (``orient="auto"``).

    Parameters
    ----------
    size : float, optional
        Width and height in stroke widths. Defaults to 5.
    color : Color or str, optional
        Fill. Defaults to None, which takes the theme `role`. A marker given by name
        (``marker_end="arrow"``) takes the plain stroke color of the shape it is placed on instead.
    role : str, Role or None, optional
        Theme role when no `color` is given. Defaults to ``"arrow.head"`` (the palette's foreground); None
        draws black.
    **kwargs
        Forwarded to :class:`~svgwriter.Marker`.

    Returns
    -------
    Marker
        The marker; ``marker_end=svg.markers.arrow()`` puts it into ``<defs>``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> head = svg.markers.arrow(color="red")
    >>> head.get("orient"), head.get("refX"), head[0].get("fill")
    ('auto-start-reverse', 7.7639, 'red')
    """
    kwargs.setdefault("orient", "auto-start-reverse")
    return _marker(Polygon([(0, 0), (BOX, MIDDLE), (0, BOX)]), size, color, role, _line_end(size), kwargs)


@marker
def open_arrow(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
               **kwargs: Any) -> Marker:
    """An open chevron arrowhead (``>``) pointing past the line's end, which it covers as :func:`arrow` does.

    Parameters
    ----------
    size, color, role, **kwargs
        As for :func:`arrow`.

    Returns
    -------
    Marker
        The open-arrow marker.

    Examples
    --------
    >>> import svgwriter as svg
    >>> open_arrow = svg.markers.open_arrow()
    >>> len(open_arrow[0].points)
    6
    """
    chevron = Polygon([(0, 0), (BOX, MIDDLE), (0, BOX), (0, BOX - CHEVRON_WIDTH),
                       (BOX - 2 * CHEVRON_WIDTH, MIDDLE), (0, CHEVRON_WIDTH)])
    kwargs.setdefault("orient", "auto-start-reverse")
    return _marker(chevron, size, color, role, _line_end(size), kwargs)


@marker
def dot(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
        **kwargs: Any) -> Marker:
    """A filled circle centered on the vertex.

    Parameters
    ----------
    size, color, role, **kwargs
        As for :func:`arrow`.

    Returns
    -------
    Marker
        The dot marker.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dot = svg.markers.dot(3)
    >>> dot[0].tag
    'circle'
    """
    return _marker(Circle(MIDDLE, MIDDLE, MIDDLE), size, color, role, MIDDLE, kwargs)


@marker
def bar(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
        **kwargs: Any) -> Marker:
    """A short bar across the line at the vertex, as on a dimension line.

    Parameters
    ----------
    size, color, role, **kwargs
        As for :func:`arrow`.

    Returns
    -------
    Marker
        The bar marker.

    Examples
    --------
    >>> import svgwriter as svg
    >>> bar = svg.markers.bar()
    >>> bar[0].get("height")
    10.0
    """
    return _marker(Rect(MIDDLE - BAR_WIDTH / 2, 0, BAR_WIDTH, BOX), size, color, role, MIDDLE, kwargs)


@marker
def diamond(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
            **kwargs: Any) -> Marker:
    """A filled diamond centered on the vertex.

    Parameters
    ----------
    size, color, role, **kwargs
        As for :func:`arrow`.

    Returns
    -------
    Marker
        The diamond marker.

    Examples
    --------
    >>> import svgwriter as svg
    >>> diamond = svg.markers.diamond()
    >>> len(diamond[0].points)
    4
    """
    return _marker(Polygon([(MIDDLE, 0), (BOX, MIDDLE), (MIDDLE, BOX), (0, MIDDLE)]), size, color, role, MIDDLE,
                   kwargs)


@marker
def square(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
           **kwargs: Any) -> Marker:
    """A filled square centered on the vertex.

    Parameters
    ----------
    size, color, role, **kwargs
        As for :func:`arrow`.

    Returns
    -------
    Marker
        The square marker.

    Examples
    --------
    >>> import svgwriter as svg
    >>> square = svg.markers.square()
    >>> square[0].tag
    'rect'
    """
    return _marker(Rect(0, 0, BOX, BOX), size, color, role, MIDDLE, kwargs)
