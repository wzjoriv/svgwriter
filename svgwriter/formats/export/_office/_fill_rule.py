"""
Outlines for DrawingML, which fills every custom geometry even-odd: nonzero fills whose overlaps would show as holes are merged first.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from ...._internal._backend import lazy_backend

if TYPE_CHECKING:
    import skia as sk

    from ...._internal._flat._flatten import Item
else:
    sk = lazy_backend(globals(), "path geometry")

__all__ = ["even_odd_items"]


def even_odd_items(item: Item) -> list[Item]:
    """*item* as items that PowerPoint and Word, which fill even-odd, paint as the SVG does.

    A nonzero fill whose subpaths overlap (or that crosses itself) would show holes where the
    outlines overlap; its outline is merged into non-overlapping pieces instead. When it is also
    stroked, the merged fill and the stroke along the original outline become two items, so the
    line still follows every subpath.

    Parameters
    ----------
    item : Item
        A flattened, painted outline.

    Returns
    -------
    list of Item
        One item, or a fill and a stroke item.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> from svgwriter.formats.export._office._fill_rule import even_odd_items
    >>> doc = svg.Document(100, 60)
    >>> _ = doc.path("M10 10 H90 V50 H10 Z M30 20 H70 V40 H30 Z", fill="teal", stroke="black")
    >>> [(part.fill is not None, part.stroke is not None) for part in even_odd_items(flatten(doc).items[0])]
    [(True, False), (False, True)]
    """
    from ....ops import from_skia, to_skia

    if item.evenodd or item.fill is None or item.fill_opacity <= 0:
        return [item]
    nonzero = to_skia(item.data)
    if nonzero.isConvex():
        return [item]
    if not sk.Op(nonzero, to_skia(item.data, fill_rule="evenodd"), sk.PathOp.kXOR_PathOp).isEmpty():
        merged = replace(item, data=from_skia(sk.Simplify(nonzero)))
        if item.stroke is None or item.stroke_width <= 0:
            return [merged]
        return [replace(merged, stroke=None), replace(item, fill=None, shading=None)]
    return [item]
