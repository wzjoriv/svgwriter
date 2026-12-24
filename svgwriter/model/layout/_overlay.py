"""
``Overlay``: children layered in one padded box, each aligned within it; with one child, the card around it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from ..._internal._component import component
from ..elements.core import Element
from ._constants import BOX_ALIGN, POINTS
from ._layout import Layout
from ._lengths import is_percent
from ._measure import _child_bbox, move
from ._pins import point_name
from ._sizing import constrain, prepare
from ._spacer import Spacer

if TYPE_CHECKING:
    from ...document import Document
    from ...types import Child

__all__ = ["Overlay"]


def _relative(child: Element) -> tuple[bool, bool]:
    """Whether *child* is sized by a percentage of its parent, across and down."""
    if not isinstance(child, Layout):
        return False, False
    return is_percent(child._width), is_percent(child._height)


@component("overlay")
class Overlay(Layout):
    """Children on top of each other, later ones painted over earlier ones, aligned within the box.

    The box is as large as its largest child (plus padding) unless `width` or `height` fix
    it; see :class:`Layout` for `padding`, the size options, `clip` and the box parameters.

    Parameters
    ----------
    *children : Element
        The content, bottom first.
    align : str, optional
        Where each child sits in the box: ``"top_left"``, ``"top"``, ``"top_right"``,
        ``"left"``, ``"center"``, ``"right"``, ``"bottom_left"``, ``"bottom"`` or
        ``"bottom_right"``, or any other :meth:`BBox.point <svgwriter.BBox.point>` name (``"top_center"``;
        hyphens work too). Defaults to ``"center"``.
    **kwargs
        `padding`, `width`, `height`, the box parameters (`fill`, `stroke`, `stroke_width`, `corner_radius`, `shadow`) and ``<g>`` attributes.

    See Also
    --------
    Layout.pin : Float a child on a corner or edge of the box instead.

    Notes
    -----
    With one child an overlay is the card around it: ``svg.Overlay(logo, padding=6, fill="white", corner_radius=4)``
    fits its :attr:`~Layout.box` to the child plus padding, and fits it again when the child changes.

    A child layout with ``width="100%"`` (or `height`) fills the box; in a box sized by its content,
    percentages refer to the largest of the other children.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dot = svg.rect(0, 0, 10, 10)
    >>> tag = svg.Overlay(svg.rect(0, 0, 60, 30, rx=6), dot, svg.text("Sale", font_size=12))
    >>> tag.bbox.width, dot.bbox.center
    (60.0, Point(x=30.0, y=15.0))
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {"align": ("align_items", BOX_ALIGN)}

    def __init__(self, *children: Child | Document, align: str = BOX_ALIGN, **kwargs: Any) -> None:
        self.align_items = align
        super().__init__(*children, **kwargs)

    @property
    def align_items(self) -> str:
        """Where the children sit in the box (the `align` argument), a point such as ``"top_right"``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.rect(0, 0, 4, 4)
        >>> stack = svg.Overlay(svg.rect(0, 0, 20, 20), dot)
        >>> stack.align_items = "bottom_right"
        >>> dot.bbox.x, dot.bbox.y
        (16.0, 16.0)
        """
        return self._align

    @align_items.setter
    def align_items(self, value: str) -> None:
        self._align = point_name(value)

    def arrange(self, children: list[Element], width: float | None, height: float | None) -> tuple[float, float]:
        """Place the children in the content box and return its size (see :meth:`Layout.arrange`)."""
        pad, scale = self._pad, self._scale
        measure = self.sizing
        placed = []
        for child in children:
            if isinstance(child, Spacer):
                continue
            prepare(child, (width, height))
            box = _child_bbox(child, measure)
            if box is not None:
                placed.append((child, constrain(child, box, (width, height), scale, measure, (width, height))))
        relative = [_relative(child) for child, _ in placed]
        sized = [box for (_, box), shares in zip(placed, relative, strict=True) if shares != (True, True)] or             [box for _, box in placed]
        across = width if width is not None else max((box.width for box in sized), default=0.0)
        down = height if height is not None else max((box.height for box in sized), default=0.0)
        reference = (across, down)
        for index, ((child, _), shares) in enumerate(zip(placed, relative, strict=True)):
            if (width is None and shares[0]) or (height is None and shares[1]):
                prepare(child, reference)
                measured = _child_bbox(child, measure)
                if measured is not None:
                    placed[index] = (child, constrain(child, measured, reference, scale, measure, reference))
        fx, fy = POINTS[self._align]
        for child, box in placed:
            move(child, box, pad.left + (across - box.width) * fx, pad.top + (down - box.height) * fy)
        return across, down
