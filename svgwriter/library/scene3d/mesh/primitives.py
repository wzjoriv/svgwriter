"""
Built-in mesh primitives: ``box``, ``sphere``, ``plane``, ``surface``, ``prism``, ``extrude``, ``text``, ``cylinder``,
``cone``, ``pyramid``, ``torus`` and ``capsule`` (also ``svg.registry.shape3d``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from ...._internal._presets import SHAPES3D
from .._constants import PRISM_SIDES, ROUND_SEGMENTS, SPHERE_RINGS, SPHERE_SEGMENTS
from .._math import face_normals
from ..materials import Lambert, Material
from . import Mesh, as_face_colors

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ....types import ArrayLike, ColorLike, Geometry

__all__ = ["box", "capsule", "cone", "cylinder", "extrude", "plane", "prism", "pyramid", "sphere", "surface", "text", "torus"]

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
def box(width: float = 1.0, height: float = 1.0, depth: float = 1.0, *, radius: float = 0.0,
        segments: int = ROUND_SEGMENTS, material: Material | str | None = None, name: str | None = None) -> Mesh:
    """A box: six square-cornered faces, or with its edges and corners rounded.

    Parameters
    ----------
    width, height, depth : float, optional
        Sizes along x, y and z. Default to 1.
    radius : float, optional
        Radius of the rounded edges and corners, at most half the smallest size. Defaults to 0, sharp.
    segments : int, optional
        Faces across each rounded edge (a quarter turn), at least 1. Defaults to 4.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        Eight vertices and six quad faces; a rounded box has quads only, some with a repeated corner.

    Raises
    ------
    ValueError
        If a size is not positive, the radius is negative or larger than half the smallest size, or
        *segments* is below 1.

    See Also
    --------
    extrude : A block of any outline, such as a rectangle rounded only in plan.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.box(2, 1, 1).vertices.max(axis=0).tolist()
    [1.0, 0.5, 0.5]
    >>> soft = scene3d.box(2, 1, 1, radius=0.2, segments=3)
    >>> soft.vertices.max(axis=0).tolist(), len(soft.faces)
    ([1.0, 0.5, 0.5], 114)
    """
    _positive(width, height, depth)
    if not 0 <= radius <= min(width, height, depth) / 2:
        raise ValueError(f"radius is between 0 and half the smallest size, got {radius}")
    if segments < 1:
        raise ValueError(f"segments is at least 1, got {segments}")
    if radius > 0:
        return _rounded_box(width, height, depth, radius, segments, material, name)
    corners = np.array([[x, y, z] for z in (-0.5, 0.5) for y in (-0.5, 0.5) for x in (-0.5, 0.5)])
    vertices = corners * (width, height, depth)
    return Mesh(vertices, _outward(vertices, _BOX_FACES), material=material, name=name)


def _rounded_box(width: float, height: float, depth: float, radius: float, segments: int,
                 material: Material | str | None, name: str | None) -> Mesh:
    """A box whose edges are quarter cylinders and corners eighth spheres: a sphere of *radius* split at its
    equator and at four meridians, the pieces pushed out to the box's inner corners."""
    turn = np.linspace(0.0, np.pi / 2, segments + 1)
    longitude = np.concatenate([turn + quarter * np.pi / 2 for quarter in range(4)])
    side_x = np.repeat([1.0, 1.0, -1.0, -1.0], segments + 1)
    side_z = np.repeat([1.0, -1.0, -1.0, 1.0], segments + 1)
    latitude = np.concatenate([turn - np.pi / 2, turn])
    side_y = np.repeat([-1.0, 1.0], segments + 1)
    inner = np.array([width, height, depth]) / 2 - radius
    lat, lon = latitude[:, None], longitude[None, :]
    direction = np.stack([np.cos(lat) * np.sin(lon), np.broadcast_to(np.sin(lat), (len(latitude), len(longitude))),
                          np.cos(lat) * np.cos(lon)], axis=-1)
    center = np.stack(np.broadcast_arrays(side_x[None, :] * inner[0], side_y[:, None] * inner[1],
                                          side_z[None, :] * inner[2]), axis=-1)
    vertices = np.round(center + radius * direction, 15).reshape(-1, 3) + 0.0
    rows, columns = len(latitude), len(longitude)
    ring, step = np.meshgrid(np.arange(rows - 1), np.arange(columns), indexing="ij")
    following = (step + 1) % columns
    bands = np.stack([ring * columns + step, ring * columns + following,
                      (ring + 1) * columns + following, (ring + 1) * columns + step], axis=-1).reshape(-1, 4)
    corners = np.arange(4) * (segments + 1)
    caps = np.stack([corners, (rows - 1) * columns + corners])
    faces = np.concatenate([bands, caps])
    return Mesh(vertices, _outward(vertices, faces), material=material, name=name)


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
    vertices = _clean(radius * np.stack([np.cos(latitude) * np.sin(longitude),
                                         np.broadcast_to(np.sin(latitude), (rings + 1, segments)),
                                         np.cos(latitude) * np.cos(longitude)], axis=-1).reshape(-1, 3))
    ring, step = np.meshgrid(np.arange(rings), np.arange(segments), indexing="ij")
    following = (step + 1) % segments
    faces = np.stack([ring * segments + step, ring * segments + following,
                      (ring + 1) * segments + following, (ring + 1) * segments + step], axis=-1).reshape(-1, 4)
    return Mesh(vertices, _outward(vertices, faces), material=material, name=name, shading="smooth")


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


