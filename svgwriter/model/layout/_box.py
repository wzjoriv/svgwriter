"""
``Box``: children layered in one padded box, each aligned within it; with one child, the card around it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from ..elements.core import Element
from ._constants import BOX_ALIGN, POINTS
from ._frame import Frame
from ._items import constrain, options, prepare
from ._lengths import Edges, is_percent
from ._measure import _child_bbox, move
from ._stack import Spacer, check_choice

if TYPE_CHECKING:
    from ...types import Child

__all__ = ["Box"]


def _relative(child: Element) -> tuple[bool, bool]:
    """Whether *child* is sized by a percentage of its parent, across and down."""
    own = options(child)
    frame = (getattr(child, "_width", None), getattr(child, "_height", None)) if isinstance(child, Frame) else (None, None)
    return (is_percent(own.width) or is_percent(frame[0]), is_percent(own.height) or is_percent(frame[1]))


class Box(Frame, component="box"):
    """Children on top of each other, later ones painted over earlier ones, aligned within the box.

    The box is as large as its largest child (plus padding) unless `width` or `height` fix
    it; see :class:`Frame` for `padding`, the size options, `clip` and the box parameters.

    Parameters
    ----------
    *children : Element
        The content, bottom first.
    align : str, optional
        Where each child sits in the box: ``"top_left"``, ``"top"``, ``"top_right"``,
        ``"left"``, ``"center"``, ``"right"``, ``"bottom_left"``, ``"bottom"`` or
        ``"bottom_right"``. A child's own ``svg.layout.item(child, align=...)`` wins.
        Defaults to ``"center"``.
    **kwargs
        `padding`, `width`, `height`, the box parameters (`fill`, `stroke`, `stroke_width`, `radius`, `shadow`) and ``<g>`` attributes.

    See Also
    --------
    svgwriter.layout.item : Pin a child to a corner (``pin=``) or give it its own alignment.

    Notes
    -----
    With one child a box is the card around it: ``svg.Box(logo, padding=6, fill="white", radius=4)``
    fits its :attr:`~Frame.box` to the child plus padding, and fits it again when the child changes.

    ``svg.layout.item(child, width="100%", height="100%")`` makes a rect, image or layout group fill
    the box; in a box sized by its content, percentages refer to the largest of the other children.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dot = svg.rect(0, 0, 10, 10)
    >>> tag = svg.Box(svg.rect(0, 0, 60, 30, rx=6), dot, svg.text("Sale", font_size=12))
    >>> tag.bbox.width, dot.bbox.center
    (60.0, Point(x=30.0, y=15.0))
    """

    _parameters: ClassVar[dict[str, tuple[str, Any]]] = {"align": ("align_items", BOX_ALIGN)}

    def __init__(self, *children: Child, align: str = BOX_ALIGN, **kwargs: Any) -> None:
        self.align_items = align
        super().__init__(*children, **kwargs)

    @property
    def align_items(self) -> str:
        """Where the children sit in the box (the `align` argument), a point such as ``"top_right"``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.rect(0, 0, 4, 4)
        >>> stack = svg.Box(svg.rect(0, 0, 20, 20), dot)
        >>> stack.align_items = "bottom_right"
        >>> dot.bbox.x, dot.bbox.y
        (16.0, 16.0)
        """
        return self._align

    @align_items.setter
    def align_items(self, value: str) -> None:
        self._align = check_choice(value, tuple(POINTS), "align")

    def _position_items(self, items: list[Element], width: float | None, height: float | None, pad: Edges,
                        scale: float) -> tuple[float, float]:
        measure = self.measure
        placed = []
        for child in items:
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
        for child, box in placed:
            own = options(child).align
            fx, fy = POINTS[self._align if own is None else check_choice(own, tuple(POINTS), "align")]
            move(child, box, pad.left + (across - box.width) * fx, pad.top + (down - box.height) * fy)
        return across, down
