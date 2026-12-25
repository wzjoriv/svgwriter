"""
A layout's measured boxes: its layout box, painted box and outline, and copying it.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

from ..._internal._boxes import measured_box
from ..elements.core import Element
from ..pathdata.data import BBox, PathData
from ._pass import layout_pass, open_pass
from ._pins import pin_points

if TYPE_CHECKING:
    pass
from ._layout_arrange import LayoutArranging
from ._layout_state import LayoutState

__all__ = ['LayoutBounds']


class LayoutBounds(LayoutArranging):
    """The boxes of :class:`Layout`."""

    @property
    def visual_bbox(self) -> BBox:
        """Bounding box of what is painted, in parent coordinates, leaving out pinned children.

        A layout that is :attr:`clipped` paints only inside its box. Pinned children float over
        the layout without changing its size, so its parent leaves no room for them.

        Returns
        -------
        BBox
            The box.

        Examples
        --------
        >>> import svgwriter as svg
        >>> badge = svg.circle(0, 0, 5)
        >>> card = svg.VStack(svg.rect(0, 0, 40, 20), badge)
        >>> _ = card.pin(badge, ("center", "top_right"))
        >>> card.visual_bbox
        BBox(x=0.0, y=0.0, width=40.0, height=20.0)
        """
        return super().visual_bbox

    def _visual_bbox(self) -> BBox | None:
        with self._held():
            return self._painted_box((False, False))

    def _layout_bbox(self) -> BBox | None:
        """The box a parent layout gives this layout: :attr:`visual_bbox`, held to the layout's own
        box on the axes its box or fixed size bounds, so children's effects paint outside."""
        with self._held():
            return self._painted_box(self._held_axes())

    def _held_axes(self) -> tuple[bool, bool]:
        """Axes on which the layout's own box (with its :attr:`box`'s painting) bounds it in a parent layout:
        both with a box, else the fixed sides."""
        if self._drawn_box is not None:
            return True, True
        return self._width is not None, self._height is not None

    def _painted_box(self, held: tuple[bool, bool]) -> BBox | None:
        if not any(held) and not self._clip and not self._line_boxes and not any(
                isinstance(child, Element) and pin_points(child) is not None for child in self.children):
            return super()._visual_bbox()
        from ..._internal._visual import clipped_box, filter_box

        geometry = self._local_bbox()
        painted = geometry
        if not self._clip:
            for child in self.children:
                if not isinstance(child, Element) or pin_points(child) is not None or (
                        self._line_boxes and child.tag == "text"):
                    continue
                part = getattr(child, "visual_bbox", None)
                if part is not None:
                    painted = painted.union(part)
            if any(held):
                own = geometry
                for drawn in (self._box_paint(), self._border.visual_bbox if self._border is not None else None):
                    if drawn is not None:
                        own = own.union(drawn)    # the box's own stroke and effects still count
                if held[0]:
                    painted = BBox(own.x, painted.y, own.width, painted.height)
                if held[1]:
                    painted = BBox(painted.x, own.y, painted.width, own.height)
        box = clipped_box(self, filter_box(self, geometry, painted))
        if box is None:
            return None
        m = self.matrix
        if m.is_identity:
            return box
        corners = [(box.x, box.y), (box.x + box.width, box.y), (box.x, box.y + box.height),
                   (box.x + box.width, box.y + box.height)]
        return BBox.from_points(m.map(*p) for p in corners)

    def _box_paint(self) -> BBox | None:
        """What the layout's :attr:`box` paints in its coordinates, stroke and effects included; a parent
        layout gives the layout room for it."""
        box = self._drawn_box
        return measured_box(box.visual_bbox) if box is not None else None

    def _local_bbox(self) -> BBox:
        """The layout's box: its local origin to its outer size.

        Returns
        -------
        BBox
            ``(0, 0, width, height)`` after arranging.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.HStack(svg.rect(0, 0, 10, 4), svg.rect(0, 0, 6, 8), padding=1).local_bbox
        BBox(x=0.0, y=0.0, width=18.0, height=10.0)
        """
        self.settle()
        return BBox(0.0, 0.0, *self._size)

    def local_outline(self) -> PathData:
        """Union of the arranged children's outlines.

        Returns
        -------
        PathData
            The combined outline.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 4, 4), svg.rect(0, 0, 4, 4), gap=2).local_outline().bbox
        BBox(x=0.0, y=0.0, width=4.0, height=10.0)
        """
        with self._held():
            return super().local_outline()

    @contextmanager
    def _held(self) -> Generator[None, None, None]:
        """Arrange the whole layout tree this layout is in and keep it for the block.

        Measuring each child on its own would lay the tree out again per child (quadratic);
        inside the block every group arranges at most once.
        """
        if open_pass.get() is not None:
            self.settle()
            yield
            return
        top: Element = self
        while top.parent is not None and top.parent._arranges_children:
            top = top.parent
        with layout_pass():
            top.settle()  # type: ignore[attr-defined]
            yield

    def _duplicate(self) -> Element:
        """The deep copy behind :meth:`clone`, keeping the layout settings and the box.

        Examples
        --------
        >>> import svgwriter as svg
        >>> card = svg.VStack(svg.rect(0, 0, 10, 10), padding=2, fill="surface")
        >>> twin = card.clone()
        >>> twin.box is twin.children[0], twin.bbox == card.bbox
        (True, True)
        """
        duplicate = super()._duplicate()
        if isinstance(duplicate, LayoutState):
            for name in ("_box_child", "_border_child"):
                part = vars(self).get(name)
                if part is None:
                    continue
                index = next((i for i, child in enumerate(self.children) if child is part), None)
                setattr(duplicate, name, part._duplicate() if index is None else duplicate.children[index])
        if isinstance(duplicate, LayoutState):
            positions = {id(child): i for i, child in enumerate(self.children)}
            duplicate._slot_list()[:] = [duplicate.children[positions[id(child)]]  # type: ignore[misc]
                                         for child in self.slots]
        return duplicate
