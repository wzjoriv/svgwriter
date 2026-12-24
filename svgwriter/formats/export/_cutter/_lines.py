"""
What a cutting machine does with each flattened path: cut along it, draw it with a pen, or print it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ...._internal._constants import CLOSED_TOLERANCE, NOT_RENDERED
from ...._internal._losses import lost

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item, Scene
    from ....document import Document
    from ....model.elements.core import Element
    from ....model.pathdata.data import PathData

__all__ = ["MachineLines", "is_closed", "lines_only", "machine_lines"]


@dataclass
class MachineLines:
    """The items of a flattened page sorted by what a cutting machine does with them.

    Attributes
    ----------
    cuts : list of Item
        The paths to cut along: those on layers with ``operation="cut"``, or every path that is not
        drawn when the page has no such layer.
    draws : list of Item
        The paths on layers with ``operation="draw"``, for a pen.
    art : list of Item
        Everything else, in paint order: what a print-then-cut file prints.
    marked : bool
        Whether the page has a cut layer, so :attr:`cuts` holds only its paths.

    See Also
    --------
    machine_lines : Sort a scene's items.
    """

    cuts: list[Item] = field(default_factory=list)
    draws: list[Item] = field(default_factory=list)
    art: list[Item] = field(default_factory=list)
    marked: bool = False


def machine_lines(scene: Scene) -> MachineLines:
    """Sort *scene*'s items by the operation of the layer each sits in.

    Parameters
    ----------
    scene : Scene
        A flattened page.

    Returns
    -------
    MachineLines
        Cut, draw and art items. A page without a cut layer cuts every item that is not on a draw layer.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> from svgwriter.formats.export._cutter._lines import machine_lines
    >>> doc = svg.Document(20, 20)
    >>> _ = doc.circle(10, 10, 5, fill="gold")
    >>> _ = doc.layer("Cut", operation="cut").circle(10, 10, 8, fill="none", stroke="black")
    >>> lines = machine_lines(flatten(doc))
    >>> len(lines.cuts), len(lines.art), lines.marked
    (1, 1, True)
    """
    lines = MachineLines(marked=any(layer.operation == "cut" for layer in scene.layers))
    for item in scene.items:
        operation = item.layer.operation if item.layer is not None else None
        if operation == "draw":
            lines.draws.append(item)
        elif operation == "cut" or not lines.marked:
            lines.cuts.append(item)
        else:
            lines.art.append(item)
    return lines


def lines_only(document: Document) -> Document:
    """*document* without the art around its cut and draw layers, reported; itself when it has no cut layer.

    Parameters
    ----------
    document : Document
        The drawing.

    Returns
    -------
    Document
        A copy holding only the layers with an operation (and definitions), or *document* itself.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._cutter._lines import lines_only
    >>> doc = svg.Document(20, 20)
    >>> _ = doc.circle(10, 10, 5)
    >>> _ = doc.layer("Cut", operation="cut").circle(10, 10, 8)
    >>> import warnings
    >>> with warnings.catch_warnings(record=True):
    ...     len(lines_only(doc).root), len(doc.root)
    (1, 2)
    """
    from ....model.elements.structure import Layer

    if not any(isinstance(node, Layer) and node.operation == "cut" for node in document.root.iter()):
        return document
    copy = document.clone()
    lost("art element left out (cutter files keep the cut and draw lines)",
         "art elements left out (cutter files keep the cut and draw lines)", _prune(copy.root))
    return copy


def is_closed(subpath: PathData) -> bool:
    """Whether *subpath* (one ``M`` run of a path) ends with ``Z`` or back on its start point.

    Parameters
    ----------
    subpath : PathData
        One subpath, as :meth:`PathData.subpaths` gives them.

    Returns
    -------
    bool
        True for a closed outline.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._cutter._lines import is_closed
    >>> is_closed(svg.PathData("M0 0 L5 0 L5 5 Z")), is_closed(svg.PathData("M0 0 L5 0"))
    (True, False)
    """
    from ....model.pathdata.commands import ClosePath

    commands = list(subpath)
    if not commands:
        return False
    if isinstance(commands[-1], ClosePath):
        return True
    points = subpath.nodes
    return len(points) > 2 and all(abs(points[0][axis] - points[-1][axis]) <= CLOSED_TOLERANCE for axis in (0, 1))  # noqa: PLR2004


def _prune(element: Element) -> int:
    """Remove from *element* everything outside layers with an operation; return how many shapes went."""
    from ....model.elements.structure import Layer

    removed = 0
    for child in [child for child in element.children if not isinstance(child, str)]:
        if child.tag in NOT_RENDERED or isinstance(child, Layer) and child.operation is not None:
            continue
        if any(isinstance(node, Layer) and node.operation is not None for node in child.iter()):
            removed += _prune(child)
            continue
        removed += sum(1 for node in child.iter() if node.tag not in NOT_RENDERED
                       and not any(not isinstance(inner, str) for inner in node.children))
        element.remove(child)
    return removed
