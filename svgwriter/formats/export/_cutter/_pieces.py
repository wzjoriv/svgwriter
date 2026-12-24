"""
Pieces of a cutter file: each outer cut line with the cut lines inside it and the art that lies within.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ...._internal._constants import CUT_FIT_TOLERANCE

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item
    from ....model.pathdata.data import BBox, PathData

__all__ = ["Piece", "art_box", "item_box", "pieces", "place"]


@dataclass
class Piece:
    """One piece a cutter cuts out, in page coordinates.

    Attributes
    ----------
    cuts : list of PathData
        The outer cut line first, then the cut lines inside it (holes, slits).
    box : BBox
        The outer cut line's box.
    art : list
        What is printed on the piece, in paint order: items and ``(image, matrix)`` pairs.
    trimmed : list of bool
        For each entry of :attr:`art`, whether it reaches past the cut line and must be trimmed to it.
    """

    cuts: list[PathData]
    box: BBox
    art: list[Any] = field(default_factory=list)
    trimmed: list[bool] = field(default_factory=list)

    @property
    def outline(self) -> PathData:
        """Every cut line of the piece as one path."""
        from ....model.pathdata.data import PathData

        return PathData([command for cut in self.cuts for command in cut])


def pieces(cuts: list[Item]) -> list[Piece]:
    """Group cut lines into pieces: a cut line inside another's box joins the smallest such piece.

    Parameters
    ----------
    cuts : list of Item
        The cut items, in page coordinates.

    Returns
    -------
    list of Piece
        One piece per outer cut line, in paint order.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> from svgwriter.formats.export._cutter._pieces import pieces
    >>> doc = svg.Document(60, 30)
    >>> with doc.layer("Cut", operation="cut"):
    ...     _ = doc.circle(15, 15, 10)
    ...     _ = doc.circle(15, 15, 3)
    ...     _ = doc.circle(45, 15, 10)
    >>> [len(piece.cuts) for piece in pieces(flatten(doc).items)]
    [2, 1]
    """
    boxes = [(item.data, item.data.bbox) for item in cuts if not item.data.bbox.empty]
    outer = [(data, box) for data, box in boxes
             if not any(other is not box and _area(other) > _area(box) and _inside(box, other) for _, other in boxes)]
    found = [Piece([data], box) for data, box in outer]
    for data, box in boxes:
        if any(box is piece.box for piece in found):
            continue
        holder = min((piece for piece in found if _inside(box, piece.box)), key=lambda piece: _area(piece.box),
                     default=None)
        if holder is None:
            found.append(Piece([data], box))
        else:
            holder.cuts.append(data)
    return found


def place(found: list[Piece], box: BBox | None, entry: Any) -> bool:
    """Put *entry* (art whose box is *box*) on the smallest piece around it, or the one it overlaps most.

    Parameters
    ----------
    found : list of Piece
        The pieces.
    box : BBox or None
        The art's painted box in page coordinates.
    entry : Item or tuple
        The art itself.

    Returns
    -------
    bool
        Whether a piece took it; art on no piece is left out.
    """
    if box is None:
        return False
    holders = [piece for piece in found if _inside(box, piece.box)]
    if holders:
        piece = min(holders, key=lambda piece: _area(piece.box))
        piece.art.append(entry)
        piece.trimmed.append(False)
        return True
    overlaps = [(overlap, piece) for piece in found if (overlap := _overlap(box, piece.box)) > 0]
    if not overlaps:
        return False
    piece = max(overlaps, key=lambda pair: pair[0])[1]
    piece.art.append(entry)
    piece.trimmed.append(True)
    return True


def item_box(item: Item) -> BBox | None:
    """The box *item* paints, its stroke included."""
    box = item.data.bbox
    if box.empty:
        return None
    if item.stroke is None:
        return box
    return _grown(box, item.stroke_width / 2)


def art_box(entry: Any) -> BBox | None:
    """The painted box of an art entry: an item, or an ``(image, matrix)`` pair."""
    if not isinstance(entry, tuple):
        return item_box(entry)
    from ....model.pathdata.data import BBox

    image, matrix = entry
    rows, columns = image.shape
    corners = [matrix.map((x, y)) for x in (0, columns) for y in (0, rows)]
    return BBox.from_points(corners)


def _grown(box: BBox, by: float) -> BBox:
    from ....model.pathdata.data import BBox

    return BBox(box.x - by, box.y - by, box.width + 2 * by, box.height + 2 * by)


def _area(box: BBox) -> float:
    return box.width * box.height


def _inside(box: BBox, outer: BBox) -> bool:
    slack = CUT_FIT_TOLERANCE
    return (box.x >= outer.x - slack and box.y >= outer.y - slack and box.right <= outer.right + slack
            and box.bottom <= outer.bottom + slack)


def _overlap(box: BBox, other: BBox) -> float:
    width = min(box.right, other.right) - max(box.x, other.x)
    height = min(box.bottom, other.bottom) - max(box.y, other.y)
    return width * height if width > 0 and height > 0 else 0.0
