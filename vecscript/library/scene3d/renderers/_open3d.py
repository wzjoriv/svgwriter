"""
The ``"open3d"`` renderer: the raster renderer with Open3D's ray casting finding the nearest faces (the
``[3d]`` extra, where Open3D installs).

One ray per sample goes from the camera through the sample into the triangles (Open3D's ray-casting scene,
on the processor, so it needs no graphics card); the hits come back as triangle numbers and corner weights,
and numpy lights them with the materials, blends see-through faces and adds shadows exactly as the raster
renderer does.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from .._constants import RASTER_CHUNK

if TYPE_CHECKING:
    from . import RenderJob, RenderResult
    from ._raster import SampleGrid

__all__ = ["open3d_nearest", "render_open3d", "rays"]


def render_open3d(job: RenderJob) -> RenderResult:
    """The world of *job* as the raster renderer draws it, the nearest faces found by Open3D's ray casting."""
    from ._raster import render_raster

    return render_raster(job, open3d_nearest)


def open3d_nearest(grid: SampleGrid, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The nearest of the triangles *rows* at every sample of *grid*, found by casting one ray per sample.

    Returns the same as :func:`~vecscript.library.scene3d.renderers._raster._shade.nearest`.
    """
    import open3d  # pyright: ignore[reportMissingImports]

    count = grid.count
    depth = np.full(count, -np.inf)
    winner = np.full(count, -1, dtype=np.intp)
    weights = np.zeros((count, 2))
    if not len(rows):
        return depth, winner, weights
    corners = grid.made.corners[rows]
    scene = open3d.t.geometry.RaycastingScene()
    scene.add_triangles(open3d.core.Tensor(corners.reshape(-1, 3).astype(np.float32)),
                        open3d.core.Tensor(np.arange(len(rows) * 3, dtype=np.uint32).reshape(-1, 3)))
    perspective = _perspective(grid)
    step = max(grid.across, RASTER_CHUNK // 8 // grid.across * grid.across)
    for start in range(0, count, step):
        stop = min(count, start + step)
        cast = rays(grid, start, stop)
        found = scene.cast_rays(open3d.core.Tensor(cast))
        distance = found["t_hit"].numpy().astype(np.float64)
        hit = np.flatnonzero(np.isfinite(distance))
        if not len(hit):
            continue
        triangle = found["primitive_ids"].numpy()[hit].astype(np.intp)
        spread = found["primitive_uvs"].numpy()[hit].astype(np.float64)
        blend = np.column_stack([1.0 - spread.sum(axis=1), spread])
        z = cast[hit, 2] + distance[hit] * cast[hit, 5]
        places = start + hit
        if perspective:
            screen = blend / np.maximum(grid.near[rows][triangle], 1e-300)
            blend = screen / screen.sum(axis=1, keepdims=True)
            depth[places] = 1.0 / np.maximum(-z, 1e-300)
        else:
            depth[places] = z
        winner[places] = triangle
        weights[places] = blend[:, 1:]
    return depth, winner, weights


def rays(grid: SampleGrid, start: int, stop: int) -> np.ndarray:
    """Camera-space rays ``(N, 6)`` (origin, then unit-free direction) through samples *start* to *stop* of *grid*.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.renderers._open3d import rays
    >>> from vecscript.library.scene3d.renderers._raster._shade import SampleGrid
    >>> from vecscript.library.scene3d.renderers._raster._triangles import Triangles
    >>> empty = Triangles(np.zeros((0, 3, 3)), np.zeros((0, 3, 3)), np.zeros(0, int), np.zeros((0, 3)), np.ones(0),
    ...                   np.zeros(0, bool), [])
    >>> grid = SampleGrid(empty, np.zeros((0, 3, 2)), np.zeros((0, 3)), 2, 2, scene3d.OrthographicCamera(height=2), 2, 2)
    >>> rays(grid, 0, 1).tolist()
    [[-0.5, 0.5, 0.0, 0.0, 0.0, -1.0]]
    """
    index = np.arange(start, stop)
    x = (index % grid.across + 0.5) / grid.across * 2 - 1
    y = 1 - (index // grid.across + 0.5) / grid.down * 2
    aspect = grid.width / grid.height
    cast = np.zeros((len(index), 6), dtype=np.float32)
    cast[:, 5] = -1.0
    if _perspective(grid):
        reach = math.tan(math.radians(grid.camera.fov) / 2)  # type: ignore[attr-defined]
        cast[:, 3] = x * aspect * reach
        cast[:, 4] = y * reach
    else:
        half = grid.camera.height / 2  # type: ignore[attr-defined]
        cast[:, 0] = x * half * aspect
        cast[:, 1] = y * half
    return cast


def _perspective(grid: SampleGrid) -> bool:
    from ..camera import PerspectiveCamera

    return isinstance(grid.camera, PerspectiveCamera)
