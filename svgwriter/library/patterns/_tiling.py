"""
Tilings and woven patterns: bricks, herringbone, honeycomb, triangles, scales, argyle, plaid and crosses (loaded on
the first lookup).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from typing import TYPE_CHECKING, Any

from ...model.elements import Pattern, Polygon, Rect
from ...model.elements.core import Element
from ..registry import pattern
from ._constants import (
    BRICK_HEIGHT,
    BRICK_WIDTH,
    DEFAULT_GAP,
    LINE_WIDTH,
    PLAID_BANDS,
    ROLE,
    SHADE_OPACITY,
    TILE_GAP,
)
from ._tile import ink, tile

if TYPE_CHECKING:
    from ...types import ColorLike, RoleLike

__all__ = ["argyle", "bricks", "crosses", "herringbone", "honeycomb", "plaid", "scales", "triangles"]

Point = tuple[float, float]
DIGITS = 4


def _rounded(points: Iterable[Point]) -> list[Point]:
    return [(round(x, DIGITS) + 0.0, round(y, DIGITS) + 0.0) for x, y in points]


def _shrunk(points: list[Point], distance: float) -> list[Point]:
    """A regular polygon *points* with every edge moved *distance* towards its center."""
    cx = sum(x for x, _ in points) / len(points)
    cy = sum(y for _, y in points) / len(points)
    (x1, y1), (x2, y2) = points[0], points[1]
    inradius = abs((x2 - x1) * (cy - y1) - (y2 - y1) * (cx - x1)) / math.hypot(x2 - x1, y2 - y1)
    share = max(inradius - distance, 0.0) / inradius
    return [(cx + (x - cx) * share, cy + (y - cy) * share) for x, y in points]


def _touches(points: Iterable[Point], width: float, height: float) -> bool:
    xs, ys = zip(*points, strict=True)
    return min(xs) < width and max(xs) > 0 and min(ys) < height and max(ys) > 0


def _rect(x: float, y: float, width: float, height: float, gap: float) -> list[Point]:
    half = gap / 2
    return [(x + half, y + half), (x + width - half, y + half), (x + width - half, y + height - half),
            (x + half, y + height - half)]


def _pieces(polygons: Iterable[list[Point]], width: float, height: float, color: ColorLike | None, role: RoleLike | None,
            opacity: float | None = None) -> Iterator[Element]:
    for points in polygons:
        if _touches(points, width, height):
            piece = ink(Polygon(_rounded(points)), color, role)
            if opacity is not None:
                piece.fill_opacity = opacity
            yield piece


@pattern
def bricks(*, width: float = BRICK_WIDTH, height: float = BRICK_HEIGHT, gap: float = TILE_GAP, angle: float = 0.0,
           color: ColorLike | None = None, role: RoleLike | None = ROLE, background: ColorLike | None = None,
           **kwargs: Any) -> Pattern:
    """A brick wall: rows of *width* by *height* bricks, every other row shifted by half a brick.

    Parameters
    ----------
    width, height : float, optional
        Size of a brick, mortar included. Default to 16 and 8.
    gap : float, optional
        Width of the mortar between bricks, showing `background`. Defaults to 1.
    angle : float, optional
        Rotation in degrees. Defaults to 0.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The brick paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> wall = svg.patterns.bricks(width=20, height=6)
    >>> wall.get("width"), wall.get("height"), len(wall.children)
    (20, 12, 3)
    """
    rows = [_rect(0, 0, width, height, gap), _rect(-width / 2, height, width, height, gap),
            _rect(width / 2, height, width, height, gap)]
    return tile(width, 2 * height, _pieces(rows, width, 2 * height, color, role), angle=angle, background=background,
                **kwargs)


@pattern
def herringbone(*, size: float = DEFAULT_GAP, gap: float = TILE_GAP, angle: float = 45.0, color: ColorLike | None = None,
                role: RoleLike | None = ROLE, background: ColorLike | None = None, **kwargs: Any) -> Pattern:
    """Herringbone parquet: blocks twice as long as wide, laid at right angles in a zigzag.

    Parameters
    ----------
    size : float, optional
        Width of a block; blocks are twice as long. Defaults to 6.
    gap : float, optional
        Space between blocks, showing `background`. Defaults to 1.
    angle : float, optional
        Rotation in degrees; 45 makes the zigzag run up and down. Defaults to 45.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The herringbone paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> floor = svg.patterns.herringbone(size=5)
    >>> floor.get("width"), floor.get("patternTransform")
    (20, 'rotate(45)')
    """
    period = 4 * size
    blocks = []
    for strand in range(-3, 4):
        for step in range(-6, 7):
            x, y = step * size + 2 * strand * size, step * size - 2 * strand * size
            blocks.append(_rect(x, y, 2 * size, size, gap))
            blocks.append(_rect(x, y + size, size, 2 * size, gap))
    return tile(period, period, _pieces(blocks, period, period, color, role), angle=angle, background=background,
                **kwargs)


@pattern
def honeycomb(*, size: float = DEFAULT_GAP, gap: float = TILE_GAP, angle: float = 0.0, color: ColorLike | None = None,
              role: RoleLike | None = ROLE, background: ColorLike | None = None, **kwargs: Any) -> Pattern:
    """A honeycomb of hexagons with *size* sides, *gap* apart.

    Parameters
    ----------
    size : float, optional
        Side of a hexagon, which is also the distance from its center to a corner. Defaults to 6.
    gap : float, optional
        Space between hexagons, showing `background`. Defaults to 1.
    angle : float, optional
        Rotation in degrees; 90 stands the hexagons on a corner. Defaults to 0.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The honeycomb paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> comb = svg.patterns.honeycomb(size=4)
    >>> comb.get("width"), round(comb.get("height"), 3)
    (12, 6.928)
    """
    width, height = 3 * size, math.sqrt(3) * size
    centers = [(0, 0), (width, 0), (0, height), (width, height), (width / 2, height / 2)]
    cells = [_shrunk([(cx + size * math.cos(math.pi / 3 * k), cy + size * math.sin(math.pi / 3 * k)) for k in range(6)],
                     gap / 2) for cx, cy in centers]
    return tile(width, height, _pieces(cells, width, height, color, role), angle=angle, background=background,
                **kwargs)


@pattern
def triangles(*, size: float = 2 * DEFAULT_GAP, gap: float = TILE_GAP, angle: float = 0.0,
              color: ColorLike | None = None, role: RoleLike | None = ROLE, background: ColorLike | None = None,
              **kwargs: Any) -> Pattern:
    """Equilateral triangles in two tones: the upward ones solid, the downward ones lighter.

    Parameters
    ----------
    size : float, optional
        Side of a triangle. Defaults to 12.
    gap : float, optional
        Space between triangles, showing `background`. Defaults to 1.
    angle : float, optional
        Rotation in degrees. Defaults to 0.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The triangle paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> grid = svg.patterns.triangles(size=10)
    >>> grid.get("width"), round(grid.get("height"), 3)
    (10, 17.321)
    """
    row = math.sqrt(3) / 2 * size
    up, down = [], []
    for line in range(2):
        shift = size / 2 * line
        top, bottom = line * row, (line + 1) * row
        for k in range(-1, 2):
            x = k * size + shift
            up.append(_shrunk([(x, bottom), (x + size / 2, top), (x + size, bottom)], gap / 2))
            down.append(_shrunk([(x + size / 2, top), (x + 3 * size / 2, top), (x + size, bottom)], gap / 2))
    shapes = [*_pieces(up, size, 2 * row, color, role), *_pieces(down, size, 2 * row, color, role, SHADE_OPACITY)]
    return tile(size, 2 * row, shapes, angle=angle, background=background, **kwargs)


@pattern
def scales(*, size: float = 2 * DEFAULT_GAP, stroke_width: float = 1.5 * LINE_WIDTH, angle: float = 0.0,
           color: ColorLike | None = None, role: RoleLike | None = ROLE, background: ColorLike | None = None,
           **kwargs: Any) -> Pattern:
    """Fish scales: rows of overlapping arcs, each row shifted by half a scale.

    Parameters
    ----------
    size : float, optional
        Width of a scale. Defaults to 12.
    stroke_width : float, optional
        Thickness of the arcs. Defaults to 1.5.
    angle : float, optional
        Rotation in degrees. Defaults to 0.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The scale paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> scales = svg.patterns.scales(size=10)
    >>> scales.get("height")
    5.0
    """
    radius = size / 2
    samples = 16
    arcs = []
    for cx, cy in ((radius, 0), (0, radius), (size, radius), (radius, size)):
        outer = [(cx + (radius + stroke_width / 2) * math.cos(math.pi * k / samples),
                  cy + (radius + stroke_width / 2) * math.sin(math.pi * k / samples)) for k in range(samples + 1)]
        inner = [(cx + (radius - stroke_width / 2) * math.cos(math.pi * k / samples),
                  cy + (radius - stroke_width / 2) * math.sin(math.pi * k / samples)) for k in range(samples, -1, -1)]
        arcs.append(outer + inner)
    return tile(size, radius, _pieces(arcs, size, radius, color, role), angle=angle, background=background, **kwargs)


@pattern
def argyle(*, width: float = 2 * DEFAULT_GAP, height: float = 3 * DEFAULT_GAP, stroke_width: float = 0.5 * LINE_WIDTH,
           angle: float = 0.0, color: ColorLike | None = None, role: RoleLike | None = ROLE,
           background: ColorLike | None = None, **kwargs: Any) -> Pattern:
    """Argyle: diamonds in two tones crossed by thin diagonal lines, as on a knitted sweater.

    Parameters
    ----------
    width, height : float, optional
        Size of a diamond. Default to 12 and 18.
    stroke_width : float, optional
        Thickness of the diagonal lines. Defaults to 0.5.
    angle : float, optional
        Rotation in degrees. Defaults to 0.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The argyle paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> sweater = svg.patterns.argyle()
    >>> sweater.get("width"), sweater.get("height")
    (12.0, 18.0)
    """
    def diamond(cx: float, cy: float) -> list[Point]:
        return [(cx, cy - height / 2), (cx + width / 2, cy), (cx, cy + height / 2), (cx - width / 2, cy)]

    full = [diamond(width / 2, height / 2)]
    light = [diamond(x, y) for x in (0, width) for y in (0, height)]
    half = stroke_width / 2
    lines = []
    for x0, y0, x1, y1 in ((0, 0, width, height), (width, 0, 0, height)):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        nx, ny = -dy / length * half, dx / length * half
        lines.append([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])
    shapes = [*_pieces(full, width, height, color, role), *_pieces(light, width, height, color, role, 0.3),
              *_pieces(lines, width, height, color, role)]
    return tile(width, height, shapes, angle=angle, background=background, **kwargs)


@pattern
def plaid(*, size: float = 4 * DEFAULT_GAP, angle: float = 0.0, color: ColorLike | None = None, role: RoleLike | None = ROLE,
          background: ColorLike | None = None, **kwargs: Any) -> Pattern:
    """Plaid: translucent bands of several widths woven across and down, darker where they cross.

    Parameters
    ----------
    size : float, optional
        Side of the repeating square. Defaults to 24.
    angle : float, optional
        Rotation in degrees. Defaults to 0.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The plaid paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> plaid = svg.patterns.plaid()
    >>> len(plaid.children)
    8
    """
    bands: list[Element] = []
    for start, share, opacity in PLAID_BANDS:
        for band in (Rect(start * size, 0, share * size, size), Rect(0, start * size, size, share * size)):
            piece = ink(band, color, role)
            piece.fill_opacity = opacity
            bands.append(piece)
    return tile(size, size, bands, angle=angle, background=background, **kwargs)


@pattern
def crosses(*, gap: float = 2 * DEFAULT_GAP, size: float = 4.0, stroke_width: float = LINE_WIDTH, angle: float = 0.0,
            color: ColorLike | None = None, role: RoleLike | None = ROLE, background: ColorLike | None = None,
            **kwargs: Any) -> Pattern:
    """Small plus signs on a square grid, as on dot-grid paper.

    Parameters
    ----------
    gap : float, optional
        Distance between the centers of neighboring crosses. Defaults to 12.
    size : float, optional
        Length of each arm of a cross, end to end. Defaults to 4.
    stroke_width : float, optional
        Thickness of the arms. Defaults to 1.
    angle : float, optional
        Rotation in degrees; 45 turns the plus signs into x marks. Defaults to 0.
    color, role, background, **kwargs
        As for :func:`svgwriter.library.patterns.stripes`.

    Returns
    -------
    Pattern
        The crosses paint.

    Examples
    --------
    >>> import svgwriter as svg
    >>> crosses = svg.patterns.crosses(gap=10)
    >>> crosses.get("width")
    10
    """
    middle = gap / 2
    arms = [Rect(middle - size / 2, middle - stroke_width / 2, size, stroke_width),
            Rect(middle - stroke_width / 2, middle - size / 2, stroke_width, size)]
    return tile(gap, gap, [ink(arm, color, role) for arm in arms], angle=angle, background=background, **kwargs)
