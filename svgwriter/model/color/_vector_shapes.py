"""
Shape tools of colour arrays, numpy style over the leading axes: reshaping, numpy functions, ``mean`` and ``unique``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from ._constants import COLOR_CHANNELS, DEGREES
from ._space_info import SPACE_INFO

if TYPE_CHECKING:
    from ._vector import VectorColor
    from .color import Color

__all__ = ["VectorShapes"]

Plane = Callable[[np.ndarray], np.ndarray]


def _vector_module() -> Any:
    from . import _vector

    return _vector


def _same_form(alpha: Any, ndim: int, op: Plane) -> Any:
    """*op* applied to an alpha array padded to *ndim* axes, keeping it broadcastable (flips and axis swaps)."""
    if not isinstance(alpha, np.ndarray):
        return alpha
    return op(alpha.reshape((1,) * (ndim - alpha.ndim) + alpha.shape))


def _per_plane(colors: VectorColor, op: Plane, *, keeps_form: bool = False) -> Color:
    channels = np.stack([op(colors._color[..., index]) for index in range(COLOR_CHANNELS)], axis=-1)
    alpha = colors._alpha
    if isinstance(alpha, np.ndarray):
        alpha = _same_form(alpha, len(colors.shape), op) if keeps_form else op(np.array(colors._opacity()))
    return _vector_module().VectorColor.made(channels, alpha, colors._space)


def _joined(colors: Sequence[Any], join: Callable[[list[np.ndarray]], np.ndarray]) -> Color:
    module = _vector_module()
    parts = [module.as_vector(item) for item in colors]
    space = parts[0].space
    channels = np.stack([join([part.coords(space)[..., index] for part in parts])
                         for index in range(COLOR_CHANNELS)], axis=-1)
    alphas = [part._alpha for part in parts]
    if all(alpha is None for alpha in alphas):
        alpha = None
    elif all(isinstance(item, float) for item in alphas) and len(set(alphas)) == 1:
        alpha = alphas[0]
    else:
        alpha = join([np.array(part._opacity()) for part in parts])
    return module.VectorColor.made(channels, alpha, space)


def _where(condition: Any, first: Any, second: Any) -> Color:
    module = _vector_module()
    one, two = module.as_vector(first), module.as_vector(second)
    mask = np.asarray(condition, dtype=bool)
    channels = np.where(mask[..., None], one.channels, two.coords(one.space))
    alpha = None
    if one.has_alpha or two.has_alpha:
        alpha = np.where(mask, one._opacity(), two._opacity())
    return module.VectorColor.made(np.array(channels), alpha, one.space)


SINGLE = {np.flip: True, np.rot90: True, np.transpose: True, np.swapaxes: True, np.moveaxis: True,
          np.broadcast_to: True, np.reshape: False, np.ravel: False, np.squeeze: False, np.expand_dims: False,
          np.copy: False, np.tile: False, np.repeat: False, np.roll: False}
"""numpy functions on one colour array, run on each channel plane; True when alpha keeps its broadcast form."""


class VectorShapes:
    """numpy-style shape tools mixed into colour arrays."""

    __slots__ = ()


    @property
    def ndim(self) -> int:  # type: ignore[override]
        """Number of leading axes."""
        return len(cast("VectorColor", self).shape)

    @property
    def size(self) -> int:  # type: ignore[override]
        """Number of colours."""
        return int(np.prod(cast("VectorColor", self).shape))

    def reshape(self, *shape: Any) -> Color:
        """The colours in a new leading shape, as :meth:`numpy.ndarray.reshape`."""
        target = shape[0] if len(shape) == 1 and isinstance(shape[0], (tuple, list)) else shape
        return _per_plane(cast("VectorColor", self), lambda plane: plane.reshape(target))

    def ravel(self) -> Color:
        """The colours as one axis."""
        return self.reshape(-1)

    flatten = ravel

    def transpose(self, *axes: Any) -> Color:
        """The leading axes reordered, as :meth:`numpy.ndarray.transpose`."""
        order = axes[0] if len(axes) == 1 and isinstance(axes[0], (tuple, list)) else (axes or None)
        return _per_plane(cast("VectorColor", self), lambda plane: np.transpose(plane, order), keeps_form=True)

    @property
    def T(self) -> Color:  # noqa: N802
        """The leading axes reversed."""
        return self.transpose()

    def swapaxes(self, first: int, second: int) -> Color:
        """Two leading axes swapped."""
        return _per_plane(cast("VectorColor", self), lambda plane: plane.swapaxes(first, second), keeps_form=True)

    def squeeze(self, axis: Any = None) -> Color:
        """Leading axes of length one removed."""
        return _per_plane(cast("VectorColor", self), lambda plane: plane.squeeze(axis))

    def expand_dims(self, axis: Any) -> Color:
        """A leading axis of length one inserted."""
        return _per_plane(cast("VectorColor", self), lambda plane: np.expand_dims(plane, axis))

    def copy(self) -> Color:
        """An independent copy (not bound to any image)."""
        colors = cast("VectorColor", self)
        alpha = colors._alpha.copy() if isinstance(colors._alpha, np.ndarray) else colors._alpha
        return _vector_module().VectorColor.vector(colors._color.copy(), alpha, colors._space)

    def tolist(self) -> Any:
        """Nested lists of single colours, as :meth:`numpy.ndarray.tolist`."""
        colors = cast("VectorColor", self)
        if colors.ndim == 1:
            return list(colors)
        return [item.tolist() for item in colors]

    def compact(self) -> VectorColor:
        """Keep a uniform alpha array as one float; returns these colours."""
        colors = cast("VectorColor", self)
        alpha = colors._alpha
        if isinstance(alpha, np.ndarray) and alpha.size and (alpha == alpha.flat[0]).all():
            colors._set_alpha(float(alpha.flat[0]))
        return colors

    def mean(self, axis: Any = None) -> Color:
        """The average colour along leading axes, weighted by alpha, in the colours' own space.

        A hue channel is averaged round the circle. Alpha is the plain mean of the alphas.
        """
        colors = cast("VectorColor", self)
        weight = colors._opacity()
        total = weight.sum(axis=axis)
        safe = np.where(total > 0, total, 1.0)
        planes = []
        hue = SPACE_INFO[colors._space].hue
        for index in range(COLOR_CHANNELS):
            plane = colors._color[..., index]
            if index == hue:
                turn = np.radians(plane)
                angle = np.degrees(np.arctan2((np.sin(turn) * weight).sum(axis=axis),
                                              (np.cos(turn) * weight).sum(axis=axis)))
                planes.append(angle % DEGREES)
            else:
                planes.append(np.where(total > 0, (plane * weight).sum(axis=axis) / safe, plane.mean(axis=axis)))
        alpha = colors._alpha
        if isinstance(alpha, np.ndarray):
            alpha = weight.mean(axis=axis)
        return _vector_module().VectorColor.made(np.stack(planes, axis=-1), alpha, colors._space)

    def unique(self) -> Color:
        """The distinct colours, as a 1-D array sorted by channel."""
        colors = cast("VectorColor", self)
        rows = np.concatenate([colors._color, colors._opacity()[..., None]], axis=-1).reshape(-1, COLOR_CHANNELS + 1)
        found = np.unique(rows, axis=0)
        alpha = found[:, COLOR_CHANNELS] if colors.has_alpha else None
        return _vector_module().VectorColor.vector(found[:, :COLOR_CHANNELS], alpha, colors._space)

    def __array_function__(self, func: Any, types: Any, args: Any, kwargs: Any) -> Any:
        if func in SINGLE and args and args[0] is self:
            rest = args[1:]
            return _per_plane(cast("VectorColor", self), lambda plane: func(plane, *rest, **kwargs),
                              keeps_form=SINGLE[func])
        if func in (np.concatenate, np.stack):
            return _joined(args[0], lambda planes: func(planes, *args[1:], **kwargs))
        if func is np.where and len(args) == 3:
            return _where(*args)
        if func is np.mean:
            return self.mean(*args[1:], **kwargs)
        if func is np.unique:
            return self.unique()
        if func is np.shape:
            return cast("VectorColor", self).shape
        if func is np.ndim:
            return self.ndim
        if func is np.size:
            return self.size
        plain = [np.asarray(item) if isinstance(item, VectorShapes) else item for item in args]
        return func(*plain, **kwargs)

