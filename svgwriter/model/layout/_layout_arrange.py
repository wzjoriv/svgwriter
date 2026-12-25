"""
Arranging a layout: the abstract `arrange()` hook and the pass that sizes the layout around it.
"""

from __future__ import annotations

import inspect
from abc import abstractmethod
from typing import Any

from ..._internal._generation import arranged, generation
from ..._internal._typing import Self
from ..elements.core import Element
from ._constants import TOLERANCE
from ._layout_children import LayoutChildren
from ._layout_state import LayoutState
from ._lengths import Edges, edges, relative, resolve, user_scale
from ._measure import _child_bbox, move
from ._overflow import check_overflow
from ._pass import current, layout_pass, open_pass
from ._pins import PIN, pin_points
from ._sizing import constrain, prepare

__all__ = ['LayoutArranging']

_ABSTRACT: dict[type, tuple[str, ...]] = {}
"""Each layout class's methods still abstract, filled on first instantiation."""


def _abstract(cls: type) -> tuple[str, ...]:
    try:
        return _ABSTRACT[cls]
    except KeyError:
        pass
    names = {name for klass in cls.__mro__ for name, value in vars(klass).items()
             if getattr(value, "__isabstractmethod__", False)}
    found = tuple(sorted(name for name in names if getattr(getattr(cls, name, None), "__isabstractmethod__", False)))
    _ABSTRACT[cls] = found
    return found


