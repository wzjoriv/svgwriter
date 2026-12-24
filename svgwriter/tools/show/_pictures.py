"""
What ``show()`` draws: any drawable as a document, at a moment of its animation, several in rows.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ...document import Document
from ...model.elements import Element, Svg
from ._constants import GAP, ROW_WIDTH

__all__ = ["document_of", "side_by_side"]


def document_of(item: Any, seconds: float | None = None) -> Document:
    """*item* as a document: a document itself, an element alone in a fitted page, or anything a page can add.

    Raises
    ------
    TypeError
        If *item* has no picture.
    """
    if isinstance(item, Document):
        page = item
    elif isinstance(item, Element):
        page = Document(root=item.clone()) if isinstance(item, Svg) and item.parent is None else item._preview()
    elif hasattr(item, "__svgwriter__") and not hasattr(item, "_repr_svg_"):
        return document_of(item.__svgwriter__(), seconds)
    else:
        page = Document()
        try:
            page.add(item)
        except TypeError:
            raise TypeError(f"show() draws documents, elements, components, charts and other objects with a "
                            f"picture; got {type(item).__name__}") from None
        page.fit_to_content()
    return page.snapshot(seconds) if seconds is not None else page


def side_by_side(pages: Sequence[Document], columns: int | None = None) -> Document:
    """One document holding *pages* in rows of *columns*, or the only page itself.

    With *columns* None, as many pages share a row as fit in :data:`ROW_WIDTH`; the rest wrap into a grid.

    Raises
    ------
    ValueError
        If *columns* is below 1.
    """
    if columns is not None and columns < 1:
        raise ValueError(f"show(columns=) takes 1 or more pictures per row, got {columns}")
    if len(pages) == 1:
        return pages[0]
    from ...model.elements import Group

    cells = [_cell(page) for page in pages]
    count = min(columns, len(cells)) if columns is not None else _fitting_columns([w for _, w, _ in cells])
    widths, heights = _tracks(cells, count)
    row = Group()
    for index, (root, _, _) in enumerate(cells):
        column, line = index % count, index // count
        root.set("x", sum(widths[:column]) + GAP * column)
        root.set("y", sum(heights[:line]) + GAP * line)
        row.add(root)
    sheet = Document(sum(widths) + GAP * (len(widths) - 1), sum(heights) + GAP * (len(heights) - 1))
    sheet.add(row)
    return sheet


def _cell(page: Document) -> tuple[Svg, float, float]:
    """A copy of *page*'s root sized in CSS pixels, with its width and height.

    A page without a size, or sized relative to a viewport (``"100%"``), takes the size of its ``viewBox``.
    """
    root = page.root.clone()
    box = page.view_box
    width, height = _pixels(page.width, box.width), _pixels(page.height, box.height)
    if root.get("viewBox") is None:
        root.view_box = box
    root.set("width", width)
    root.set("height", height)
    return root, width, height


def _pixels(side: Any, fallback: float) -> float:
    if side is None:
        return float(fallback)
    try:
        return float(side)
    except ValueError:
        return float(fallback)


def _fitting_columns(widths: Sequence[float]) -> int:
    """The most pictures per row whose widest row still fits :data:`ROW_WIDTH`; at least one."""
    for count in range(len(widths), 1, -1):
        columns = [max(widths[start::count]) for start in range(count)]
        if sum(columns) + GAP * (count - 1) <= ROW_WIDTH:
            return count
    return 1


def _tracks(cells: Sequence[tuple[Svg, float, float]], count: int) -> tuple[list[float], list[float]]:
    """Each column's width (its widest picture) and each row's height (its tallest)."""
    widths = [max(cell[1] for cell in cells[start::count]) for start in range(count)]
    heights = [max(cell[2] for cell in cells[start:start + count]) for start in range(0, len(cells), count)]
    return widths, heights
