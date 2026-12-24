"""
Triangles to samples: which samples of a grid each screen triangle covers, with a depth buffer over them.

The work is a scanline vectorised over triangles: every sample row of every triangle at once gets the run
of columns where the triangle's three corner weights are all at least zero, only those samples are made, and
they are written with a scatter maximum, so a sample keeps the nearest triangle whatever order the
triangles come in.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

from ..._constants import RASTER_CHUNK

__all__ = ["Samples", "covered", "depth_test", "winding"]


@dataclass(frozen=True, slots=True)
class Samples:
    """Covered samples of one batch: flat sample index, triangle, the screen weights of its 2nd and 3rd corner, and
    the nearness there when the corners had one.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.renderers._raster._rasterize import covered
    >>> batch = next(covered(np.array([[[0.0, 0.0], [4.0, 0.0], [0.0, 4.0]]]), 4, 4))
    >>> len(batch.index), batch.triangle.max().item()
    (10, 0)
    """

    index: np.ndarray
    triangle: np.ndarray
    second: np.ndarray
    third: np.ndarray
    value: np.ndarray | None = None

    @property
    def first(self) -> np.ndarray:
        """The weight of each triangle's first corner."""
        return 1.0 - self.second - self.third


def covered(screen: np.ndarray, columns: int, rows: int, near: np.ndarray | None = None,
            chunk: int = RASTER_CHUNK) -> Iterator[Samples]:
    """The samples of a *columns* by *rows* grid each triangle ``(T, 3, 2)`` covers, in batches.

    Sample ``(i, j)`` sits at ``(i + 0.5, j + 0.5)``; a sample on an edge belongs to both triangles, so
    neighbors leave no gaps. Either winding works; degenerate and off-grid triangles cover nothing.

    Parameters
    ----------
    screen : numpy.ndarray
        Triangle corners in sample units, x right and y down.
    columns, rows : int
        Size of the grid.
    near : numpy.ndarray, optional
        A value per corner ``(T, 3)`` that varies linearly across the screen, given at every sample as
        :attr:`Samples.value`. Defaults to None.
    chunk : int, optional
        Most samples (by the triangles' bounding boxes) made at once. Defaults to about 4 million.

    Yields
    ------
    Samples
        A batch of covered samples (flat index ``row * columns + column``).

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.renderers._raster._rasterize import covered
    >>> square = np.array([[[0.0, 0.0], [2, 0], [2, 2]], [[0.0, 0.0], [2, 2], [0, 2]]])
    >>> sorted({int(i) for batch in covered(square, 3, 3) for i in batch.index})
    [0, 1, 3, 4]
    """
    if not len(screen):
        return
    a, b, c = screen[:, 0], screen[:, 1], screen[:, 2]
    area = _cross(b - a, c - a)
    low = np.maximum(np.ceil(screen.min(axis=1) - 0.5).astype(np.int64), 0)
    high = np.minimum(np.floor(screen.max(axis=1) - 0.5).astype(np.int64), [columns - 1, rows - 1])
    span = high - low + 1
    keep = np.flatnonzero((np.abs(area) > 1e-12) & (span > 0).all(axis=1))
    if not len(keep):
        return
    weights = _weight_planes(a[keep], b[keep], c[keep], area[keep])
    if near is not None:
        weights = np.concatenate([weights, np.einsum("tk,tkc->tc", near[keep], weights)[:, None, :]], axis=1)
    sizes = np.cumsum(span[keep, 0] * span[keep, 1])
    start = 0
    while start < len(keep):
        stop = max(start + 1, int(np.searchsorted(sizes, (sizes[start - 1] if start else 0) + chunk, side="right")))
        part = np.arange(start, stop)
        yield from _scan(keep[part], weights[part], low[keep[part]], span[keep[part]], columns)
        start = stop