@SHAPES3D.register
def prism(sides: int = PRISM_SIDES, radius: float = 0.5, height: float = 1.0, *, material: Material | str | None = None,
          name: str | None = None) -> Mesh:
    """A column whose ends are regular polygons, standing along y: a triangular, square or hexagonal prism.

    Parameters
    ----------
    sides : int, optional
        Corners of the end polygons, at least 3. Defaults to 6.
    radius : float, optional
        Distance from the axis to each corner. Defaults to 0.5.
    height : float, optional
        Length along y. Defaults to 1.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        ``2 * sides`` vertices, a polygon at each end (facing up and down) and a quad per side; one side
        faces the front (+z).

    Raises
    ------
    ValueError
        If the radius or the height is not positive or there are fewer than 3 sides.

    See Also
    --------
    extrude : A prism of any outline.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> hexagon = scene3d.prism(6, radius=1, height=2)
    >>> hexagon.face_sizes.tolist()
    [6, 6, 4, 4, 4, 4, 4, 4]
    >>> [round(value, 6) for value in hexagon.vertices[:, 1].tolist()][:2], round(float(hexagon.vertices[:, 0].max()), 6)
    ([-1.0, -1.0], 1.0)
    """
    _positive(radius, height)
    if sides < 3:
        raise ValueError(f"a prism has at least 3 sides, got {sides}")
    angle = 2 * np.pi * (np.arange(sides) + 0.5) / sides
    ring = np.stack([radius * np.sin(angle), np.zeros(sides), radius * np.cos(angle)], axis=-1)
    vertices = np.round(np.concatenate([ring - (0, height / 2, 0), ring + (0, height / 2, 0)]), 15) + 0.0
    order = np.arange(sides)
    following = (order + 1) % sides
    faces = [order[::-1].tolist(), (order + sides).tolist(),
             *np.stack([order, following, following + sides, order + sides], axis=-1).tolist()]
    return Mesh(vertices, faces, material=material, name=name)


