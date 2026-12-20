"""
``paint-order`` made drawable: shapes whose stroke goes under their fill become a stroke layer and a fill layer.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._constants import NONE, PAINT_ORDER, PAINT_ORDER_DEFAULT, PAINT_ORDER_GROUP

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["stroke_first", "stroke_under_fill"]


def _order(element: Element) -> list[str]:
    """The computed ``paint-order`` of *element* (it inherits), completed with the parts it leaves out."""
    node: Element | None = element
    while node is not None:
        value = node.attributes.get(PAINT_ORDER)
        if value is not None and str(value).strip() != "inherit":
            listed = [part for part in str(value).split() if part in PAINT_ORDER_DEFAULT]
            return listed + [part for part in PAINT_ORDER_DEFAULT if part not in listed]
        node = node.parent
    return list(PAINT_ORDER_DEFAULT)


def stroke_first(element: Element) -> bool:
    """Whether the ``paint-order`` of *element*, set on it or inherited, paints the stroke before the fill.

    Parameters
    ----------
    element : Element
        A shape or text.

    Returns
    -------
    bool
        True when the stroke goes under the fill.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._paint_order import stroke_first
    >>> stroke_first(svg.Text("a", attributes={"paint-order": "stroke"})), stroke_first(svg.Text("a"))
    (True, False)
    """
    order = _order(element)
    return order.index("stroke") < order.index("fill")


def stroke_under_fill(root: Element) -> None:
    """Split every stroked shape whose ``paint-order`` paints the stroke first into two layers.

    Skia's SVG renderer always paints the fill first. A shape that asks for its stroke first
    becomes a ``<g>`` (carrying its transform, opacity, clip, mask and filter, so they apply to
    both layers at once) holding a stroke-only copy under a fill-only copy. Run it after markers
    are expanded, which draws them after the shape as the default order does.

    Parameters
    ----------
    root : Element
        A render copy; it is changed in place.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._paint_order import stroke_under_fill
    >>> group = svg.group(svg.Rect(width=4, height=4, fill="gold", stroke="black", attributes={"paint-order": "stroke"}))
    >>> stroke_under_fill(group)
    >>> [(e.get("fill"), e.get("stroke")) for e in group[0]]
    [('none', 'black'), ('gold', 'none')]
    """
    from ...model.attributes.cascade import computed
    from ...model.elements import Group, PathOperand

    for shape in [e for e in root.iter() if isinstance(e, PathOperand)]:
        parent = shape.parent
        order = _order(shape)
        if (parent is None or order.index("stroke") > order.index("fill")
                or str(computed(shape, "stroke", NONE, [])).strip() == NONE
                or str(computed(shape, "fill", "black", [])).strip() == NONE):
            continue
        group = Group()
        for name in PAINT_ORDER_GROUP:
            if name in shape.attributes:
                group.attributes[name] = shape.attributes.pop(name)
        shape.attributes.pop(PAINT_ORDER, None)
        under, over = shape.clone(), shape.clone()
        under.attributes["fill"] = NONE
        over.attributes["stroke"] = NONE
        group.add(under)
        group.add(over)
        index = parent.children.index(shape)
        parent.remove(shape)
        parent.insert(index, group)
