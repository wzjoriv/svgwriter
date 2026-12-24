"""
``Grid``: children in rows and columns sized like CSS grid tracks.
"""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from itertools import accumulate
from math import lcm
from typing import TYPE_CHECKING, Any, ClassVar, Literal, TypeVar

from ..._internal._component import CHILD_STATES, component
from ..._internal._generation import bump
from .._box_points import side_choice
from ..elements.core import Element
from ..pathdata.data import BBox
from ._constants import ALIGN_SHARE, ALIGNMENTS, GRID_ALIGN, STRETCH, TRACKS, VISUAL
from ._layout import Layout
from ._lengths import pair
from ._measure import _child_bbox, move, resizable, resize
from ._overflow import note_need
from ._sizing import clamp, constrain, limits, prepare
from ._spacer import Spacer
from ._tracks import auto_place, parse_tracks, size_tracks, subdivide

if TYPE_CHECKING:
    from ...document import Document
    from ...types import Child, LayoutLength, SizingMode, TracksLike

__all__ = ["Grid"]

E = TypeVar("E", bound=Element)
SPAN = "_grid_span"
CELL = "_grid_cell"
FINEST = 1000
"""Finest lattice: fractional spans and positions round to 1/FINEST of a cell."""


def _number(value: float) -> float:
    """*value* as an int when whole, so whole-cell grids lay out exactly as before."""
    return int(value) if float(value).is_integer() else float(value)


def _lattice(values: Sequence[float]) -> int:
    """Lattice cells per grid cell that make every value whole."""
    parts = 1
    for value in values:
        if not float(value).is_integer():
            parts = lcm(parts, Fraction(value).limit_denominator(FINEST).denominator)
    if parts > FINEST:
        raise ValueError(f"grid spans and positions need a common step of at least 1/{FINEST} of a cell")
    return parts


def _steps(value: float, parts: int) -> int:
    return round(value * parts)


def _offsets(sizes: Sequence[float], start: float, gap: float) -> list[float]:
    return [start + before + gap * index for index, before in enumerate(accumulate([0.0, *sizes[:-1]]))]


