"""
Nodes and wires of a flattened drawing, as the diagram formats see them: outlines recognized as rectangles,
ellipses and diamonds, connectors joining drawn shapes with their arrowheads, and the texts that label them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from ..._internal._constants import (
    CONNECTION_END,
    CONNECTION_START,
    CONNECTOR_LABEL,
    CONNECTOR_TYPE,
    PLACED_MARKER,
)
from ._constants import NODE_TOLERANCE

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ..._internal._flat._flatten import Item, Point
    from ..._internal._flat._text_runs import TextRun
    from ...model.elements.core import Element
    from ...model.pathdata import PathData

__all__ = ["Outline", "OutlineKind", "centered_on", "connector_labels", "is_wire", "nonzero", "outline_of",
           "outline_points", "wire_ends", "wire_of"]

OutlineKind = Literal["rect", "ellipse", "diamond", "line", "path"]
Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Outline:
    """What a painted outline is: an upright rectangle, ellipse or diamond filling its box, an open
    polyline, or any other path.

    Attributes
    ----------
    kind : {"rect", "ellipse", "diamond", "line", "path"}
        The shape it was recognized as.
    box : tuple of float or None
        ``(x, y, width, height)`` of the outline on the page (curves included); None for an empty outline.
    radius : float
        The corner radius of a rounded rectangle; 0 otherwise.
    points : list of Point
        Where each ``M``/``L``/``C`` operation ends, in order.
    closed : bool
        Whether a subpath closes.
    """

    kind: OutlineKind
    box: Box | None
    radius: float
    points: list[Point]
    closed: bool


def outline_points(item: Item) -> tuple[list[tuple[str, tuple[float, ...]]], list[Point]]:
    """The ``M``/``L``/``C``/``Z`` operations of *item*'s outline and the point each one ends at."""
    from ..._internal._flat._flatten import to_cubic

    ops = to_cubic(item.data)
    return ops, [(values[-2], values[-1]) for letter, values in ops if letter != "Z"]


def outline_of(item: Item) -> Outline:
    """The shape *item*'s outline is, judged from its geometry and the tag it was drawn with.

    A ``<rect>`` that is still an upright (rounded) rectangle is a ``"rect"``; a curved outline on an upright
    ellipse an ``"ellipse"``; a closed four-corner outline through the middles of its box's sides a
    ``"diamond"``; one open run of straight segments a ``"line"``; anything else a ``"path"``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> doc = svg.Document(60, 20)
    >>> _ = doc.rect(2, 2, 10, 8, rx=2)
    >>> _ = doc.circle(30, 10, 5)
    >>> _ = doc.polygon([(50, 0), (60, 10), (50, 20), (40, 10)])
    >>> [(found.kind, found.radius) for found in map(outline_of, flatten(doc).items)]
    [('rect', 2.0), ('ellipse', 0), ('diamond', 0)]
    """
    ops, points = outline_points(item)
    closed = any(letter == "Z" for letter, _ in ops)
    if not points:
        return Outline("path", None, 0, points, closed)
    box = _bounds(points)
    curved = item.data.bbox
    if curved is not None and any(letter == "C" for letter, _ in ops):
        box = (curved.x, curved.y, curved.width, curved.height)
    tag = getattr(item.source, "tag", "")
    single = sum(letter == "M" for letter, _ in ops) == 1
    if closed and single:
        if tag == "rect":
            radius = _rect(ops, points, box)
            if radius is not None:
                return Outline("rect", box, radius, points, closed)
        if any(letter == "C" for letter, _ in ops) and _ellipse(points, box):
            return Outline("ellipse", box, 0, points, closed)
        if _diamond(ops, points, box):
            return Outline("diamond", box, 0, points, closed)
    if not closed and single and all(letter in "ML" for letter, _ in ops) and len(points) >= 2:
        return Outline("line", box, 0, points, closed)
    return Outline("path", box, 0, points, closed)


def nonzero(item: Item) -> PathData:
    """*item*'s outline drawn so the nonzero rule fills what its own rule fills (even-odd rings turned)."""
    if not item.evenodd:
        return item.data
    from ...ops import from_skia, to_skia

    return from_skia(to_skia(item.data, fill_rule="evenodd"))


