"""
The built-in markers of diagrams: swept_arrow, harpoon, hollow_arrow, hollow_diamond, ring, cross and crow_foot
(loaded on the first lookup).

Hollow markers paint their inside in the page color (the theme role ``"background"``), so the line they sit on
does not show through, as in class and entity diagrams.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Literal

from ..._internal._roles import with_role
from ...model.elements import Circle, Marker, Path, Polygon, Rect
from ...model.elements.core import Element
from ..registry import marker
from ._constants import (
    BOX,
    CROW_FOOT_LENGTH,
    DIAGRAM_SIZE,
    FALLBACK_INK,
    INSIDE_ROLE,
    MARKER_SIZE,
    OUTLINE_SHARE,
    REF_DIGITS,
    ROLE,
    SWEEP_NOTCH,
)
from ._library import _line_end

if TYPE_CHECKING:
    from ...types import ColorLike, RoleLike

__all__ = ["cross", "crow_foot", "harpoon", "hollow_arrow", "hollow_diamond", "ring", "swept_arrow"]

MIDDLE = BOX / 2
Point = tuple[float, float]


def _ink(shape: Element, color: ColorLike | None, role: RoleLike | None, fallback: str = FALLBACK_INK) -> Element:
    if color is not None or role is None:
        shape.fill = color if color is not None else fallback
        return shape
    return with_role(shape, role, (), {"fill": fallback})


def _marker(shapes: Sequence[Element], size: float, tip: float, kwargs: dict[str, Any], *,
            width: float = BOX) -> Marker:
    kwargs.setdefault("orient", "auto-start-reverse")
    return Marker(*shapes, ref_x=round(tip, REF_DIGITS), ref_y=MIDDLE, marker_width=size * width / BOX,
                  marker_height=size, view_box=(0, 0, width, BOX), **kwargs)


def _line(size: float) -> float:
    """The width of the line a marker *size* stroke widths across sits on, in the drawing box."""
    return BOX / size if size > 0 else BOX


def _inset(points: Sequence[Point], distance: float) -> list[Point]:
    """The convex polygon *points* (clockwise on screen) with every edge moved *distance* inwards."""
    count = len(points)
    lines = []
    for index in range(count):
        (x1, y1), (x2, y2) = points[index], points[(index + 1) % count]
        length = math.hypot(x2 - x1, y2 - y1)
        nx, ny = -(y2 - y1) / length, (x2 - x1) / length
        lines.append((x1 + nx * distance, y1 + ny * distance, x2 - x1, y2 - y1))
    corners = []
    for index in range(count):
        ax, ay, adx, ady = lines[index - 1]
        bx, by, bdx, bdy = lines[index]
        cross = adx * bdy - ady * bdx
        t = ((bx - ax) * bdy - (by - ay) * bdx) / cross
        corners.append((round(ax + adx * t, REF_DIGITS), round(ay + ady * t, REF_DIGITS)))
    return corners


def _ring_path(outer: Sequence[Point], inner: Sequence[Point]) -> Path:
    def loop(points: Sequence[Point]) -> str:
        return "M" + " L".join(f"{x:g} {y:g}" for x, y in points) + " Z"

    return Path(d=f"{loop(outer)} {loop(inner)}", fill_rule="evenodd")


def _annulus(cx: float, outer: float, inner: float) -> Path:
    """A ring around ``(cx, MIDDLE)`` between the radii *outer* and *inner*, to fill."""

    def circle(r: float) -> str:
        return f"M{cx + r:g} {MIDDLE:g} A{r:g} {r:g} 0 1 0 {cx - r:g} {MIDDLE:g} A{r:g} {r:g} 0 1 0 {cx + r:g} {MIDDLE:g} Z"

    return Path(d=f"{circle(outer)} {circle(inner)}", fill_rule="evenodd")


def _hollow(outer: Sequence[Point], size: float, color: ColorLike | None, role: RoleLike | None,
            inside: ColorLike | None) -> list[Element]:
    inner = _inset(outer, _line(size) * OUTLINE_SHARE)
    shapes: list[Element] = []
    if inside != "none":
        shapes.append(_ink(Polygon(inner), inside, INSIDE_ROLE if inside is None else None, fallback="white"))
    shapes.append(_ink(_ring_path(outer, inner), color, role))
    return shapes


def _bar(start: Point, end: Point, width: float) -> Polygon:
    """A straight band *width* thick from *start* to *end*."""
    (x1, y1), (x2, y2) = start, end
    length = math.hypot(x2 - x1, y2 - y1)
    nx, ny = -(y2 - y1) / length * width / 2, (x2 - x1) / length * width / 2
    return Polygon([(round(x, REF_DIGITS), round(y, REF_DIGITS))
                    for x, y in ((x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny))])


@marker
def swept_arrow(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
                **kwargs: Any) -> Marker:
    """A filled arrowhead with a swept-back notch, sharper than :func:`arrow`.

    Parameters
    ----------
    size : float, optional
        Width and height in stroke widths. Defaults to 5.
    color : Color or str, optional
        Fill. Defaults to None, which takes the theme `role`.
    role : str, Role or None, optional
        Theme role when no `color` is given. Defaults to ``"arrow.head"`` (the palette's foreground); None
        draws black.
    **kwargs
        Forwarded to :class:`~svgwriter.Marker`.

    Returns
    -------
    Marker
        The marker; it covers the line's end and points backwards at a line's start.

    Examples
    --------
    >>> import svgwriter as svg
    >>> swept_arrow = svg.markers.swept_arrow()
    >>> len(swept_arrow[0].points)
    4
    """
    head = Polygon([(0, 0), (BOX, MIDDLE), (0, BOX), (BOX * SWEEP_NOTCH, MIDDLE)])
    return _marker([_ink(head, color, role)], size, _line_end(size), kwargs)


@marker
def harpoon(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
            **kwargs: Any) -> Marker:
    """A half arrowhead, one barb on the left of the line, as in reaction and signal diagrams.

    Parameters
    ----------
    size, color, role, **kwargs
        As for :func:`swept_arrow`.

    Returns
    -------
    Marker
        The harpoon marker.

    Examples
    --------
    >>> import svgwriter as svg
    >>> harpoon = svg.markers.harpoon()
    >>> harpoon[0].tag
    'polygon'
    """
    edge = MIDDLE + _line(size) / 2
    barb = Polygon([(0, 0), (BOX, edge), (0, edge)])
    return _marker([_ink(barb, color, role)], size, BOX - _line(size) / 2, kwargs)


@marker
def hollow_arrow(size: float = DIAGRAM_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
                 inside: ColorLike | None = None, **kwargs: Any) -> Marker:
    """An outlined triangle, its tip at the line's end, as for inheritance in class diagrams.

    Parameters
    ----------
    size : float, optional
        Width and height in stroke widths. Defaults to 8, to read well on the thin lines of diagrams.
    color, role
        As for :func:`swept_arrow`.
    inside : Color or str, optional
        Fill inside the outline, hiding the line there. Defaults to None, the theme role ``"background"``
        (the page color; white without a theme); ``"none"`` leaves it clear.
    **kwargs
        Forwarded to :class:`~svgwriter.Marker`.

    Returns
    -------
    Marker
        The hollow-arrow marker.

    Examples
    --------
    >>> import svgwriter as svg
    >>> hollow_arrow = svg.markers.hollow_arrow()
    >>> [shape.tag for shape in hollow_arrow]
    ['polygon', 'path']
    >>> hollow_arrow = svg.markers.hollow_arrow(inside="none")
    >>> len(hollow_arrow.children)
    1
    """
    outer = [(0, 0), (BOX, MIDDLE), (0, BOX)]
    return _marker(_hollow(outer, size, color, role, inside), size, _line_end(size), kwargs)


@marker
def hollow_diamond(size: float = DIAGRAM_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
                   inside: ColorLike | None = None, **kwargs: Any) -> Marker:
    """An outlined diamond, its far corner at the line's end, as for aggregation in class diagrams.

    Parameters
    ----------
    size, color, role, inside, **kwargs
        As for :func:`hollow_arrow`; `size` defaults to 8.

    Returns
    -------
    Marker
        The hollow-diamond marker; :func:`diamond` is the filled one, centered on the vertex.

    Examples
    --------
    >>> import svgwriter as svg
    >>> hollow_diamond = svg.markers.hollow_diamond()
    >>> hollow_diamond.get("refX")
    9.1161
    """
    outer = [(0, MIDDLE), (MIDDLE, 0), (BOX, MIDDLE), (MIDDLE, BOX)]
    return _marker(_hollow(outer, size, color, role, inside), size, BOX - _line(size) / 2 * math.sqrt(2), kwargs)


@marker
def ring(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
         inside: ColorLike | None = None, **kwargs: Any) -> Marker:
    """An outlined circle centered on the vertex.

    Parameters
    ----------
    size : float, optional
        Width and height in stroke widths. Defaults to 5.
    color, role, inside, **kwargs
        As for :func:`hollow_arrow`.

    Returns
    -------
    Marker
        The ring marker; :func:`dot` is the filled one.

    Examples
    --------
    >>> import svgwriter as svg
    >>> ring = svg.markers.ring()
    >>> [shape.tag for shape in ring]
    ['circle', 'path']
    """
    kwargs.setdefault("orient", "auto")
    outer, inner = MIDDLE, MIDDLE - _line(size) * OUTLINE_SHARE
    shapes: list[Element] = []
    if inside != "none":
        shapes.append(_ink(Circle(MIDDLE, MIDDLE, inner), inside, INSIDE_ROLE if inside is None else None,
                           fallback="white"))
    band = _annulus(MIDDLE, outer, inner)
    shapes.append(_ink(band, color, role))
    return _marker(shapes, size, MIDDLE, kwargs)


@marker
def cross(size: float = MARKER_SIZE, *, color: ColorLike | None = None, role: RoleLike | None = ROLE,
          **kwargs: Any) -> Marker:
    """An X centered on the vertex: a lost message, a removed point, a closed end.

    Parameters
    ----------
    size, color, role, **kwargs
        As for :func:`swept_arrow`.

    Returns
    -------
    Marker
        The cross marker.

    Examples
    --------
    >>> import svgwriter as svg
    >>> cross = svg.markers.cross()
    >>> len(cross.children)
    2
    """
    kwargs.setdefault("orient", "auto")
    width = _line(size) * OUTLINE_SHARE
    bars = [_bar((0, 0), (BOX, BOX), width), _bar((0, BOX), (BOX, 0), width)]
    return _marker([_ink(bar, color, role) for bar in bars], size, MIDDLE, kwargs)


@marker
def crow_foot(size: float = DIAGRAM_SIZE, *, minimum: Literal[0, 1] | None = None, color: ColorLike | None = None,
              role: RoleLike | None = ROLE, inside: ColorLike | None = None, **kwargs: Any) -> Marker:
    """Three prongs spreading to the line's end, "many" in entity-relationship diagrams.

    Parameters
    ----------
    size : float, optional
        Height in stroke widths; the marker is 1.6 times as long. Defaults to 8.
    minimum : {0, 1}, optional
        The fewest allowed, drawn before the prongs: 0 adds a ring ("zero or many"), 1 a bar ("one or many").
        Defaults to None, the prongs alone.
    color, role
        As for :func:`swept_arrow`.
    inside : Color or str, optional
        Fill inside the ring of ``minimum=0``, as for :func:`hollow_arrow`.
    **kwargs
        Forwarded to :class:`~svgwriter.Marker`.

    Returns
    -------
    Marker
        The crow's-foot marker, its wide end at the line's end.

    Raises
    ------
    ValueError
        If *minimum* is not None, 0 or 1.

    Examples
    --------
    >>> import svgwriter as svg
    >>> many, one_or_many = svg.markers.crow_foot(), svg.markers.crow_foot(minimum=1)
    >>> len(many.children), len(one_or_many.children)
    (3, 4)
    """
    if minimum not in (None, 0, 1):
        raise ValueError(f"minimum is None, 0 or 1, got {minimum!r}")
    length = CROW_FOOT_LENGTH
    width = _line(size) * OUTLINE_SHARE
    start = (length / 2, MIDDLE)
    shapes: list[Element] = [_ink(_bar(start, (length, y), width), color, role) for y in (width / 2, MIDDLE,
                                                                                           BOX - width / 2)]
    mark = length / 4
    if minimum == 1:
        shapes.append(_ink(Rect(mark - width / 2, 0, width, BOX), color, role))
    elif minimum == 0:
        radius = MIDDLE / 2
        if inside != "none":
            shapes.append(_ink(Circle(mark, MIDDLE, radius - width / 2), inside,
                               INSIDE_ROLE if inside is None else None, fallback="white"))
        band = _annulus(mark, radius + width / 2, radius - width / 2)
        shapes.append(_ink(band, color, role))
    return _marker(shapes, size, length, kwargs, width=length)
