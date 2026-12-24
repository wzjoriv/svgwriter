"""
The raster renderer: the faces as one picture, depth-buffered per sample, under labels drawn as paths.

Each pixel takes ``RASTER_SUPERSAMPLING`` squared samples. The opaque faces go into a depth buffer (the nearest
face at each sample wins, so faces that pass through each other cut cleanly), the see-through faces in front of
them are peeled off nearest first and blended, the ground's shadows darken the ground and the background, and
the samples are averaged into the pixels of one :class:`~svgwriter.Image`. Labels that paint on top stay paths
over the picture, so text stays sharp.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from ..._constants import RASTER_LAYERS, RASTER_SUPERSAMPLING
from ..._math import as_point_3d, unit
from ._shade import SampleGrid

if TYPE_CHECKING:
    from ...camera import Camera
    from .. import RenderJob, RenderResult
    from ._shade import Nearest
    from ._triangles import Triangles

__all__ = ["SampleGrid", "downsample", "render_raster"]


def render_raster(job: RenderJob, find: Nearest | None = None) -> RenderResult:
    """The world of *job* as one picture of ``job.pixels``, labels on top as paths over it.

    *find* finds the nearest opaque triangle at every sample; None for the numpy scanline (faster backends
    pass their own and share the rest).

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers import RenderJob
    >>> from svgwriter.library.scene3d.renderers._raster import render_raster
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)
    >>> drawn = render_raster(RenderJob(scene3d.box(), camera, 40, 30))
    >>> [child.tag for child in drawn.children], drawn.children[0].shape
    (['image'], (60, 80))
    """
    from .....model.elements import Image
    from .. import RenderResult
    from ._shade import composite, nearest, shadow_cover
    from ._triangles import gather, near_clip

    camera = job.camera
    view = np.linalg.inv(np.asarray(camera.world_matrix))
    light = None if job.light is None else unit(view[:3, :3] @ as_point_3d(job.light, "light direction"))
    ground = job.ground
    level = ground.y if ground is not None and ground.shadow is not None else None
    top: list[tuple[Any, np.ndarray]] = []
    made = near_clip(gather(job.world, camera, light, level, top), camera.near, camera.far)
    columns, rows = job.pixels
    across, down = columns * RASTER_SUPERSAMPLING, rows * RASTER_SUPERSAMPLING
    screen, near = _screen(made, camera, job.width, job.height, across, down)
    toward = _light(light)
    shadow = shadow_cover(job, across, down, RASTER_SUPERSAMPLING) if level is not None else None
    grid = SampleGrid(made, screen, near, across, down, camera, job.width, job.height)
    color, alpha = composite(grid, toward, RASTER_LAYERS, shadow, ground, _perspective(camera), find or nearest)
    pixels = downsample(color.reshape(down, across, 3), RASTER_SUPERSAMPLING)
    cover = downsample(alpha.reshape(down, across), RASTER_SUPERSAMPLING)
    straight = np.where(cover[..., None] > 0, pixels / np.maximum(cover[..., None], 1e-12), 0.0)
    children: list[Any] = []
    if cover.max(initial=0.0) > 0:
        children.append(Image(np.clip(straight, 0.0, 1.0), x=0, y=0, width=job.width, height=job.height,
                              alpha=np.clip(cover, 0.0, 1.0) if cover.min() < 1 else None))
    paths = _top_paths(top, job) if top else []
    children.extend(paths)
    attributes: dict[str, Any] = {}
    if paths and job.seam > 0:
        attributes = {"stroke-width": float(job.seam), "stroke-linejoin": "round"}
    return RenderResult(children, attributes)


def downsample(grid: np.ndarray, samples: int) -> np.ndarray:
    """The mean of each *samples* by *samples* block of *grid* ``(H * samples, W * samples, ...)``.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.renderers._raster import downsample
    >>> downsample(np.arange(16.0).reshape(4, 4), 2).tolist()
    [[2.5, 4.5], [10.5, 12.5]]
    """
    total = np.zeros_like(grid[::samples, ::samples])
    for row in range(samples):
        for column in range(samples):
            total += grid[row::samples, column::samples]
    return total / (samples * samples)


def _perspective(camera: Camera) -> bool:
    from ...camera import PerspectiveCamera

    return isinstance(camera, PerspectiveCamera)


def _light(light: np.ndarray | None) -> np.ndarray:
    from ..._constants import KEY_LIGHT

    return unit(np.asarray(KEY_LIGHT, dtype=float)) if light is None else light


def _screen(made: Triangles, camera: Camera, width: float, height: float, across: int,
            down: int) -> tuple[np.ndarray, np.ndarray]:
    """The triangles' corners in samples ``(T, 3, 2)`` and a nearness that varies linearly across the screen ``(T, 3)``."""
    from ...render import to_viewport

    corners = made.corners.reshape(-1, 3)
    flat = to_viewport(corners, camera, width / height, width, height) * np.array([across / width, down / height])
    depth = -corners[:, 2]
    near = 1.0 / np.maximum(depth, 1e-12) if _perspective(camera) else corners[:, 2]
    return flat.reshape(-1, 3, 2), near.reshape(-1, 3)


def _top_paths(top: list[tuple[Any, np.ndarray]], job: RenderJob) -> list[Any]:
    """The labels that paint over everything, as one path per face, farthest first."""
    from .....model.color import Color
    from ..._math import transform_points
    from ...render import to_viewport
    from ...render.clip import clip, view_planes
    from ...render.emit import Face, face_path
    from ...render.polygons import Polygons
    from ...render.visibility import facing, paint_order

    camera = job.camera
    aspect = job.width / job.height
    view = np.linalg.inv(np.asarray(camera.world_matrix))
    toward = _light(None if job.light is None else unit(view[:3, :3] @ as_point_3d(job.light, "light direction")))
    pieces: list[Polygons] = []
    fills: list[str] = []
    alphas: list[float] = []
    for mesh, matrix in top:
        if not len(mesh.faces):
            continue
        points = transform_points(view @ matrix, mesh.vertices)
        polygons = points[mesh.faces]
        keep, normals = facing(polygons, camera, double_sided=mesh.material.double_sided)
        tint = mesh.face_colors
        shaded = mesh.material.shade(normals, toward) if tint is None else mesh.material.shade(normals, toward, tint)
        hexes = np.ravel(Color(np.clip(shaded, 0.0, 1.0)).hex)
        rows = np.flatnonzero(keep)
        base = len(fills)
        pieces.append(Polygons.from_list([polygons[row][: int(mesh.face_sizes[row])] for row in rows],
                                         np.arange(base, base + len(rows))))
        fills.extend(str(hexes[row]) for row in rows)
        alphas.extend([mesh.material.opacity] * len(rows))
    if not fills:
        return []
    cut = clip(Polygons.join(pieces), view_planes(camera, aspect), 1e-12)
    if not len(cut):
        return []
    depth = -cut.points[:, 2]
    order = paint_order(np.stack([cut.extent(depth)[1], np.add.reduceat(depth, cut.starts) / cut.counts], axis=-1))
    cut = cut.take(order)
    flat = Polygons(to_viewport(cut.points, camera, aspect, job.width, job.height), cut.counts, cut.source)
    return [face_path(Face((polygon,), fills[int(source)], float(alphas[int(source)]), job.seam), grouped=True)
            for polygon, source in zip(flat.split_list(), flat.source.tolist(), strict=True)]