def wire_of(item: Item) -> tuple[Element, str, Element] | None:
    """The connector, marker property and marker an item drawing a placed marker belongs to, or None."""
    node = item.source
    while node is not None and PLACED_MARKER not in node.__dict__:
        node = node.parent
    return None if node is None else node.__dict__[PLACED_MARKER]


def is_wire(source: Element | None, drawn: set[str]) -> bool:
    """Whether *source* is a connector whose two ends are among the *drawn* ids."""
    if source is None or CONNECTOR_TYPE not in source.attributes:
        return False
    ends = [source.attributes.get(name) for name in (CONNECTION_START, CONNECTION_END)]
    return all(end is not None and str(end).lstrip("#") in drawn for end in ends)


def wire_ends(source: Element) -> tuple[str | None, str | None]:
    """The ids a connector's start and end are glued to (without ``#``), None for a loose end."""
    return tuple(str(source.attributes.get(name) or "").lstrip("#") or None  # type: ignore[return-value]
                 for name in (CONNECTION_START, CONNECTION_END))


def connector_labels(sources: Iterable[Element | None]) -> dict[int, Element]:
    """The connector each label text belongs to, by ``id()`` of the text, for the connectors among *sources*."""
    found: dict[int, Element] = {}
    for source in sources:
        label = source.__dict__.get(CONNECTOR_LABEL) if source is not None else None
        if label is not None:
            found[id(label)] = source  # type: ignore[assignment]
    return found


def centered_on(run: TextRun, box: Box, tolerance: float) -> bool:
    """Whether an upright text run sits centered on *box*, within *tolerance* of its size, and fits its width."""
    matrix = run.matrix
    if abs(matrix.b) > 1e-9 or abs(matrix.c) > 1e-9:
        return False
    stretch = math.sqrt(abs(matrix.determinant))
    size, width = run.size * stretch, run.width * stretch
    x, y, w, h = box
    dx = matrix.e + width / 2 - (x + w / 2)
    dy = matrix.f - size * 0.35 - (y + h / 2)
    return abs(dx) <= tolerance * w and abs(dy) <= tolerance * h and width <= w


def _bounds(points: list[Point]) -> Box:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def _near(point: Point, targets: list[Point]) -> bool:
    return any(math.dist(point, target) <= NODE_TOLERANCE for target in targets)


def _rect(ops: list[Any], points: list[Point], box: Box) -> float | None:
    """The corner radius when the outline is an upright (rounded) rectangle filling *box*, else None."""
    x, y, w, h = box
    if w <= 0 or h <= 0:
        return None
    top = [p[0] - x for p in points if abs(p[1] - y) <= NODE_TOLERANCE]
    r = min(top) if top else 0.0
    if r > min(w, h) / 2 + NODE_TOLERANCE:
        return None
    want = [(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r), (x + w - r, y + h), (x + r, y + h),
            (x, y + h - r), (x, y + r)]
    corners = [(x + r, y + r), (x + w - r, y + r), (x + w - r, y + h - r), (x + r, y + h - r)]

    def fits(point: Point) -> bool:
        return _near(point, want) or (r > 0 and any(abs(math.dist(point, c) - r) <= NODE_TOLERANCE * 10
                                                    for c in corners))

    if not all(fits(point) for point in points) or not all(_near(target, points) for target in want):
        return None
    curves = any(letter == "C" for letter, _ in ops)
    return r if (r > NODE_TOLERANCE) == curves else None


def _ellipse(points: list[Point], box: Box) -> bool:
    """Whether every point lies on the upright ellipse filling *box*, spread over all four quarters."""
    x, y, w, h = box
    if w <= 0 or h <= 0:
        return False
    a, b, cx, cy = w / 2, h / 2, x + w / 2, y + h / 2
    on = all(abs(math.hypot((px - cx) / a, (py - cy) / b) - 1) <= NODE_TOLERANCE * 50 / min(a, b)
             for px, py in points)
    sides = {(px >= cx, py >= cy) for px, py in points}
    return on and len(sides) == 4


def _diamond(ops: list[Any], points: list[Point], box: Box) -> bool:
    """Whether the outline is four straight sides through the middles of its box's sides."""
    x, y, w, h = box
    if w <= 0 or h <= 0 or any(letter == "C" for letter, _ in ops):
        return False
    corners = list(dict.fromkeys((round(px, 6), round(py, 6)) for px, py in points))
    want = [(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2)]
    return len(corners) == 4 and all(_near(corner, want) for corner in corners)
