"""
The debug overlay of a layout: every nested layout's content box, padding, gaps and size, drawn on top.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._numbers import format_number
from ..elements import Group, Path, Rect, Text, Title
from ..elements.core import Element
from ..pathdata.data import BBox
from ..transform.matrix import Matrix
from ._constants import DEBUG_CLASS, DEBUG_COLORS, DEBUG_FONT_SIZE, DEBUG_OPACITY, TOLERANCE, TRACKS
from ._lengths import Edges
from ._pins import pin_points
from ._spacer import Spacer

if TYPE_CHECKING:
    from ._grid import Grid
    from ._layout import Layout
    from ._stack import Stack

__all__ = ["overlay"]


def _size(width: float, height: float) -> str:
    return f"{format_number(width, 2)}×{format_number(height, 2)}"


def _rect(box: BBox, kind: str, title: str) -> Rect:
    shape = Rect(box.x, box.y, box.width, box.height, fill=DEBUG_COLORS[kind], fill_opacity=DEBUG_OPACITY)
    shape.append(Title(title))
    return shape


def _label(text: str, x: float, y: float, scale: float) -> Text:
    return Text(text, x=x, y=y, font_size=DEBUG_FONT_SIZE * scale, font_family="monospace",
                fill=DEBUG_COLORS["outline"], dominant_baseline="hanging")


def _sides(pad: Edges) -> str:
    return " ".join(format_number(side, 2) for side in (pad.top, pad.right, pad.bottom, pad.left))


def _layer(layout: Layout, labels: bool) -> Group:
    """The overlay of one layout, in its own coordinates."""
    width, height = layout._size
    pad, scale = layout._edges(), layout._scale
    inner = BBox(pad.left, pad.top, max(width - pad.horizontal, 0.0), max(height - pad.vertical, 0.0))
    name = type(layout).__name__
    layer = Group()
    if pad.horizontal or pad.vertical:
        ring = Path(f"M0 0H{format_number(width)}V{format_number(height)}H0Z"
                    f"M{format_number(inner.x)} {format_number(inner.y)}h{format_number(inner.width)}"
                    f"v{format_number(inner.height)}h{format_number(-inner.width)}Z",
                    fill=DEBUG_COLORS["padding"], fill_opacity=DEBUG_OPACITY, fill_rule="evenodd")
        ring.append(Title(f"{name} padding {_sides(pad)}"))
        layer.append(ring)
    layer.append(_rect(inner, "content", f"{name} content {_size(inner.width, inner.height)}"))
    for gap in _gaps(layout, inner):
        layer.append(_rect(gap, "gap", f"{name} gap {_size(gap.width, gap.height)}"))
        if labels:
            along = gap.width if gap.height >= inner.height - TOLERANCE else gap.height
            layer.append(_label(format_number(along, 2), gap.x, gap.y, scale))
    layer.append(Rect(0, 0, width, height, fill="none", stroke=DEBUG_COLORS["outline"], stroke_width=0.5 * scale))
    if labels:
        layer.append(_label(f"{name} {_size(width, height)}", 1 * scale, 1 * scale, scale))
    return layer


def _stack_gaps(stack: Stack, inner: BBox) -> list[BBox]:
    main = stack.axis
    boxes = sorted((stack.box_of(child) for child in stack.slots
                    if not isinstance(child, Spacer) and pin_points(child) is None), key=lambda box: (box.x, box.y)[main])
    gaps = []
    for before, after in zip(boxes, boxes[1:], strict=False):
        start = (before.x + before.width, before.y + before.height)[main]
        end = (after.x, after.y)[main]
        if end - start > TOLERANCE:
            gaps.append(BBox(start, inner.y, end - start, inner.height) if main == 0
                        else BBox(inner.x, start, inner.width, end - start))
    return gaps


def _grid_gaps(grid: Grid, inner: BBox) -> list[BBox]:
    tracks = grid.__dict__.get(TRACKS)
    if tracks is None:
        return []
    starts, sizes = tracks
    gaps = []
    for axis in (0, 1):
        for index in range(len(sizes[axis]) - 1):
            start = starts[axis][index] + sizes[axis][index]
            size = starts[axis][index + 1] - start
            if size > TOLERANCE:
                gaps.append(BBox(start, inner.y, size, inner.height) if axis == 0
                            else BBox(inner.x, start, inner.width, size))
    return gaps


def _gaps(layout: Layout, inner: BBox) -> list[BBox]:
    from ._grid import Grid
    from ._stack import Stack

    if isinstance(layout, Stack):
        return _stack_gaps(layout, inner)
    if isinstance(layout, Grid):
        return _grid_gaps(layout, inner)
    return []


def _nested(element: Element) -> list[Element]:
    from ._layout import Layout

    found: list[Element] = []
    for child in element.children:
        if isinstance(child, Element):
            if isinstance(child, Layout):
                found.append(child)
            found.extend(_nested(child))
    return found


def overlay(layout: Layout, labels: bool = True) -> Group:
    """Draw *layout* and every layout inside it as a debug overlay, in the layout's parent coordinates.

    Parameters
    ----------
    layout : Layout
        The layout to show.
    labels : bool, optional
        Write each box's type and size, and each gap's size. Defaults to True.

    Returns
    -------
    Group
        A new group, attached nowhere.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.model.layout._debug import overlay
    >>> row = svg.HStack(svg.rect(0, 0, 10, 10), svg.rect(0, 0, 10, 10), gap=4, padding=2)
    >>> view = overlay(row, labels=False)
    >>> view.classes, view.bbox, len(view[0])
    (['svgwriter-debug'], BBox(x=0.0, y=0.0, width=28.0, height=14.0), 4)
    """
    layout.settle()
    view = Group(class_=DEBUG_CLASS, pointer_events="none")
    for item in [layout, *_nested(layout)]:
        matrix: Matrix = item.matrix
        parent = item.parent
        while item is not layout and parent is not None and parent is not layout:
            matrix = parent.matrix @ matrix
            parent = parent.parent
        if item is not layout:
            matrix = layout.matrix @ matrix
        layer = _layer(item, labels)  # type: ignore[arg-type]
        layer.matrix = matrix
        view.append(layer)
    return view