@component("grid")
class Grid(Layout):
    """Children in rows and columns, filled row by row.

    See :class:`Layout` for `padding`, `width`, `height` and the box (`fill`, `stroke`, `corner_radius`, `shadow`).

    Parameters
    ----------
    *children : Element
        The content, placed left to right then top to bottom; a :class:`Spacer` leaves a cell empty.
    columns : int, str or sequence
        A number of equal ``"1fr"`` columns, or one size per column: ``"auto"`` (fits its widest
        child), a length (fixed) or ``"Nfr"`` (a share of the free width), as a list or a
        space-separated string (``"auto 1fr 1fr"``).
    rows : int, str or sequence, optional
        Row sizes, written like `columns`. Rows past these, or all rows when None, are ``"1fr"``,
        so rows come out equal. Defaults to None.
    gap : length or (length, length), optional
        Space between cells: one length, or ``(column gap, row gap)``. Defaults to 0.
    align : {"start", "center", "end", "stretch"}, optional
        Vertical placement in each cell, like CSS ``align-items``; ``"top"`` and ``"bottom"`` say ``"start"``
        and ``"end"``. Defaults to ``"stretch"``.
    justify : {"start", "center", "end", "stretch"}, optional
        Horizontal placement in each cell, like CSS ``justify-items``; ``"left"`` and ``"right"`` say
        ``"start"`` and ``"end"``. Defaults to ``"stretch"``.
    sizing : {"visual", "geometry"}, optional
        The box children take up: ``"visual"`` counts stroke, markers and shadows so neighbors
        keep clear of them, ``"geometry"`` the bare :attr:`~svgwriter.Rect.bbox`. Defaults to ``"visual"``.
    **kwargs
        `padding`, `width`, `height`, the box parameters (`fill`, `stroke`, `stroke_width`, `corner_radius`, `shadow`) and ``<g>`` attributes.

    Notes
    -----
    ``"stretch"`` resizes rects, images and layout groups to their cell; other children stay
    at the cell's start. Use :meth:`span` for children covering several (or fractional) cells
    or fixed to a cell.

    Examples
    --------
    >>> import svgwriter as svg
    >>> keys = [svg.rect(0, 0, 10, 10) for _ in range(6)]
    >>> pad = svg.Grid(*keys, columns=3, gap=2)
    >>> pad.bbox, keys[4].bbox
    (BBox(x=0.0, y=0.0, width=34.0, height=22.0), BBox(x=12.0, y=12.0, width=10.0, height=10.0))
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {
        "columns": ("columns", None), "rows": ("rows", None), "gap": ("gap", 0),
        "align": ("align_items", GRID_ALIGN), "justify": ("justify_items", GRID_ALIGN)}

    def __init__(
        self,
        *children: Child | Document,
        columns: TracksLike,
        rows: TracksLike | None = None,
        gap: LayoutLength | tuple[LayoutLength, LayoutLength] = 0,
        align: Literal["start", "center", "middle", "end", "stretch", "top", "bottom"] = GRID_ALIGN,
        justify: Literal["start", "center", "middle", "end", "stretch", "left", "right"] = GRID_ALIGN,
        sizing: SizingMode = VISUAL,
        **kwargs: Any,
    ) -> None:
        self.columns = columns
        self.rows = rows
        self.gap = gap
        self.align_items = align
        self.justify_items = justify
        super().__init__(*children, sizing=sizing, **kwargs)

    @property
    def columns(self) -> TracksLike:
        """The column count or sizes.

        Examples
        --------
        >>> import svgwriter as svg
        >>> grid = svg.Grid(*[svg.rect(0, 0, 10, 10) for _ in range(4)], columns=4)
        >>> grid.columns = 2
        >>> grid.bbox.height
        20.0
        """
        return self._columns

    @columns.setter
    def columns(self, value: TracksLike) -> None:
        if not parse_tracks(value):
            raise ValueError("a grid needs at least one column")
        self._columns = value

    @property
    def rows(self) -> TracksLike | None:
        """The row sizes, or None for equal rows as needed.

        Examples
        --------
        >>> import svgwriter as svg
        >>> grid = svg.Grid(svg.rect(0, 0, 10, 10), columns=1, rows=[30])
        >>> grid.bbox.height
        30.0
        """
        return self._rows

    @rows.setter
    def rows(self, value: TracksLike | None) -> None:
        parse_tracks(value)
        self._rows = value

    @property
    def gap(self) -> LayoutLength | tuple[LayoutLength, LayoutLength]:
        """Space between cells: one length or ``(column gap, row gap)``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> grid = svg.Grid(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), columns=2)
        >>> grid.gap = (6, 0)
        >>> grid.bbox.width
        26.0
        """
        return self._gap

    @gap.setter
    def gap(self, value: LayoutLength | tuple[LayoutLength, LayoutLength]) -> None:
        pair(value)
        self._gap = value

    @property
    def align_items(self) -> str:
        """Vertical placement in each cell (the `align` argument).

        Examples
        --------
        >>> import svgwriter as svg
        >>> grid = svg.Grid(svg.rect(0, 0, 10, 4), columns=1, rows=[10])
        >>> grid.align_items = "end"
        >>> grid[0].bbox.y
        6.0
        """
        return self._align

    @align_items.setter
    def align_items(self, value: str) -> None:
        self._align = side_choice(value, 1, ALIGNMENTS, type(self).__name__)

    @property
    def justify_items(self) -> str:
        """Horizontal placement in each cell (the `justify` argument).

        Examples
        --------
        >>> import svgwriter as svg
        >>> grid = svg.Grid(svg.circle(0, 0, 2), columns=[10], justify="center")
        >>> grid[0].bbox.x
        3.0
        """
        return self._justify

    @justify_items.setter
    def justify_items(self, value: str) -> None:
        self._justify = side_choice(value, 0, ALIGNMENTS, type(self).__name__, "justify")

    def span(self, child: E, columns: float = 1, rows: float = 1, *, column: float | None = None,
             row: float | None = None) -> E:
        """Let *child* cover *columns* by *rows* cells, optionally from a fixed cell.

        Spans and positions may be fractions of a cell (``columns=2.25``), for layouts in key
        units: the grid then works on a finer lattice whose cells are the same gap apart, so a
        ``2.25`` span is as wide as 2.25 cells plus 1.25 gaps, like a 2.25u key. Children with a
        fixed `column` and `row` are placed first; the others fill the cells left free, in order,
        so short rows need no :class:`Spacer` padding. Each call replaces the earlier settings.

        Parameters
        ----------
        child : Element
            A child of this grid.
        columns, rows : float, optional
            Number of cells across and down; fractions such as ``1.5`` are allowed. Defaults to 1.
        column, row : float, optional
            The first column and row (counted from 0, fractions allowed). Fixing only `row` puts
            the child in the first free cells of that row; fixing only `column` in the next row
            with that column free. Defaults to None (placed in order).

        Returns
        -------
        Element
            `child`.

        Raises
        ------
        ValueError
            If `child` is not in this grid, a span is not positive or a position is negative.

        Notes
        -----
        Fractions are rounded to the nearest 1/1000 of a cell. A fixed column must leave room for
        the span; rows past the grid's `rows` are added as needed.

        Examples
        --------
        >>> import svgwriter as svg
        >>> zero, dot = svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10)
        >>> grid = svg.Grid(zero, dot, columns=3, gap=2)
        >>> grid.span(zero, columns=2).bbox.width, dot.bbox.x
        (22.0, 24.0)

        Key units: a 1.5u key next to 1u keys, and a key placed in the second row.

        >>> tab, q, a = (svg.rect(0, 0, 1, 1) for _ in range(3))
        >>> keys = svg.Grid(tab, q, a, columns=[20, 20, 20], rows=[20, 20], gap=2)
        >>> _ = keys.span(tab, columns=1.5)
        >>> _ = keys.span(a, column=0, row=1)
        >>> tab.bbox.width, q.bbox.x, a.bbox.y
        (31.0, 33.0, 22.0)
        """
        if child.parent is not self:
            raise ValueError(f"<{child.tag}> is not a child of this grid")
        if not columns > 0 or not rows > 0:
            raise ValueError(f"a span must be positive, got {columns} x {rows}")
        if (column is not None and column < 0) or (row is not None and row < 0):
            raise ValueError(f"grid positions count from 0, got column={column}, row={row}")
        object.__setattr__(child, SPAN, (_number(columns), _number(rows)))
        object.__setattr__(child, CELL, (None if column is None else _number(column),
                                         None if row is None else _number(row)))
        bump()
        return child

    def arrange(self, children: list[Element], width: float | None, height: float | None) -> tuple[float, float]:
        """Place the children in the content box and return its size (see :meth:`Layout.arrange`)."""
        pad, scale = self._pad, self._scale
        gaps = pair(self._gap, scale)
        columns = parse_tracks(self._columns, scale)
        placed: list[tuple[Element, BBox | None, tuple[float, float]]] = []
        for child in children:
            if not isinstance(child, Spacer):
                prepare(child, (width, height))
                box = _child_bbox(child, self.sizing)
                if box is None:
                    continue
                box = constrain(child, box, (width, height), scale, self.sizing)
            else:
                box = None
            placed.append((child, box, child.__dict__.get(SPAN, (1, 1))))
        wanted = [(min(wide, len(columns)), tall) for _, _, (wide, tall) in placed]
        fixed = [child.__dict__.get(CELL, (None, None)) for child, _, _ in placed]
        parts = [_lattice([value for cell in (*wanted, *fixed) if (value := cell[axis]) is not None])
                 for axis in (0, 1)]
        spans = [(_steps(wide, parts[0]), _steps(tall, parts[1])) for wide, tall in wanted]
        positions = [(None if column is None else _steps(column, parts[0]),
                      None if row is None else _steps(row, parts[1])) for column, row in fixed]
        columns = subdivide(columns, parts[0], gaps[0])
        cells = auto_place(spans, len(columns), positions if any(c != (None, None) for c in positions) else None)
        rows = parse_tracks(self._rows, scale)
        needed = max((row + tall for (_, row), (_, tall) in zip(cells, spans, strict=True)), default=0)
        needed = -(-needed // parts[1])
        if needed > len(rows):
            rows += parse_tracks(needed - len(rows))
        rows = subdivide(rows, parts[1], gaps[1])
        sizes = []
        for axis, (tracks, available) in enumerate(((columns, width), (rows, height))):
            contents = [0.0] * len(tracks)
            spanning = []
            for (_, box, _), cell, span in zip(placed, cells, spans, strict=True):
                if box is None:
                    continue
                size = box.width if axis == 0 else box.height
                if span[axis] == 1:
                    contents[cell[axis]] = max(contents[cell[axis]], size)
                else:
                    spanning.append((cell[axis], span[axis], size))
            sizes.append(size_tracks(tracks, contents, spanning, available, gaps[axis]))
        starts = [_offsets(sizes[0], pad.left, gaps[0]), _offsets(sizes[1], pad.top, gaps[1])]
        object.__setattr__(self, TRACKS, (starts, sizes))
        for (child, box, _), cell, span in zip(placed, cells, spans, strict=True):
            if box is None:
                continue
            corner, extent_ = [], []
            modes = (self._justify, self._align)
            for axis, mode in enumerate(modes):
                first, count = cell[axis], span[axis]
                room = sum(sizes[axis][first:first + count]) + gaps[axis] * (count - 1)
                size = box.width if axis == 0 else box.height
                if mode == STRETCH and resizable(child):
                    size = clamp(room, limits(child, axis, (width, height)[axis], scale))
                extent_.append(size)
                corner.append(starts[axis][first] + (room - size) * ALIGN_SHARE[mode])
            if (extent_[0], extent_[1]) != (box.width, box.height):
                resize(child, box, extent_[0] if extent_[0] != box.width else None,
                       extent_[1] if extent_[1] != box.height else None)
                box = BBox(box.x, box.y, extent_[0], extent_[1])
            move(child, box, corner[0], corner[1])
        content = [sum(axis_sizes) + gap * max(len(axis_sizes) - 1, 0) for axis_sizes, gap in zip(sizes, gaps, strict=True)]
        note_need(self, (content[0], content[1]), (width, height))
        return (width if width is not None else content[0], height if height is not None else content[1])


def _span_state(child: Element) -> Any:
    span = child.__dict__.get(SPAN)
    return None if span is None else [*span, *child.__dict__.get(CELL, (None, None))]


def _apply_span(child: Element, state: Any) -> None:
    if not isinstance(state, list) or len(state) != 4:
        raise TypeError("a saved grid span is [columns, rows, column, row]")
    object.__setattr__(child, SPAN, (_number(state[0]), _number(state[1])))
    object.__setattr__(child, CELL, (None if state[2] is None else _number(state[2]),
                                     None if state[3] is None else _number(state[3])))


CHILD_STATES["span"] = (_span_state, _apply_span)
