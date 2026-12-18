"""
Per-item transforms of a batch: translation, rotation, scaling, skewing and flips with numpy-broadcast arguments.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..._internal._lazy import lazy_numpy
from ..._internal._page import to_page
from ..._internal._typing import Self
from ..elements._behavior._space import SpaceMethods
from ..units.lengths import Length
from ._columns import frozen
from ._constants import IDENTITY_ROW

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import ArrayLike
else:
    np = lazy_numpy(globals())

__all__ = ["ItemTransforms", "compose"]

PER_ITEM = ("translate", "rotate", "scale", "skew", "flip_x", "flip_y")
"""The transforms a batch applies to each item on its own; the 3D ones act on the whole ``<g>``."""


def compose(outer: np.ndarray, inner: np.ndarray) -> np.ndarray:
    """``outer @ inner`` for ``(N, 6)`` stacks of ``(a, b, c, d, e, f)`` matrices."""
    oa, ob, oc, od, oe, of = outer.T
    ia, ib, ic, id_, ie, if_ = inner.T
    return np.stack([oa * ia + oc * ib, ob * ia + od * ib, oa * ic + oc * id_, ob * ic + od * id_,
                     oa * ie + oc * if_ + oe, ob * ie + od * if_ + of], axis=1)


def _about(linear: np.ndarray, pivots: np.ndarray) -> np.ndarray:
    """``translate(p) @ L @ translate(-p)`` per item, from ``(N, 4)`` linear parts and ``(N, 2)`` pivots."""
    a, b, c, d = linear.T
    px, py = pivots.T
    return np.stack([a, b, c, d, px - a * px - c * py, py - b * px - d * py], axis=1)


def _whole_batch(name: str) -> Callable[..., Any]:
    """The element's 3D transform *name*, refusing per-item arrays with a message naming the per-item verbs."""
    method = getattr(SpaceMethods, name)

    @functools.wraps(method)
    def whole(self: Any, *args: Any, **options: Any) -> Any:
        if any(np.ndim(argument) for argument in args):
            raise TypeError(f"{name}() transforms the whole batch, so it takes one value, not one per item; "
                            f"the per-item transforms are {', '.join(PER_ITEM)} (or expand the batch and "
                            f"call {name}() on each item)")
        return method(self, *args, **options)

    return whole