def depth_test(depth: np.ndarray, triangle: np.ndarray, weights: np.ndarray, batch: Samples, *,
               floor: np.ndarray | None = None, ceiling: np.ndarray | None = None) -> None:
    """Write *batch* into the buffers where its triangles are nearer than what they hold (larger is nearer).

    The batch's values come from :func:`covered` with ``near=``: one over the depth for a perspective camera,
    ``z`` for an orthographic one, both linear across the screen. With *floor* and *ceiling*, only samples strictly
    between the two (per sample) count: the see-through layers in front of the opaque faces, one at a time.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.renderers._raster._rasterize import covered, depth_test
    >>> pair = np.array([[[0.0, 0.0], [4, 0], [0, 4]], [[0.0, 0.0], [4, 0], [0, 4]]])
    >>> depth, triangle, weights = np.full(16, -np.inf), np.full(16, -1), np.zeros((16, 2))
    >>> for batch in covered(pair, 4, 4, np.array([[1.0, 1, 1], [2.0, 2, 2]])):
    ...     depth_test(depth, triangle, weights, batch)
    >>> triangle[0].item(), depth[0].item()
    (1, 2.0)
    """
    t = batch.triangle
    value = batch.value
    if value is None:
        raise ValueError("the samples have no depth: pass near= to covered()")
    index = batch.index
    if floor is not None or ceiling is not None:
        allowed = np.ones(len(index), dtype=bool)
        if floor is not None:
            allowed &= value > floor[index] + _margin(floor[index])
        if ceiling is not None:
            allowed &= value < ceiling[index] - _margin(ceiling[index])
        index, value, t = index[allowed], value[allowed], t[allowed]
        second, third = batch.second[allowed], batch.third[allowed]
    else:
        second, third = batch.second, batch.third
    np.maximum.at(depth, index, value)
    won = value >= depth[index]
    place = index[won]
    triangle[place] = t[won]
    weights[place, 0] = second[won]
    weights[place, 1] = third[won]


def winding(count: np.ndarray, batch: Samples, sign: np.ndarray) -> None:
    """Add each triangle's *sign* to the samples it covers: summed over a fan of every outline, the winding number.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.renderers._raster._rasterize import covered, winding
    >>> count = np.zeros(16)
    >>> for batch in covered(np.array([[[0.0, 0.0], [4, 0], [0, 4]]]), 4, 4):
    ...     winding(count, batch, np.array([1.0]))
    >>> int(count.sum())
    10
    """
    np.add.at(count, batch.index, sign[batch.triangle])


def _margin(values: np.ndarray) -> np.ndarray:
    """A tolerance relative to the depth values, so a layer never peels itself again."""
    return np.where(np.isfinite(values), 1e-9 * np.maximum(np.abs(values), 1.0), 0.0)


def _cross(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    return u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]


def _weight_planes(a: np.ndarray, b: np.ndarray, c: np.ndarray, area: np.ndarray) -> np.ndarray:
    """Each corner's weight as a plane over the screen ``(T, 3, 3)``: ``weight = x * p[0] + y * p[1] + p[2]``."""
    second = np.stack([(c - a)[:, 1], -(c - a)[:, 0], _cross(c, a)], axis=-1) / area[:, None]
    third = np.stack([(a - b)[:, 1], -(a - b)[:, 0], _cross(a, b)], axis=-1) / area[:, None]
    first = -second - third
    first[:, 2] += 1.0
    return np.stack([first, second, third], axis=1)


def _scan(chosen: np.ndarray, planes: np.ndarray, low: np.ndarray, span: np.ndarray, columns: int) -> Iterator[Samples]:
    """The covered samples of the triangles *chosen*, row by row: on each sample row a triangle covers one run
    of columns, found from where its three corner weights reach zero, so only covered samples are made."""
    tolerance = 1e-9
    heights = span[:, 1]
    owner = np.repeat(np.arange(len(chosen)), heights)
    row = low[owner, 1] + np.arange(len(owner)) - np.repeat(np.cumsum(heights) - heights, heights)
    y = row + 0.5
    left = np.full(len(owner), -np.inf)
    right = np.full(len(owner), np.inf)
    for corner in range(3):
        slope = planes[owner, corner, 0]
        rest = planes[owner, corner, 1] * y + planes[owner, corner, 2] + tolerance
        with np.errstate(divide="ignore", invalid="ignore"):
            edge = -rest / slope
        left = np.where(slope > 0, np.maximum(left, edge), left)
        right = np.where(slope < 0, np.minimum(right, edge), right)
        right = np.where((slope == 0) & (rest < 0), -np.inf, right)
    first = np.maximum(np.ceil(np.maximum(left, -1.0) - 0.5), low[owner, 0]).astype(np.int64)
    last = np.minimum(np.floor(np.minimum(right, columns + 1.0) - 0.5), low[owner, 0] + span[owner, 0] - 1).astype(np.int64)
    counts = np.maximum(last - first + 1, 0)
    total = int(counts.sum())
    if not total:
        return
    runs = np.flatnonzero(counts)
    counts, first, owner, row = counts[runs], first[runs], owner[runs], row[runs]
    step = np.arange(total) - np.repeat(np.cumsum(counts) - counts, counts)
    x, y = first + 0.5, row + 0.5
    values = [np.repeat(planes[owner, k, 0] * x + planes[owner, k, 1] * y + planes[owner, k, 2], counts)
              + np.repeat(planes[owner, k, 0], counts) * step for k in range(1, planes.shape[1])]
    index = np.repeat(row * columns + first, counts) + step
    yield Samples(index, np.repeat(chosen[owner], counts), values[0], values[1], values[2] if len(values) > 2 else None)
