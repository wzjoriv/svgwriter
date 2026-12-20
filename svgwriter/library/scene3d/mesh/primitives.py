"""
Built-in mesh primitives, centered on the origin: ``box``, ``sphere`` and ``plane`` (also ``svg.registry.shape3d``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ...._internal._presets import SHAPES3D
from .._constants import SPHERE_RINGS, SPHERE_SEGMENTS
from .._math import face_normals
from ..materials import Lambert, Material
from . import Mesh, as_face_colors

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ....types import ArrayLike, ColorLike

__all__ = ["box", "plane", "sphere", "surface"]

_BOX_FACES = np.array([[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]])


def _positive(*sizes: float) -> None:
    for size in sizes:
        if not size > 0:
            raise ValueError(f"sizes are positive, got {size}")


def _outward(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """*faces* turned so their fronts face away from the origin (for shapes around it)."""
    polygons = vertices[faces]
    inward = (face_normals(polygons) * polygons.mean(axis=1)).sum(axis=1) < 0
    return np.where(inward[:, None], faces[:, ::-1], faces)


@SHAPES3D.register
def box(width: float = 1.0, height: float = 1.0, depth: float = 1.0, *, material: Material | str | None = None,
        name: str | None = None) -> Mesh:
    """A box with six square-cornered faces.

    Parameters
    ----------
    width, height, depth : float, optional
        Sizes along x, y and z. Default to 1.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        Eight vertices and six quad faces.

    Raises
    ------
    ValueError
        If a size is not positive.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.box(2, 1, 1).vertices.max(axis=0).tolist()
    [1.0, 0.5, 0.5]
    """
    _positive(width, height, depth)
    corners = np.array([[x, y, z] for z in (-0.5, 0.5) for y in (-0.5, 0.5) for x in (-0.5, 0.5)])
    vertices = corners * (width, height, depth)
    return Mesh(vertices, _outward(vertices, _BOX_FACES), material=material, name=name)


@SHAPES3D.register
def sphere(radius: float = 0.5, *, segments: int = SPHERE_SEGMENTS, rings: int = SPHERE_RINGS,
           material: Material | str | None = None, name: str | None = None) -> Mesh:
    """A globe of latitude rings and longitude segments.

    Parameters
    ----------
    radius : float, optional
        Radius. Defaults to 0.5 (a 1-unit ball).
    segments : int, optional
        Faces around the equator, at least 3. Defaults to 32.
    rings : int, optional
        Bands from pole to pole, at least 2. Defaults to 16.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        ``segments * rings`` quad faces; those at the poles have a repeated corner.

    Raises
    ------
    ValueError
        If the radius is not positive or there are too few segments or rings.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> ball = scene3d.sphere(2, segments=8, rings=4)
    >>> ball.faces.shape, float(abs(ball.vertices).max())
    ((32, 4), 2.0)
    """
    _positive(radius)
    if segments < 3 or rings < 2:
        raise ValueError(f"a sphere needs segments >= 3 and rings >= 2, got {segments} and {rings}")
    latitude = np.linspace(-np.pi / 2, np.pi / 2, rings + 1)[:, None]
    longitude = np.linspace(0, 2 * np.pi, segments, endpoint=False)[None, :]
    vertices = np.round(radius * np.stack([np.cos(latitude) * np.sin(longitude),
                                           np.broadcast_to(np.sin(latitude), (rings + 1, segments)),
                                           np.cos(latitude) * np.cos(longitude)], axis=-1).reshape(-1, 3), 15) + 0.0
    ring, step = np.meshgrid(np.arange(rings), np.arange(segments), indexing="ij")
    following = (step + 1) % segments
    faces = np.stack([ring * segments + step, ring * segments + following,
                      (ring + 1) * segments + following, (ring + 1) * segments + step], axis=-1).reshape(-1, 4)
    return Mesh(vertices, _outward(vertices, faces), material=material, name=name)


@SHAPES3D.register
def plane(width: float = 1.0, depth: float = 1.0, *, material: Material | str | None = None,
          name: str | None = None) -> Mesh:
    """A flat rectangle on the ground (the xz plane), facing up; a floor or a card.

    Parameters
    ----------
    width, depth : float, optional
        Sizes along x and z. Default to 1.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a double-sided
        :class:`~svgwriter.scene3d.Lambert`, so the plane shows from below too.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        Four vertices and one quad face.

    Raises
    ------
    ValueError
        If a size is not positive.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> floor = scene3d.plane(10, 6)
    >>> np.ptp(floor.vertices, axis=0).tolist(), floor.material.double_sided
    ([10.0, 0.0, 6.0], True)
    """
    _positive(width, depth)
    half_x, half_z = width / 2, depth / 2
    vertices = np.array([[-half_x, 0, half_z], [half_x, 0, half_z], [half_x, 0, -half_z], [-half_x, 0, -half_z]])
    return Mesh(vertices, [[0, 1, 2, 3]], material=Lambert(double_sided=True) if material is None else material,
                name=name)


@SHAPES3D.register
def surface(heights: ArrayLike, width: float = 1.0, depth: float = 1.0, *, material: Material | str | None = None,
            face_colors: Sequence[ColorLike] | ArrayLike | None = None, name: str | None = None) -> Mesh:
    """A height field: a grid of heights over the ground (the xz plane), facing up; terrain, a sea, a plot.

    Parameters
    ----------
    heights : array_like
        Heights along y, shape ``(rows, columns)``, at least 2 by 2: rows run from back to front along z,
        columns from left to right along x, spread evenly over *width* by *depth*.
    width, depth : float, optional
        Sizes along x and z. Default to 1.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a double-sided
        :class:`~svgwriter.scene3d.Lambert`, so the surface shows from below too.
    face_colors : sequence of color or array_like, optional
        A base color for each cell, row by row: ``(rows - 1) * (columns - 1)`` colors, or an array of that
        many red, green and blue rows from 0 to 1 (a color ramp by height or by any value). Both triangles
        of a cell take its color. Defaults to None, the material's color.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        ``rows * columns`` vertices and two triangles per cell, cell ``k`` (row by row) making faces
        ``2k`` and ``2k + 1``.

    Raises
    ------
    ValueError
        If a size is not positive, the grid is smaller than 2 by 2 or the colors do not match the cells.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> hill = scene3d.surface([[0, 0, 0], [0, 1, 0], [0, 0, 0]], 4, 4)
    >>> hill.faces.shape, np.ptp(hill.vertices, axis=0).tolist()
    ((8, 3), [4.0, 1.0, 4.0])
    >>> scene3d.surface([[0, 1], [1, 2]], face_colors=["teal"]).face_colors.shape
    (2, 3)
    """
    _positive(width, depth)
    grid = np.array(heights, dtype=float)
    if grid.ndim != 2 or min(grid.shape) < 2:
        raise ValueError(f"heights is a grid of at least 2 by 2, got shape {grid.shape}")
    rows, columns = grid.shape
    x, z = np.meshgrid(np.linspace(-width / 2, width / 2, columns), np.linspace(-depth / 2, depth / 2, rows))
    vertices = np.stack([x, grid, z], axis=-1).reshape(-1, 3)
    row, column = np.meshgrid(np.arange(rows - 1), np.arange(columns - 1), indexing="ij")
    here = (row * columns + column).ravel()
    below, right = here + columns, here + 1
    faces = np.stack([np.stack([here, below, below + 1], axis=-1), np.stack([here, below + 1, right], axis=-1)],
                     axis=1).reshape(-1, 3)
    tint = None if face_colors is None else np.repeat(as_face_colors(face_colors, len(here), "cell"), 2, axis=0)
    return Mesh(vertices, faces, material=Lambert(double_sided=True) if material is None else material,
                face_colors=tint, name=name)


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
