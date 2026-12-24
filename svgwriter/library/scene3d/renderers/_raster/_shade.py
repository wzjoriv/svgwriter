"""
Samples to colors for the raster renderer: the opaque layer lit per sample, the ground's shadows, then the
see-through layers in front, blended farthest first.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from ..._math import unit
from ._rasterize import covered, depth_test, winding

if TYPE_CHECKING:
    from ...camera import Camera
    from ...ground import Ground
    from .. import RenderJob
    from ._triangles import Triangles

__all__ = ["Nearest", "SampleGrid", "composite", "nearest", "shadow_cover"]


@dataclass(frozen=True)
class SampleGrid:
    """The triangles of one picture on its sample grid: where their corners land and how near they are.

    Attributes
    ----------
    made : Triangles
        The triangles in camera space and their faces.
    screen : numpy.ndarray
        Corners in samples ``(T, 3, 2)``, x right and y down.
    near : numpy.ndarray
        Nearness of the corners ``(T, 3)``, linear across the screen (larger is nearer).
    across, down : int
        Size of the grid in samples.
    camera : Camera
        The camera of the view.
    width, height : float
        Size of the view in user units.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers._raster._shade import SampleGrid
    >>> from svgwriter.library.scene3d.renderers._raster._triangles import Triangles
    >>> made = Triangles(np.zeros((0, 3, 3)), np.zeros((0, 3, 3)), np.zeros(0, int), np.zeros((0, 3)), np.ones(0),
    ...                  np.zeros(0, bool), [])
    >>> SampleGrid(made, np.zeros((0, 3, 2)), np.zeros((0, 3)), 4, 2, scene3d.PerspectiveCamera(), 2, 1).count
    8
    """

    made: Triangles
    screen: np.ndarray
    near: np.ndarray
    across: int
    down: int
    camera: Camera
    width: float
    height: float

    @property
    def count(self) -> int:
        """How many samples the grid has."""
        return self.across * self.down


Nearest = Callable[[SampleGrid, np.ndarray], tuple[np.ndarray, np.ndarray, np.ndarray]]
"""Finds the nearest of some triangles at every sample: ``nearest(grid, rows)`` gives the nearness ``(S,)`` (-inf
where none), the position in *rows* of the winning triangle ``(S,)`` (-1 where none) and its screen weights of
corners 2 and 3 ``(S, 2)``."""


def nearest(grid: SampleGrid, rows: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The nearest of the triangles *rows* at every sample, by the numpy scanline and depth buffer.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers._raster._shade import SampleGrid, nearest
    >>> from svgwriter.library.scene3d.renderers._raster._triangles import Triangles
    >>> made = Triangles(np.zeros((1, 3, 3)), np.zeros((1, 3, 3)), np.zeros(1, int), np.zeros((1, 3)), np.ones(1),
    ...                  np.zeros(1, bool), [])
    >>> grid = SampleGrid(made, np.array([[[0.0, 0], [2, 0], [0, 2]]]), np.ones((1, 3)), 2, 2, scene3d.PerspectiveCamera(), 2, 2)
    >>> nearest(grid, np.array([0]))[1].tolist()
    [0, 0, 0, -1]
    """
    depth = np.full(grid.count, -np.inf)
    winner = np.full(grid.count, -1, dtype=np.intp)
    weights = np.zeros((grid.count, 2))
    for batch in covered(grid.screen[rows], grid.across, grid.down, grid.near[rows]):
        depth_test(depth, winner, weights, batch)
    return depth, winner, weights


def composite(grid: SampleGrid, light: np.ndarray, layers: int, shadow: np.ndarray | None, ground: Ground | None,
              perspective: bool, find: Nearest = nearest) -> tuple[np.ndarray, np.ndarray]:
    """Premultiplied colors ``(S, 3)`` and coverage ``(S,)`` of every sample of the grid.

    Parameters
    ----------
    grid : SampleGrid
        The triangles on the sample grid.
    light : numpy.ndarray
        Unit direction towards the light in camera space.
    layers : int
        Most see-through layers blended per sample.
    shadow : numpy.ndarray or None
        How much of the ground's shadow each sample takes ``(S,)``, 0 to 1.
    ground : Ground or None
        The ground whose color and opacity the shadow has.
    perspective : bool
        Whether the corners' weights need the perspective correction.
    find : callable, optional
        Finds the nearest opaque triangle at every sample (a faster backend may do it). Defaults to
        :func:`nearest`, the numpy scanline.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter.library.scene3d.renderers._raster._shade import composite
    >>> from svgwriter.library.scene3d.renderers._raster._triangles import Triangles
    >>> made = Triangles(np.zeros((1, 3, 3)), np.zeros((1, 3, 3)), np.zeros(1, int), np.array([[1.0, 0, 0]]),
    ...                  np.ones(1), np.zeros(1, bool), [])
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers._raster._shade import SampleGrid
    >>> grid = SampleGrid(made, np.array([[[0.0, 0], [2, 0], [0, 2]]]), np.ones((1, 3)), 2, 2, scene3d.PerspectiveCamera(), 2, 2)
    >>> color, cover = composite(grid, np.array([0.0, 0, 1]), 4, None, None, False)
    >>> cover.tolist(), color[0].tolist()
    ([1.0, 1.0, 1.0, 0.0], [1.0, 0.0, 0.0])
    """
    made, screen, near, across, down = grid.made, grid.screen, grid.near, grid.across, grid.down
    count = grid.count
    see_through = made.opacity[made.face] < 1
    solid = np.flatnonzero(~see_through)
    depth, winner, weights = find(grid, solid)
    color = np.zeros((count, 3), dtype=np.float32)
    alpha = np.zeros(count, dtype=np.float32)
    hit = np.flatnonzero(winner >= 0)
    triangles = solid[winner[hit]]
    color[hit] = _shade(made, triangles, weights[hit], near, light, perspective)
    alpha[hit] = 1.0
    if shadow is not None and ground is not None:
        from ...materials import Flat

        catches = np.ones(count, dtype=bool)
        catches[hit] = made.lying[made.face[triangles]]
        places = np.flatnonzero(catches & (shadow > 0))
        share = (shadow[places] * ground.opacity).astype(np.float32)
        tone = np.asarray(Flat(ground.color).rgb, dtype=np.float32)
        color[places] = color[places] * (1 - share)[:, None] + tone[None, :] * share[:, None]
        alpha[places] = alpha[places] * (1 - share) + share
    clear = np.flatnonzero(see_through)
    if not len(clear):
        return color, alpha
    peeled: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []
    ceiling: np.ndarray | None = None
    for _ in range(layers):
        layer = np.full(count, -np.inf)
        found = np.full(count, -1, dtype=np.intp)
        found_weights = np.zeros((count, 2))
        for batch in covered(screen[clear], across, down, near[clear]):
            depth_test(layer, found, found_weights, batch, floor=depth, ceiling=ceiling)
        places = np.flatnonzero(found >= 0)
        if not len(places):
            break
        peeled.append((places, clear[found[places]], found_weights[places]))
        ceiling = layer
    for places, triangles, chosen in reversed(peeled):
        share = made.opacity[made.face[triangles]][:, None]
        color[places] = color[places] * (1 - share) + _shade(made, triangles, chosen, near, light, perspective) * share
        alpha[places] = alpha[places] * (1 - share[:, 0]) + share[:, 0]
    return color, alpha


