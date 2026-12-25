"""
Hit testing: the element a pointer at a page point is over, honoring ``pointer-events``, ``visibility``,
``display`` and what each ``<use>`` shows.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._boxes import measured_box
from .._constants import NONE, USE_NESTING

if TYPE_CHECKING:
    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix, Point

__all__ = ["hit"]

_CONTAINERS = frozenset({"g", "a", "svg", "switch"})
_STROKE_WIDTH = 1.0
_FILL = "black"


def _value(chain: tuple[Element, ...], name: str, default: str) -> str:
    """The inherited value of *name* along *chain* (the element first, then its ancestors in the drawn tree)."""
    from ...model.attributes.cascade import specified

    for node in chain:
        value = specified(node, name)
        if value is not None and str(value) != "inherit":
            return str(getattr(value, "value", value)).strip()
    return default


def _number(chain: tuple[Element, ...], name: str, default: float) -> float:
    try:
        return float(_value(chain, name, str(default)).removesuffix("px"))
    except ValueError:
        return default


def _over(node: Element, chain: tuple[Element, ...], local: Point, outer: Point | None) -> bool:
    """Whether the pointer is over *node*, a shape, text or image.

    *local* is the pointer in the element's own coordinates (its transform undone) and *outer* the pointer in
    its parent's, where its outline (own transform and clip applied) lies.
    """
    from ...model.elements.shapes import Shape
    from ...model.elements.structure import Image
    from ...model.elements.text import Text
    from ...ops.measure import contains, stroked

    events = _value(chain, "pointer-events", "visiblePainted")
    if events == NONE:
        return False
    visible = _value(chain, "visibility", "visible") == "visible"
    if events.startswith("visible") and not visible:
        return False
    painted_fill = _value(chain, "fill", _FILL) != NONE
    painted_stroke = _value(chain, "stroke", NONE) != NONE
    use_fill = events in ("visibleFill", "fill", "visible", "all") or (
        events in ("visiblePainted", "painted") and painted_fill)
    use_stroke = events in ("visibleStroke", "stroke", "visible", "all") or (
        events in ("visiblePainted", "painted") and painted_stroke)
    if isinstance(node, (Text, Image)):
        if isinstance(node, Text):
            # SVG 1.1 hit-tests text by its character cells: their box, whether the glyphs are filled or stroked.
            use_fill = use_fill or use_stroke
        box = measured_box(node.local_bbox)
        return (use_fill and box is not None and box.x <= local.x <= box.x + box.width
                and box.y <= local.y <= box.y + box.height)
    if not isinstance(node, Shape):
        return False
    if use_fill and outer is not None and contains(node, outer.x, outer.y):
        return True
    if use_stroke:
        width = _number(chain, "stroke-width", _STROKE_WIDTH)
        return width > 0 and contains(stroked(node.local_outline(), width), local.x, local.y)
    return False


def _elements(node: Element) -> list[Element]:
    """The child elements of *node*, topmost (last drawn) first."""
    from ...model.elements.core import Element

    return [child for child in reversed(node.children) if isinstance(child, Element)]


def _walk(node: Element, matrix: Matrix, chain: tuple[Element, ...], x: float, y: float,
          depth: int) -> tuple[Element, ...] | None:
    """The chain from the topmost element hit under *node* up to the root, or None."""
    from ...model.elements.structure import Use
    from ...model.transform.matrix import Matrix
    from .._render._viewports import viewport_matrix

    if _value((node,), "display", "inline") == NONE:
        return None
    own = getattr(node, "matrix", None)
    here = matrix @ own if own is not None else matrix
    if node.tag == "svg":
        here = here @ viewport_matrix(node)
    if isinstance(node, Use):
        shown = node.referenced()
        if shown is None or depth > USE_NESTING:
            return None
        offset = Matrix.translate(float(node.get("x", 0) or 0), float(node.get("y", 0) or 0))
        return _walk(shown, here @ offset, (shown, *chain), x, y, depth + 1)
    if node.tag in _CONTAINERS:
        for child in _elements(node):
            found = _walk(child, here, (child, *chain), x, y, depth)
            if found is not None:
                return found
        return None
    if not here.determinant:
        return None
    outer = matrix.inverse().map(x, y) if matrix.determinant else None
    if _over(node, chain, here.inverse().map(x, y), outer):
        return chain
    return None


def hit(root: Element, x: float, y: float) -> tuple[Element, ...]:
    """The element under a pointer at page point ``(x, y)`` and the elements its events bubble through.

    The first item is the topmost element whose ``pointer-events`` take the point; inside a ``<use>`` the
    chain passes through the shown elements, then the ``<use>`` and its ancestors. With nothing there,
    events go to the root.
    """
    from ...model.transform.matrix import IDENTITY

    for child in _elements(root):
        found = _walk(child, IDENTITY, (child, root), x, y, 0)
        if found is not None:
            return found
    return (root,)