@SHAPES3D.register
def extrude(outline: Geometry | ArrayLike, depth: float = 1.0, *, material: Material | str | None = None,
            name: str | None = None) -> Mesh:
    """A solid made by pushing a flat outline back and front along z: a letter, a logo, a keycap in plan.

    Parameters
    ----------
    outline : shape, PathData, str or array_like
        The outline. Points ``(N, 2)`` are one closed outline in the world's xy plane, y up; a shape, path
        data or a path string is read as drawn on the page, y down, so it stands upright facing the front,
        and may have several pieces and holes (a ring, the letters of a word), its curves cut into
        straight pieces.
    depth : float, optional
        Thickness along z, centered on ``z = 0``. Defaults to 1.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        For each piece, a polygon facing the front (+z), one facing the back and a quad per edge of its
        outline and of its holes; the outline keeps its x and y.

    Raises
    ------
    ValueError
        If the depth is not positive, or the outline has fewer than three distinct corners or encloses no area.

    See Also
    --------
    prism : A regular polygon extruded along y.
    text : Words as a solid.

    Notes
    -----
    A contour inside an odd number of others is a hole (the even-odd rule), whatever its direction. Each
    hole is joined to its piece by a cut of no width, so a front or back is one polygon however many holes
    it has.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> wedge = scene3d.extrude([(0, 0), (2, 0), (0, 1)], depth=0.5)
    >>> wedge.face_sizes.tolist(), wedge.vertices[:, 2].max().item()
    ([3, 3, 4, 4, 4], 0.25)
    >>> key = scene3d.extrude(svg.rect(0, 0, 1, 1, rx=0.2), depth=0.3)
    >>> key.vertices[:, 1].min().item(), key.vertices[:, 1].max().item()
    (-1.0, 0.0)

    A frame: a square with a square hole has a front, a back and eight walls:

    >>> frame = scene3d.extrude("M0 0 H4 V4 H0 Z M1 1 H3 V3 H1 Z", depth=0.5)
    >>> len(frame.faces)
    10
    """
    from .._outlines import nest, outline_contours, solid

    _positive(depth)
    contours = outline_contours(outline)
    if sum(len(contour) for contour in contours) < 3:
        raise ValueError(f"an outline to extrude has at least 3 distinct corners, got {sum(map(len, contours))}")
    pieces = nest(contours)
    if not pieces:
        raise ValueError("the outline to extrude encloses no area")
    vertices, faces = solid(pieces, depth)
    return Mesh(vertices, faces, material=material, name=name)


@SHAPES3D.register
def text(content: str, depth: float = 0.2, *, size: float = 1.0, material: Material | str | None = None,
         name: str | None = None, **properties: Any) -> Mesh:
    """Words as a solid: the outlines of the text's letters pushed back and front along z.

    Parameters
    ----------
    content : str
        The words, one line.
    depth : float, optional
        Thickness along z, centered on ``z = 0``. Defaults to 0.2.
    size : float, optional
        The font size in world units (about the height of a line). Defaults to 1.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.
    **properties
        Font attributes of the text in Python spelling (``font_family``, ``font_weight``, ``font_style``,
        ``letter_spacing``...), as for :class:`~svgwriter.Text`.

    Returns
    -------
    Mesh
        The letters, reading along +x and standing up along +y, facing the front (+z), their box centered on
        the origin.

    Raises
    ------
    ValueError
        If the depth or size is not positive, or the text draws nothing (empty or only spaces).

    See Also
    --------
    extrude : Any outline as a solid.
    Label3D : Flat text that faces the camera.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> word = scene3d.text("Hi", depth=0.25)
    >>> word.vertices[:, 2].max().item()
    0.125
    >>> low, high = word.bounds
    >>> [round(a + b, 6) for a, b in zip(low, high)]
    [0.0, 0.0, 0.0]
    """
    from ....model.elements import Text
    from .._outlines import nest, outline_contours, solid

    _positive(depth, size)
    outline = Text(content, font_size=float(size), **properties).outline()
    pieces = nest(outline_contours(outline))
    if not pieces:
        raise ValueError(f"the text {content!r} draws nothing")
    vertices, faces = solid(pieces, depth)
    middle = (vertices.max(axis=0) + vertices.min(axis=0)) / 2
    return Mesh(vertices - (middle[0], middle[1], 0.0) + 0.0, faces, material=material, name=name)


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())


def _ring(sides: int, radius: float, y: float) -> np.ndarray:
    """*sides* corners round the y axis at height *y*, one side facing the front (+z), as in :func:`prism`."""
    angle = 2 * np.pi * (np.arange(sides) + 0.5) / sides
    return np.stack([radius * np.sin(angle), np.full(sides, y), radius * np.cos(angle)], axis=-1)


def _clean(vertices: np.ndarray) -> np.ndarray:
    return np.round(vertices, 15) + 0.0