class ItemTransforms:
    """Translate, rotate, scale, skew and flip every item of a batch; mixed into :class:`~svgwriter.model.batch.Batch`.

    Arguments are scalars or arrays that broadcast against the items (numpy rules), so one call
    moves every item by its own amount. Each item turns and scales about its own center unless
    *about* gives pivots. The 3D transforms (``rotate_x``, ``rotate_y``, ``rotate_z``,
    ``translate_z``, ``perspective``...) act on the whole ``<g>`` about its center and take one
    value; the transform of the ``<g>`` itself is :attr:`t`.
    """

    __slots__ = ()

    def _per_item(self, value: ArrayLike) -> np.ndarray:
        count = len(self)  # type: ignore[arg-type]
        try:
            return np.broadcast_to(np.asarray(value, dtype=float), (count,))
        except ValueError as error:
            raise ValueError(f"expected a scalar or one value per item ({count}), got shape "
                             f"{np.shape(value)}") from error

    def _matrices(self) -> np.ndarray:
        current = self._matrix  # type: ignore[attr-defined]
        return current if current is not None else np.tile(IDENTITY_ROW, (len(self), 1))  # type: ignore[arg-type]

    def _lengths(self, value: Any) -> np.ndarray:
        """Per-item lengths in user units: ``svg.mm(5)`` counts in the page holding the batch now."""
        if isinstance(value, (Length, str)):
            value = to_page(value, self)  # type: ignore[arg-type]
        elif isinstance(value, (list, tuple)) and any(isinstance(v, (Length, str)) for v in value):
            value = [to_page(v, self) for v in value]  # type: ignore[arg-type]
        return self._per_item(value)

    def _pivots(self, about: tuple[ArrayLike, ArrayLike] | None) -> np.ndarray:
        if about is not None:
            return np.stack([self._lengths(about[0]), self._lengths(about[1])], axis=1)
        anchors = self._anchors()  # type: ignore[attr-defined]
        m = self._matrices()
        return np.stack([m[:, 0] * anchors[:, 0] + m[:, 2] * anchors[:, 1] + m[:, 4],
                         m[:, 1] * anchors[:, 0] + m[:, 3] * anchors[:, 1] + m[:, 5]], axis=1)

    def _apply(self, operation: np.ndarray) -> None:
        self._matrix = frozen(compose(operation, self._matrices()))

    def _each(self, method: str, *columns: np.ndarray, **options: Any) -> Self:
        for index, item in enumerate(self.items):  # type: ignore[attr-defined]
            getattr(item, method)(*(float(column[index]) for column in columns), **options)
        return self

    def translate(self, dx: ArrayLike, dy: ArrayLike = 0.0) -> Self:
        """Move every item by its own ``(dx, dy)`` and return the batch.

        Parameters
        ----------
        dx, dy : float or array_like
            Offsets in user units, broadcast over the items. *dy* defaults to 0. Lengths such
            as ``svg.mm(5)`` count in the unit of the page holding the batch when called, so
            add the batch to its document first.

        Returns
        -------
        Batch
            This batch.

        Raises
        ------
        ValueError
            If an argument does not broadcast to one value per item.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10], 0, 1).translate([5, 0], 2)
        >>> dots.column("transform").tolist()
        [[1.0, 0.0, 0.0, 1.0, 5.0, 2.0], [1.0, 0.0, 0.0, 1.0, 0.0, 2.0]]
        """
        offsets = self._lengths(dx), self._lengths(dy)
        if not self.compact:  # type: ignore[attr-defined]
            return self._each("translate", *offsets)
        operation = np.tile(IDENTITY_ROW, (len(self), 1))  # type: ignore[arg-type]
        operation[:, 4], operation[:, 5] = offsets
        self._apply(operation)
        return self

    def rotate(self, degrees: ArrayLike, *, about: tuple[ArrayLike, ArrayLike] | None = None) -> Self:
        """Turn every item by its own angle (clockwise on screen, in degrees) and return the batch.

        Parameters
        ----------
        degrees : float or array_like
            Angles, broadcast over the items.
        about : (array_like, array_like), optional
            Pivots ``(x, y)`` in the batch's coordinates, broadcast over the items. Defaults to
            each item's center (its anchor, where it is now).

        Returns
        -------
        Batch
            This batch.

        Examples
        --------
        >>> import svgwriter as svg
        >>> bars = svg.batch.rects([0, 20], 0, 10, 2).rotate([0, 90])
        >>> bars.column("transform").round(3).tolist()[1]
        [0.0, 1.0, -1.0, 0.0, 26.0, -24.0]
        """
        radians = np.radians(self._per_item(degrees))
        return self._linear(np.stack([np.cos(radians), np.sin(radians), -np.sin(radians), np.cos(radians)], axis=1),
                            "rotate", (self._per_item(degrees),), about)

    def scale(self, sx: ArrayLike, sy: ArrayLike | None = None, *,
              about: tuple[ArrayLike, ArrayLike] | None = None) -> Self:
        """Scale every item by its own factors and return the batch.

        Parameters
        ----------
        sx, sy : float or array_like
            Factors along x and y, broadcast over the items; *sy* defaults to *sx*.
        about : (array_like, array_like), optional
            Fixed points, as for :meth:`rotate`. Defaults to each item's center.

        Returns
        -------
        Batch
            This batch.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.batch.circles([0, 10], 0, 1).scale([1, 3])
        >>> dots.bbox.width
        14.0
        """
        x = self._per_item(sx)
        y = x if sy is None else self._per_item(sy)
        zero = np.zeros_like(x)
        return self._linear(np.stack([x, zero, zero, y], axis=1), "scale", (x, y), about)

    def skew(self, x_degrees: ArrayLike = 0.0, y_degrees: ArrayLike = 0.0, *,
             about: tuple[ArrayLike, ArrayLike] | None = None) -> Self:
        """Skew every item along x then y by its own angles (degrees) and return the batch.

        Parameters
        ----------
        x_degrees, y_degrees : float or array_like, optional
            Skew angles, broadcast over the items. Default to 0.
        about : (array_like, array_like), optional
            Fixed points, as for :meth:`rotate`. Defaults to each item's center.

        Returns
        -------
        Batch
            This batch.

        Examples
        --------
        >>> import svgwriter as svg
        >>> bars = svg.batch.rects([0, 20], 0, 10, 10).skew([0, 45])
        >>> bars.column("transform").round(3).tolist()[1]
        [1.0, 0.0, 1.0, 1.0, -5.0, 0.0]
        """
        x, y = self._per_item(x_degrees), self._per_item(y_degrees)
        tx, ty = np.tan(np.radians(x)), np.tan(np.radians(y))
        return self._linear(np.stack([np.ones_like(tx), ty, tx, ty * tx + 1.0], axis=1), "skew", (x, y), about)

    def flip_x(self, *, about: tuple[ArrayLike, ArrayLike] | None = None) -> Self:
        """Mirror every item left-right across the vertical line through its center and return the batch.

        Parameters
        ----------
        about : (array_like, array_like), optional
            Points on the mirror lines, as for :meth:`rotate`. Defaults to each item's center.

        Returns
        -------
        Batch
            This batch.

        See Also
        --------
        flip_y : Mirror top-bottom.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.rects([0, 20], 0, 10, 2).flip_x(about=(0, 0)).bbox
        BBox(x=-30.0, y=0.0, width=30.0, height=2.0)
        """
        return self.scale(-1.0, 1.0, about=about)

    def flip_y(self, *, about: tuple[ArrayLike, ArrayLike] | None = None) -> Self:
        """Mirror every item top-bottom across the horizontal line through its center and return the batch.

        Parameters
        ----------
        about : (array_like, array_like), optional
            Points on the mirror lines, as for :meth:`rotate`. Defaults to each item's center.

        Returns
        -------
        Batch
            This batch.

        See Also
        --------
        flip_x : Mirror left-right.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.batch.rects([0, 20], 0, 10, 2).flip_y(about=(0, 0)).bbox
        BBox(x=0.0, y=-2.0, width=30.0, height=2.0)
        """
        return self.scale(1.0, -1.0, about=about)

    def _linear(self, linear: np.ndarray, method: str, arguments: tuple[np.ndarray, ...],
                about: tuple[ArrayLike, ArrayLike] | None) -> Self:
        if not self.compact:  # type: ignore[attr-defined]
            if about is None:
                return self._each(method, *arguments)
            pivots = self._pivots(about)
            for index, item in enumerate(self.items):  # type: ignore[attr-defined]
                getattr(item, method)(*(float(a[index]) for a in arguments), about=tuple(pivots[index]))
            return self
        self._apply(_about(linear, self._pivots(about)))
        return self

    if not TYPE_CHECKING:
        rotate_x = _whole_batch("rotate_x")
        rotate_y = _whole_batch("rotate_y")
        rotate_z = _whole_batch("rotate_z")
        rotate_3d = _whole_batch("rotate_3d")
        translate_z = _whole_batch("translate_z")
        translate_3d = _whole_batch("translate_3d")
        scale_z = _whole_batch("scale_z")
        scale_3d = _whole_batch("scale_3d")
        perspective = _whole_batch("perspective")