def shadow_cover(job: RenderJob, across: int, down: int, samples: int = 1) -> np.ndarray | None:
    """How much of the ground's shadow each sample takes ``(S,)``, 0 to 1 and blurred as the ground says; None for none.

    The outlines are filled at the *samples* by *samples* grid of each pixel, averaged and blurred per pixel, and
    each sample takes its pixel's share.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers import RenderJob
    >>> from svgwriter.library.scene3d.renderers._raster._shade import shadow_cover
    >>> world = scene3d.World(ground=0)
    >>> _ = world.add(scene3d.box()).translate(0, 0.5, 0)
    >>> camera = scene3d.PerspectiveCamera().orbit(elevation=40, distance=6)
    >>> cover = shadow_cover(RenderJob(world, camera, 40, 40, ground=world.ground), 40, 40)
    >>> bool(0 < cover.mean() < 1)
    True
    """
    from ....._internal._blur import gaussian
    from ..._shadow import shadow_outlines
    from .._vector import light_in_world

    ground = job.ground
    if ground is None:
        return None
    outlines, strengths = shadow_outlines(job.world, job.camera, job.width, job.height, ground,
                                          light_in_world(job.camera, job.light))
    if not outlines:
        return None
    scale = np.array([across / job.width, down / job.height])
    cover = np.zeros(across * down)
    for strength in sorted(set(strengths), reverse=True):
        fans = [_fan(outline * scale) for outline, value in zip(outlines, strengths, strict=True) if value == strength]
        triangles = np.concatenate([fan for fan in fans if len(fan)]) if any(len(fan) for fan in fans) else None
        if triangles is None:
            continue
        area = _signed_area(triangles)
        count = np.zeros(across * down)
        for batch in covered(triangles, across, down):
            winding(count, batch, np.sign(area))
        layer = (np.abs(count) > 0.5) * strength
        cover = cover + layer * (1 - cover)
    from . import downsample

    grid = downsample(cover.reshape(down, across).astype(np.float32), samples)
    if ground.blur > 0:
        sigma = ground.blur * (across // samples) / job.width
        grid = np.clip(gaussian(gaussian(grid, 0, sigma), 1, sigma), 0.0, 1.0)
    return np.repeat(np.repeat(grid, samples, axis=0), samples, axis=1).reshape(-1)


def _shade(made: Triangles, triangles: np.ndarray, weights: np.ndarray, near: np.ndarray, light: np.ndarray,
           perspective: bool) -> np.ndarray:
    """The lit color ``(N, 3)`` of samples of *triangles* at screen *weights* ``(N, 2)``: per face, or per sample from
    the corner normals for meshes with vertex normals."""
    faces = made.face[triangles]
    colors = made.colors[faces]
    for material, first, last, tint in made.smooth:
        chosen = np.flatnonzero((faces >= first) & (faces < last))
        if not len(chosen):
            continue
        here = triangles[chosen]
        blend = np.column_stack([1.0 - weights[chosen].sum(axis=1), weights[chosen]])
        if perspective:
            blend = blend * near[here]
            blend /= np.maximum(blend.sum(axis=1, keepdims=True), 1e-300)
        normals = unit(np.einsum("nk,nkc->nc", blend, made.normals[here]))
        base = None if tint is None else tint[faces[chosen] - first]
        lit = material.shade(normals, light) if base is None else material.shade(normals, light, base)
        colors[chosen] = np.clip(lit, 0.0, 1.0)
    return colors


def _fan(outline: np.ndarray) -> np.ndarray:
    """A closed outline ``(K, 2)`` as the triangles of a fan from its first corner ``(K - 2, 3, 2)``."""
    if len(outline) < 3:
        return np.zeros((0, 3, 2))
    seconds = np.arange(1, len(outline) - 1)
    return np.stack([np.repeat(outline[:1], len(seconds), axis=0), outline[seconds], outline[seconds + 1]], axis=1)


def _signed_area(triangles: np.ndarray) -> np.ndarray:
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    u, v = b - a, c - a
    return u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
