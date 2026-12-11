"""
A layout's size: padding, fixed and limited width and height, aspect ratio, clipping and measuring.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ._constants import MEASURES
from ._lengths import edges, relative, resolve
from ._pass import open_pass
from ._sizing import clamp

if TYPE_CHECKING:
    from ...types import LayoutLength, LayoutMeasure, PaddingLike
from ._layout_state import LayoutState

__all__ = ['LayoutSizing']

def _limit(value: LayoutLength | None) -> LayoutLength | None:
    if value is not None:
        resolve(value, reference=0.0)
    return value


class LayoutSizing(LayoutState):
    """The size options of :class:`Layout`."""

    @property
    def padding(self) -> PaddingLike:
        """Space inside the edges: one length, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> box = svg.VStack(svg.rect(0, 0, 10, 10))
        >>> box.padding = (2, 4)
        >>> box.bbox.width
        18.0
        """
        return self._padding

    @padding.setter
    def padding(self, value: PaddingLike) -> None:
        edges(value)
        self._padding = value

    @property
    def width(self) -> LayoutLength | None:
        """Fixed outer width, or None to fit the content.

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 10, 10))
        >>> row.width = 50
        >>> row.bbox.width
        50.0
        """
        return self._width

    @width.setter
    def width(self, value: LayoutLength | None) -> None:
        self._width = value

    @property
    def height(self) -> LayoutLength | None:
        """Fixed outer height, or None to fit the content.

        Examples
        --------
        >>> import svgwriter as svg
        >>> column = svg.VStack(svg.rect(0, 0, 10, 10), height=40)
        >>> column.bbox.height
        40.0
        """
        return self._height

    @height.setter
    def height(self, value: LayoutLength | None) -> None:
        self._height = value

    @property
    def min_width(self) -> LayoutLength | None:
        """Smallest outer width, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 10, 10), min_width=30)
        >>> row.bbox.width
        30.0
        """
        return self._min_width

    @min_width.setter
    def min_width(self, value: LayoutLength | None) -> None:
        self._min_width = _limit(value)

    @property
    def max_width(self) -> LayoutLength | None:
        """Largest outer width, or None; text blocks inside wrap to fit.

        Examples
        --------
        >>> import svgwriter as svg
        >>> row = svg.HStack(svg.rect(0, 0, 50, 10), max_width=30)
        >>> row.bbox.width
        30.0
        """
        return self._max_width

    @max_width.setter
    def max_width(self, value: LayoutLength | None) -> None:
        self._max_width = _limit(value)

    @property
    def min_height(self) -> LayoutLength | None:
        """Smallest outer height, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 10, 10), min_height=25).bbox.height
        25.0
        """
        return self._min_height

    @min_height.setter
    def min_height(self, value: LayoutLength | None) -> None:
        self._min_height = _limit(value)

    @property
    def max_height(self) -> LayoutLength | None:
        """Largest outer height, or None.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.VStack(svg.rect(0, 0, 10, 40), max_height=25).bbox.height
        25.0
        """
        return self._max_height

    @max_height.setter
    def max_height(self, value: LayoutLength | None) -> None:
        self._max_height = _limit(value)

    @property
    def aspect_ratio(self) -> float | None:
        """Width divided by height, or None for no ratio.

        Examples
        --------
        >>> import svgwriter as svg
        >>> tile = svg.VStack(svg.rect(0, 0, 10, 10), width=40, aspect_ratio=2)
        >>> tile.bbox.height
        20.0
        """
        return self._aspect_ratio

    @aspect_ratio.setter
    def aspect_ratio(self, value: float | None) -> None:
        if value is not None and not value > 0:
            raise ValueError(f"an aspect ratio must be positive, got {value}")
        self._aspect_ratio = None if value is None else float(value)

    @property
    def clipped(self) -> bool:
        """Whether the content is clipped to the layout's box (the `clip` argument).

        Examples
        --------
        >>> import svgwriter as svg
        >>> window = svg.VStack(svg.rect(0, 0, 50, 50), width=20, height=20, clip=True)
        >>> window.clipped, window.visual_bbox.width
        (True, 20.0)
        """
        return self._clip

    @clipped.setter
    def clipped(self, value: bool) -> None:
        self._clip = bool(value)
        if not value and self._clip_box is not None:
            region = self.clip_region
            if region is not None and any(child is self._clip_box for child in region.children):
                self.unclip()
            self._clip_box = None

    @property
    def _limits(self) -> tuple[tuple[LayoutLength | None, LayoutLength | None],
                               tuple[LayoutLength | None, LayoutLength | None]]:
        return (self._min_width, self._max_width), (self._min_height, self._max_height)

    @property
    def _reference(self) -> tuple[float | None, float | None]:
        return self._referred

    @_reference.setter
    def _reference(self, value: tuple[float | None, float | None]) -> None:
        if value != self._referred:
            self._referred = value
            done = open_pass.get()
            if done is not None:
                done.pop(id(self), None)

    @property
    def measure(self) -> LayoutMeasure:
        """The box children take up: ``"visual"`` (stroke and effects included) or ``"geometry"``.

        With ``"visual"`` (the default) an effect on a child, such as a glow on a label, grows
        this layout by the effect's reach; ``"geometry"`` keeps the layout at its children's
        geometric size and lets the effect paint over the padding.

        Examples
        --------
        >>> import svgwriter as svg
        >>> ringed = svg.rect(0, 0, 10, 10, stroke="black", stroke_width=2)
        >>> row = svg.HStack(ringed, svg.rect(0, 0, 10, 10))
        >>> row[1].bbox.x
        12.0
        >>> row.measure = "geometry"
        >>> row[1].bbox.x
        10.0
        """
        return self._measure

    @measure.setter
    def measure(self, value: LayoutMeasure) -> None:
        from ._stack import check_choice

        self._measure: LayoutMeasure = check_choice(value, MEASURES, "measure")

    @property
    def _stretch(self) -> tuple[float | None, float | None]:
        return self._stretched

    @_stretch.setter
    def _stretch(self, value: tuple[float | None, float | None]) -> None:
        if value != self._stretched:
            self._stretched = value
            done = open_pass.get()
            if done is not None:
                done.pop(id(self), None)

    def _bounds(self, axis: int, reference: float | None, scale: float) -> tuple[float, float] | None:
        low, high = self._limits[axis]
        if low is None and high is None:
            return None
        lowest = relative(low, scale, reference) or 0.0
        highest = relative(high, scale, reference)
        return lowest, float("inf") if highest is None else max(highest, lowest)

    def _constrain_outer(self, outer: list[float | None],
                         bounds: list[tuple[float, float] | None]) -> list[float | None]:
        sides: list[float | None] = []
        for side, limit in zip(outer, bounds, strict=True):
            sides.append(side if side is None or limit is None else clamp(side, limit))
        ratio = self._aspect_ratio
        if ratio is not None and (sides[0] is None) != (sides[1] is None):
            if sides[0] is not None:
                sides[1] = sides[0] / ratio
            elif sides[1] is not None:
                sides[0] = sides[1] * ratio
        return sides

    def _constrain_fit(self, size: list[float], outer: list[float | None],
                       bounds: list[tuple[float, float] | None]) -> list[float]:
        fitted = []
        for side, given, limit in zip(size, outer, bounds, strict=True):
            fitted.append(side if given is not None or limit is None else clamp(side, limit))
        ratio = self._aspect_ratio
        if ratio is not None and outer == [None, None]:
            width = max(fitted[0], fitted[1] * ratio)
            if bounds[0] is not None:
                width = clamp(width, bounds[0])
            fitted = [width, width / ratio]
        return fitted