@SHAPES3D.register
def cylinder(radius: float = 0.5, height: float = 1.0, *, segments: int = SPHERE_SEGMENTS,
             material: Material | str | None = None, name: str | None = None) -> Mesh:
    """An upright round column, standing along y: a can, a pillar, a coin (with a small height).

    Parameters
    ----------
    radius : float, optional
        Radius. Defaults to 0.5.
    height : float, optional
        Length along y. Defaults to 1.
    segments : int, optional
        Faces around the side, at least 3. Defaults to 32.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        A *segments*-sided prism: a polygon at each end and a quad per segment.

    Raises
    ------
    ValueError
        If the radius or the height is not positive or there are fewer than 3 segments.

    See Also
    --------
    prism : A column with a few flat sides.
    capsule : A column with round ends.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> can = scene3d.cylinder(1, 2, segments=12)
    >>> can.face_sizes.tolist()[:3], len(can.faces)
    ([12, 12, 4], 14)

    The side shades round and the ends stay flat: smooth shading splits the corners where they meet.

    >>> can.shading, len(can.vertices)
    ('smooth', 48)
    """
    if segments < 3:
        raise ValueError(f"a cylinder has at least 3 segments, got {segments}")
    column = prism(segments, radius, height)
    return Mesh(column.vertices, column.face_list(), material=material, name=name, shading="smooth")


def _cone(sides: int, radius: float, height: float, material: Material | str | None, name: str | None,
          *, smooth: bool = False) -> Mesh:
    _positive(radius, height)
    if sides < 3:
        raise ValueError(f"a cone or pyramid has at least 3 sides, got {sides}")
    base = _ring(sides, radius, -height / 2)
    vertices = _clean(np.concatenate([base, [[0.0, height / 2, 0.0]]]))
    order = np.arange(sides)
    following = (order + 1) % sides
    faces = [order[::-1].tolist(), *np.stack([order, following, np.full(sides, sides)], axis=-1).tolist()]
    return Mesh(vertices, faces, material=material, name=name, shading="smooth" if smooth else None)


@SHAPES3D.register
def cone(radius: float = 0.5, height: float = 1.0, *, segments: int = SPHERE_SEGMENTS,
         material: Material | str | None = None, name: str | None = None) -> Mesh:
    """A round base narrowing to a point straight above it, standing along y.

    Parameters
    ----------
    radius : float, optional
        Radius of the base. Defaults to 0.5.
    height : float, optional
        Length along y, base to tip. Defaults to 1.
    segments : int, optional
        Faces around the side, at least 3. Defaults to 32.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        The base polygon, facing down, and a triangle per segment meeting at the tip.

    Raises
    ------
    ValueError
        If the radius or the height is not positive or there are fewer than 3 segments.

    See Also
    --------
    pyramid : A few flat sides instead of a round one.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> tip = scene3d.cone(1, 2, segments=8)
    >>> tip.face_sizes.tolist()[:2], float(tip.vertices[:, 1].max())
    ([8, 3], 1.0)

    The side shades round, the base flat:

    >>> tip.shading
    'smooth'
    """
    return _cone(segments, radius, height, material, name, smooth=True)


@SHAPES3D.register
def pyramid(sides: int = 4, radius: float = 0.5, height: float = 1.0, *, material: Material | str | None = None,
            name: str | None = None) -> Mesh:
    """A regular polygon base rising to a point, standing along y: square by default.

    Parameters
    ----------
    sides : int, optional
        Corners of the base, at least 3. Defaults to 4.
    radius : float, optional
        Distance from the axis to each corner of the base. Defaults to 0.5.
    height : float, optional
        Length along y, base to tip. Defaults to 1.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        The base, facing down, and a triangle per side; one side faces the front (+z).

    Raises
    ------
    ValueError
        If the radius or the height is not positive or there are fewer than 3 sides.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> scene3d.pyramid().face_sizes.tolist()
    [4, 3, 3, 3, 3]
    """
    return _cone(sides, radius, height, material, name)


