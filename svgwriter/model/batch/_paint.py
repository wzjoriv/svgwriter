"""
Color columns: color lists and RGB(A) arrays as hex text per item, and colors for data from a colormap.
"""

from __future__ import annotations

from collections.abc import Sequence
from numbers import Real
from typing import TYPE_CHECKING, Any

from ..._internal._lazy import lazy_numpy
from ..color.color import Color, as_color
from ..color.colormap import ColormapLike, as_colormap
from ._constants import CHANNEL_MAX, RGB, RGBA

if TYPE_CHECKING:
    import numpy as np

else:
    np = lazy_numpy(globals())

__all__ = ["colormap", "hex_column", "is_color_column", "rgba_of"]


def colormap(colormap: ColormapLike, values: Any, *, vmin: float | None = None, vmax: float | None = None) -> Color:
    """Colors for *values* from a colormap, scaled so *vmin* and *vmax* reach its ends.

    The same as ``Colormap.at``, a color array of the shape of *values*, with the colormap first stretched
    over the data. Pass the result as ``fill`` or ``stroke`` of a batch; each item gets its own color.

    Parameters
    ----------
    colormap : Colormap or str or sequence of color
        A :class:`~svgwriter.colors.Colormap`, a registered one by name (perceptual ``"viridis"`` or ``"turbo"``,
        diverging ``"red_blue"``, categorical ``"colorblind"``, ... or your own; ``svg.colors.colormaps.list()``
        lists them), or two or more colors blended in OKLCH (a brand colormap, a temperature scale).
    values : array_like
        The data to color, any shape.
    vmin, vmax : float, optional
        Values mapped to the ends of the colormap; values outside are clipped. Default to the smallest
        and largest of *values*.

    Returns
    -------
    Color
        A color array of the shape of *values*; ``.rgb`` gives the ``values.shape + (3,)`` sRGB channels in
        ``0..1`` and ``.hex`` the hex codes.

    Raises
    ------
    ValueError
        If *colormap* names no registered colormap, or has fewer than two colors.

    See Also
    --------
    svgwriter.colors.Colormap.at : Colors at values in the colormap's own units, unscaled.
    svgwriter.colors.colormaps : The registered colormaps.

    Examples
    --------
    >>> import svgwriter as svg
    >>> colors = svg.batch.colormap("viridis", [0, 1])
    >>> colors.shape, colors.rgb.round(3).tolist()
    ((2,), [[0.267, 0.004, 0.329], [0.992, 0.906, 0.145]])
    >>> dots = svg.batch.circles([0, 10, 20], 0, 2, fill=svg.batch.colormap("grays", [0, 5, 10]))
    >>> dots.column("fill").tolist()
    ['#000000', '#808080', '#ffffff']
    >>> svg.batch.colormap(["navy", "gold"], [0, 1]).rgb.round(3).tolist()
    [[0.0, 0.0, 0.502], [1.0, 0.843, 0.0]]
    """
    data = np.asarray(values, dtype=float)
    low = float(np.min(data)) if vmin is None else float(vmin)
    high = float(np.max(data)) if vmax is None else float(vmax)
    source = as_colormap(colormap)
    if high <= low:
        end = source.at(source.domain[0])
        return Color(np.broadcast_to(np.asarray(end), (*data.shape, *np.shape(np.asarray(end)))).copy(), space=end.space)
    return source.rescale(low, high).at(data)


def _is_numeric_color(value: Any) -> bool:
    return isinstance(value, (tuple, list)) and len(value) in (RGB, RGBA) and all(
        isinstance(part, Real) for part in value)


def is_color_column(value: Any) -> bool:
    """Whether *value* gives one color per item (a list of colors, a color array or an ``(..., 3|4)`` array)."""
    if isinstance(value, Color) and value.shape:
        return True
    if isinstance(value, np.ndarray):
        if value.dtype.kind in "fiu":
            return value.ndim >= 2 and value.shape[-1] in (RGB, RGBA)
        return value.ndim >= 1
    return isinstance(value, (list, tuple)) and not _is_numeric_color(value)


def _color_items(value: Any) -> np.ndarray:
    """A color list as an object array, keeping :class:`Color` objects whole.

    Raises
    ------
    TypeError
        If an item is a paint server (gradient or pattern): a batch takes one for all its items.
    """
    from ..elements.core import Element

    if not isinstance(value, (list, tuple)):
        return np.asarray(value, dtype=object)
    items = np.empty(len(value), dtype=object)
    for index, item in enumerate(value):
        if isinstance(item, Element):
            raise TypeError(f"a batch takes one {item.tag} for all its items, not one per item; pass it once "
                            "(fill=gradient), or give each item a color")
        items[index] = item
    if any(isinstance(item, (list, tuple)) and not _is_numeric_color(item) for item in value):
        return np.asarray(value, dtype=object)
    return items


def _unit_rgba(array: np.ndarray) -> np.ndarray:
    scaled = array / CHANNEL_MAX if array.dtype.kind in "iu" else array.astype(float)
    return np.clip(scaled, 0.0, 1.0)


def rgba_of(value: Any) -> np.ndarray:
    """A color column as an ``(..., 4)`` RGBA array in ``0..1``."""
    if isinstance(value, np.ndarray) and value.dtype.kind in "fiu":
        unit = _unit_rgba(value)
        if unit.shape[-1] == RGB:
            unit = np.concatenate([unit, np.ones(unit.shape[:-1] + (1,))], axis=-1)
        return unit
    items = _color_items(value)
    flat = items.reshape(-1)
    known: dict[Any, tuple[float, ...]] = {}
    rows = [known[v] if v in known else known.setdefault(v, as_color(v).rgba) for v in flat.tolist()]
    return np.array(rows, dtype=float).reshape(items.shape + (RGBA,))


def _hex(rgb: np.ndarray) -> np.ndarray:
    codes = np.rint(rgb * CHANNEL_MAX).astype(np.int64)
    packed = (codes[..., 0] << 16) | (codes[..., 1] << 8) | codes[..., 2]
    unique, inverse = np.unique(packed, return_inverse=True)
    texts = np.array([f"#{code:06x}" for code in unique.tolist()], dtype=object)
    return texts[inverse].reshape(packed.shape)


def hex_column(value: Sequence[Any] | np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
    """Hex text per item and, when any color is translucent, its alpha per item.

    Parameters
    ----------
    value : sequence, Color or numpy.ndarray
        Colors (names, hex text or :class:`Color`), a :class:`Color` array in any space, or an
        ``(..., 3|4)`` array, ``0..1`` floats or ``0..255`` integers.

    Returns
    -------
    (numpy.ndarray, numpy.ndarray or None)
        The item-shaped hex texts and alphas.
    """
    if isinstance(value, Color) and value.shape:
        value = np.asarray(value.to("srgb"))
    if isinstance(value, np.ndarray) and value.dtype.kind in "fiu":
        rgba = rgba_of(value)
        alpha = rgba[..., RGB] if value.shape[-1] == RGBA else None
        return _hex(rgba[..., :RGB]), alpha
    items = _color_items(value)
    flat = items.reshape(-1)
    known: dict[Any, tuple[str, float]] = {}
    for item in set(flat.tolist()):
        color = item if isinstance(item, Color) else as_color(item)
        known[item] = (color.hex[: 1 + 2 * RGB], color.rgba[RGB])
    texts = np.array([known[v][0] for v in flat.tolist()], dtype=object).reshape(items.shape)
    alphas = np.array([known[v][1] for v in flat.tolist()]).reshape(items.shape)
    return texts, alphas if bool(np.any(alphas < 1.0)) else None