class LayoutArranging(LayoutChildren):
    """How :class:`Layout` arranges."""

    @abstractmethod
    def arrange(self, children: list[Element], width: float | None, height: float | None) -> tuple[float, float]:
        """Place *children* in the content box and return the content's width and height.

        Every layout defines it; the layout calls it whenever it arranges (lazily, before measuring or
        output), then adds the padding, sizes the :attr:`box` and places pinned children. Measure a child
        with :meth:`box_of` and move it with :meth:`put`.

        Parameters
        ----------
        children : list of Element
            The flowing children in layout order (:attr:`slots` without the pinned ones).
        width, height : float or None
            The content box's size when the layout's size fixes it (or a parent stretches it), else None:
            the content decides.

        Returns
        -------
        (float, float)
            The content's width and height (the given ones where fixed).

        Examples
        --------
        >>> import svgwriter as svg
        >>> class Row(svg.Layout):
        ...     def arrange(self, children, width, height):
        ...         x = 0.0
        ...         for child in children:
        ...             self.put(child, x=x, y=0)
        ...             x += self.box_of(child).width
        ...         return x, max((self.box_of(child).height for child in children), default=0.0)
        >>> Row(svg.rect(0, 0, 4, 2), svg.rect(0, 0, 6, 3)).bbox
        BBox(x=0.0, y=0.0, width=10.0, height=3.0)
        """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        arrange = vars(cls).get("arrange")
        if not inspect.isfunction(arrange):
            return
        try:
            inspect.signature(arrange).bind(None, [], None, None)
        except TypeError:
            raise TypeError(f"{cls.__name__}.arrange{inspect.signature(arrange)} has the wrong signature; write "
                            "def arrange(self, children, width, height), which places the children and returns "
                            "the content's width and height") from None

    def __new__(cls, *args: Any, **kwargs: Any) -> Self:
        missing = _abstract(cls)
        if missing:
            listed = ", ".join(f"{name}()" for name in missing)
            raise TypeError(f"{cls.__name__} can't be made: it doesn't define {listed}. A layout defines "
                            "arrange(self, children, width, height), which places the children and returns the "
                            "content's width and height")
        return super().__new__(cls)

    def settle(self) -> Self:
        """Arrange the children now (it also happens on its own before any measuring or output).

        Returns
        -------
        Layout
            This layout.

        See Also
        --------
        svgwriter.ops.settle : Arrange every layout in a tree.

        Examples
        --------
        >>> import svgwriter as svg
        >>> a, b = svg.rect(0, 0, 10, 4), svg.rect(0, 0, 10, 4)
        >>> _ = svg.HStack(a, b, gap=2).settle()
        >>> b.matrix.map(0, 0)
        Point(x=12.0, y=0.0)
        """
        if self._arranging or current(self._stamp):
            return self
        if open_pass.get() is None:
            top: Element = self
            while top.parent is not None and top.parent._arranges_children:
                top = top.parent
            if top is not self:
                with layout_pass():
                    top.settle()  # type: ignore[attr-defined]
                    return self.settle()
        with layout_pass() as done:
            if done.get(id(self)) is self:
                return self
            if done.depth == 0 and done.last is not generation():
                done.clean = False  # something besides arranging changed the tree inside the pass
            done.depth += 1
            object.__setattr__(self, "_arranging", True)
            try:
                self._arrange_now()
            finally:
                object.__setattr__(self, "_arranging", False)
                done.depth -= 1
                if not done.depth:
                    done.last = generation()
            done[id(self)] = self
        return self

    def _arrange_now(self) -> None:
        scale = user_scale(self)
        pad = edges(self._padding, scale)
        reference = self._referred
        outer = [self._stretched[axis] if self._stretched[axis] is not None
                 else relative(fixed, scale, reference[axis])
                 for axis, fixed in enumerate((self._width, self._height))]
        bounds = [self._bounds(axis, reference[axis], scale) for axis in (0, 1)]
        constrained = bounds != [None, None] or self._aspect_ratio is not None
        if constrained:
            outer = self._constrain_outer(outer, bounds)
        self._place_box()
        box = self._box_child
        items = self.slots
        flowing = [child for child in items if pin_points(child) is None]
        content = self._lay_out(flowing, outer, pad, scale)
        size = [outer[0] if outer[0] is not None else content[0] + pad.horizontal,
                outer[1] if outer[1] is not None else content[1] + pad.vertical]
        if constrained and None in outer:
            size = self._refit(flowing, size, outer, bounds, pad, scale)
        arranged(self, "_size", (size[0], size[1]))
        if box is not None:
            self._fit_box(box)
        if len(flowing) != len(items):
            self._place_pinned([child for child in items if pin_points(child) is not None], pad, scale)
        check_overflow(self)
        if self._clip:
            self._clip_to_box()
        for child in items:
            if isinstance(child, LayoutState):
                child.settle()

    def _refit(self, flowing: list[Element], size: list[float], outer: list[float | None],
               bounds: list[Any], pad: Edges, scale: float) -> list[float]:
        """The size within the limits, laying out again when a limit changed it.

        Only the sides a limit changed are fixed for the second pass, so wrapped text that grows taller at a
        narrower width still sizes the free side.
        """
        fitted = self._constrain_fit(size, outer, bounds)
        moved = [abs(a - b) > TOLERANCE for a, b in zip(fitted, size, strict=True)]
        if not any(moved):
            return size
        if self._aspect_ratio is not None:
            self._lay_out(flowing, [fitted[0], fitted[1]], pad, scale)
            return fitted
        tried = [fitted[axis] if outer[axis] is not None or moved[axis] else None for axis in (0, 1)]
        content = self._lay_out(flowing, tried, pad, scale)
        grown = [side if side is not None else content[axis] + (pad.horizontal, pad.vertical)[axis]
                 for axis, side in enumerate(tried)]
        again = self._constrain_fit(grown, tried, bounds)
        if any(abs(a - b) > TOLERANCE for a, b in zip(again, grown, strict=True)):
            self._lay_out(flowing, [again[0], again[1]], pad, scale)
            return again
        return grown

    def _lay_out(self, items: list[Element], outer: list[float | None], pad: Edges,
                 scale: float) -> tuple[float, float]:
        inner = [None if side is None else max(side - extra, 0.0)
                 for side, extra in zip(outer, (pad.horizontal, pad.vertical), strict=True)]
        object.__setattr__(self, "_pad", pad)
        object.__setattr__(self, "_scale", scale)
        width, height = self.arrange(items, inner[0], inner[1])
        return float(width), float(height)

    def _place_pinned(self, pinned: list[Element], pad: Edges, scale: float) -> None:
        width, height = self._size
        inner = (max(width - pad.horizontal, 0.0), max(height - pad.vertical, 0.0))
        measure = self.sizing
        for child in pinned:
            prepare(child, (inner[0], inner[1]))
            box = _child_bbox(child, measure)
            if box is None:
                continue
            box = constrain(child, box, (inner[0], inner[1]), scale, measure)
            points = pin_points(child)
            if points is None:
                continue
            (cx, cy), (px, py) = points
            shift = child.__dict__[PIN][2]
            dx, dy = resolve(shift[0], scale, width), resolve(shift[1], scale, height)
            move(child, box, px * width - cx * box.width + dx, py * height - cy * box.height + dy)
