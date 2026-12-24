"""
Measuring a compact batch: item anchors and boxes, and the batch's bounding box, without expanding it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..._internal._boxes import measured_box
from ..._internal._lazy import lazy_numpy
from ..pathdata.data import BBox, PathData
from ._constants import HALF
from ._kinds import INSTANCES, TEXTS, Geometry

if TYPE_CHECKING:
    import numpy as np

    from ..elements.core import Element
    from ._kinds import Kind
else:
    np = lazy_numpy(globals())

__all__ = ["ItemMeasures"]


class ItemMeasures:
    """Anchors, boxes and bounds of a batch's items; mixed into :class:`~svgwriter.model.batch.Batch`."""

    __slots__ = ()

    _kind: Kind
    _count: int
    _columns: dict[str, np.ndarray] | None
    _points: np.ndarray | None
    _offsets: np.ndarray | None
    _pick: np.ndarray | None
    shape: Element | None
    shapes: list[Element]

    def _shape_anchor(self, shape: Element | None = None) -> tuple[float, float]:
        position = getattr(shape if shape is not None else self.shape, "position", None)
        return (float(position.x), float(position.y)) if position is not None else (0.0, 0.0)

    def _per_shape(self, table: np.ndarray) -> np.ndarray:
        """Rows of *table* (one per shape) for each item of an instance batch, by its picked shape."""
        pick = self._pick
        return table[pick] if pick is not None else np.broadcast_to(table[0], (self._count, *table.shape[1:]))

    def _shape_anchors(self) -> np.ndarray:
        """Each instance's anchor: the anchor of the shape it places."""
        return self._per_shape(np.array([self._shape_anchor(shape) for shape in self.shapes]))

    def _geometry(self) -> Geometry:
        assert self._columns is not None
        return Geometry(self._columns, self._points, self._offsets)

    def _anchors(self) -> np.ndarray:
        """Each item's pivot before its transform: its box center, a text's ``(x, y)``, an instance's shape anchor."""
        if self._kind is TEXTS:
            assert self._columns is not None
            return np.stack([self._columns["x"], self._columns["y"]], axis=1)
        if self._kind is INSTANCES:
            return self._shape_anchors()
        assert self._kind.boxes is not None
        boxes = self._kind.boxes(self._geometry())
        return np.stack([(boxes[:, 0] + boxes[:, 2]) * HALF, (boxes[:, 1] + boxes[:, 3]) * HALF], axis=1)

    def _item_boxes(self) -> np.ndarray | None:
        if self._kind.boxes is not None:
            return self._kind.boxes(self._geometry())
        found = [measured_box(getattr(shape, "bbox", None)) for shape in self.shapes] if self._kind is INSTANCES else []
        boxes = [box for box in found if box is not None]
        if not boxes or len(boxes) < len(found):
            return None
        return self._per_shape(np.array([[box.x, box.y, box.x + box.width, box.y + box.height] for box in boxes]))

    def _local_bbox(self) -> BBox | None:
        """Box around every item, each item's box carried through its own transform.

        Returns
        -------
        BBox or None
            The union, or None when empty.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.circles([0, 10], [0, 5], 1).local_bbox
        BBox(x=-1.0, y=-1.0, width=12.0, height=7.0)
        """
        if self._columns is None or self._count == 0:
            return super()._local_bbox()  # type: ignore[misc, no-any-return]
        boxes = self._item_boxes()
        if boxes is None:
            return measured_box(self.clone().expand().local_bbox)  # type: ignore[attr-defined]
        m = self._matrices()  # type: ignore[attr-defined]
        xs = np.stack([boxes[:, 0], boxes[:, 2], boxes[:, 2], boxes[:, 0]], axis=1)
        ys = np.stack([boxes[:, 1], boxes[:, 1], boxes[:, 3], boxes[:, 3]], axis=1)
        px = m[:, :1] * xs + m[:, 2:3] * ys + m[:, 4:5]
        py = m[:, 1:2] * xs + m[:, 3:4] * ys + m[:, 5:6]
        x0, y0, x1, y1 = float(px.min()), float(py.min()), float(px.max()), float(py.max())
        return BBox(x0, y0, x1 - x0, y1 - y0)

    def local_outline(self) -> PathData:
        """Union of every item's outline (measured on an expanded copy).

        Returns
        -------
        PathData
            The combined outline.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.rects([0, 10], 0, 5, 5).local_outline().bbox
        BBox(x=0.0, y=0.0, width=15.0, height=5.0)
        """
        if self._columns is not None:
            return self.clone().expand().local_outline()  # type: ignore[attr-defined, no-any-return]
        return super().local_outline()  # type: ignore[misc, no-any-return]