@SHAPES3D.register
def torus(radius: float = 0.5, tube: float = 0.2, *, segments: int = SPHERE_SEGMENTS, rings: int = SPHERE_RINGS,
          material: Material | str | None = None, name: str | None = None) -> Mesh:
    """A ring doughnut lying flat on the ground (the xz plane), its hole along y.

    Parameters
    ----------
    radius : float, optional
        From the center to the middle of the tube. Defaults to 0.5.
    tube : float, optional
        Radius of the tube, below *radius*. Defaults to 0.2.
    segments : int, optional
        Faces around the ring, at least 3. Defaults to 32.
    rings : int, optional
        Faces around the tube, at least 3. Defaults to 16.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        ``segments * rings`` quad faces.

    Raises
    ------
    ValueError
        If a radius is not positive, the tube is not thinner than the ring or there are too few faces.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> ring = scene3d.torus(1, 0.25, segments=8, rings=8)
    >>> ring.faces.shape, np.ptp(ring.vertices, axis=0).round(6).tolist()
    ((64, 4), [2.5, 0.5, 2.5])
    """
    _positive(radius, tube)
    if tube >= radius:
        raise ValueError(f"the tube ({tube}) must be thinner than the ring's radius ({radius})")
    if segments < 3 or rings < 3:
        raise ValueError(f"a torus needs segments >= 3 and rings >= 3, got {segments} and {rings}")
    around = np.linspace(0, 2 * np.pi, segments, endpoint=False)[:, None]
    across = np.linspace(0, 2 * np.pi, rings, endpoint=False)[None, :]
    reach = radius + tube * np.cos(across)
    vertices = _clean(np.stack([reach * np.sin(around), np.broadcast_to(tube * np.sin(across), (segments, rings)),
                                reach * np.cos(around)], axis=-1).reshape(-1, 3))
    step, band = np.meshgrid(np.arange(segments), np.arange(rings), indexing="ij")
    after, next_band = (step + 1) % segments, (band + 1) % rings
    faces = np.stack([step * rings + band, step * rings + next_band, after * rings + next_band, after * rings + band],
                     axis=-1).reshape(-1, 4)
    polygons = vertices[faces]
    centers = polygons.mean(axis=1)
    rim = np.stack([np.sin(around[:, 0]), np.zeros(segments), np.cos(around[:, 0])], axis=-1) * radius
    outward = centers - np.repeat(rim, rings, axis=0)
    inward = (face_normals(polygons) * outward).sum(axis=1) < 0
    return Mesh(vertices, np.where(inward[:, None], faces[:, ::-1], faces), material=material, name=name,
                shading="smooth")


@SHAPES3D.register
def capsule(radius: float = 0.25, height: float = 1.0, *, segments: int = SPHERE_SEGMENTS, rings: int = SPHERE_RINGS,
            material: Material | str | None = None, name: str | None = None) -> Mesh:
    """A column with half a ball at each end, standing along y: a pill, a rounded post.

    Parameters
    ----------
    radius : float, optional
        Radius of the column and its round ends. Defaults to 0.25.
    height : float, optional
        Length along y, both ends included; at least twice the radius. Defaults to 1.
    segments : int, optional
        Faces around the column, at least 3. Defaults to 32.
    rings : int, optional
        Bands from end to end across the two round ends, at least 2. Defaults to 16.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        Quad faces: those of a sphere split at its equator, with one band of column between the halves.

    Raises
    ------
    ValueError
        If a size is not positive, the height is below twice the radius or there are too few faces.

    See Also
    --------
    cylinder : Flat ends.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> pill = scene3d.capsule(0.5, 3, segments=8, rings=4)
    >>> pill.faces.shape, np.ptp(pill.vertices, axis=0).round(6).tolist()
    ((40, 4), [1.0, 3.0, 1.0])
    """
    _positive(radius, height)
    if height < 2 * radius:
        raise ValueError(f"a capsule is at least twice its radius tall, got height {height} and radius {radius}")
    if segments < 3 or rings < 2:
        raise ValueError(f"a capsule needs segments >= 3 and rings >= 2, got {segments} and {rings}")
    half = max(int(rings) // 2, 1)
    latitude = np.concatenate([np.linspace(-np.pi / 2, 0, half + 1), np.linspace(0, np.pi / 2, half + 1)])[:, None]
    shift = np.where(np.arange(2 * half + 2) <= half, -(height / 2 - radius), height / 2 - radius)[:, None]
    longitude = np.linspace(0, 2 * np.pi, segments, endpoint=False)[None, :]
    count = 2 * half + 2
    vertices = _clean(np.stack([radius * np.cos(latitude) * np.sin(longitude),
                                np.broadcast_to(radius * np.sin(latitude) + shift, (count, segments)),
                                radius * np.cos(latitude) * np.cos(longitude)], axis=-1).reshape(-1, 3))
    ring, step = np.meshgrid(np.arange(count - 1), np.arange(segments), indexing="ij")
    following = (step + 1) % segments
    faces = np.stack([ring * segments + step, ring * segments + following,
                      (ring + 1) * segments + following, (ring + 1) * segments + step], axis=-1).reshape(-1, 4)
    return Mesh(vertices, _outward(vertices, faces), material=material, name=name, shading="smooth")
