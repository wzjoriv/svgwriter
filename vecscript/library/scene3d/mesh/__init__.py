"""
Meshes: vertices, polygon faces and a material, placed in a world like any :class:`~vecscript.scene3d.Node`.

Primitives (``box``, ``sphere``, ``plane``) live in :mod:`vecscript.library.scene3d.mesh.primitives` and in
``vs.registry.shape3d``.
"""

from __future__ import annotations

from functools import cached_property
from typing import TYPE_CHECKING

import numpy as np

from .._constants import CREASE_ANGLE, NORMAL_TOLERANCE, SHADINGS
from .._kept import remade
from .._math import (
    as_degrees,
    as_matrix_3d,
    as_point_3d,
    face_normals,
    transform_normals,
    transform_points,
    unit,
)
from ..materials import Material, as_material
from ..world import Node
from ._smooth import smooth_normals
from ._winding import MeshNormals

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ....model.elements import Path
    from ....model.transform.matrix3d import Matrix3D
    from ....types import AngleLike, ArrayLike, ColorLike, LengthLike, MeshShading, Point3DLike
    from ..bbox import Point3D
    from ._measures import Topology

__all__ = ["Mesh"]


class Mesh(MeshNormals, Node):
    """A surface made of flat polygons, painted with a material.

    Faces list vertex indices counter-clockwise as seen from outside; that side is the front, and
    faces seen from behind are skipped unless the material is double-sided. Faces may have different
    numbers of corners (triangles, quads and larger polygons in one mesh); a corner may repeat.

    Parameters
    ----------
    vertices : array_like
        Corner positions, shape ``(N, 3)``; coordinates may be lengths with a unit (``"1cm"``).
    faces : array_like or sequence of sequence of int
        Vertex indices: an ``(M, K)`` array with ``K >= 3``, or one sequence of at least three indices per
        face, of any lengths.
    material : Material or str, optional
        A material, or the name of a registered one. Defaults to None, a :class:`~vecscript.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.
    face_colors : sequence of color or array_like, optional
        A base color for each face in place of the material's color, which still shades them: one color per
        face, or an ``(M, 3)`` array of red, green and blue from 0 to 1 (a color ramp over a terrain, a
        heat map on a part). Defaults to None, the material's color on every face.
    visible : bool, optional
        Whether the mesh is drawn. Defaults to True.
    render_order : int, optional
        Which of two coplanar faces of different meshes shows: the higher order paints on top, so a
        decal laid on a wall wins. Ties go to the material :attr:`~vecscript.scene3d.Material.render_order`.
        Defaults to 0.
    vertex_normals : array_like, optional
        The direction the surface faces at each vertex, shape ``(N, 3)``, scaled to length 1, as a model
        file gives them: the faces shade smoothly between them. Defaults to None.
    shading : {"flat", "smooth"}, optional
        ``"smooth"`` works the vertex normals out from the faces: each vertex's faces averaged by the angle
        they make at it, so a rounded surface shades without visible facets while edges sharper than
        *crease* stay sharp. Defaults to None: ``"smooth"`` when *vertex_normals* are given, else ``"flat"``,
        each face one tone.
    crease : float or angle, optional
        With smooth shading, the largest angle in degrees between neighbouring faces that still shade as one
        surface. Defaults to 30.

    Raises
    ------
    ValueError
        If the arrays have the wrong shape, a face has fewer than three corners or names a missing vertex,
        the face colors do not match the faces, the normals do not match the vertices, both
        *vertex_normals* and *shading* are given, or the crease is not between 0 and 180.

    Notes
    -----
    Smooth shading copies each vertex where faces meet at more than the crease angle, one copy per side,
    so :attr:`vertices` may hold more corners than were given; faces name the copies. Doing it again on
    the result changes nothing, so a saved view keeps the rule, not the normals.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> triangle = scene3d.Mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], material="flat")
    >>> triangle.face_normals.tolist()
    [[0.0, 0.0, 1.0]]
    >>> scene3d.Mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], face_colors=["red"]).face_colors.tolist()
    [[1.0, 0.0, 0.0]]

    A house front: a square wall under a triangular gable, one quad and one triangle:

    >>> house = scene3d.Mesh([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [1, 3, 0]], [[0, 1, 2, 3], [3, 2, 4]])
    >>> house.face_sizes.tolist()
    [4, 3]

    A triangle that bulges towards its first corner:

    >>> bent = scene3d.Mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], vertex_normals=[[-1, -1, 1], [0, 0, 1], [0, 0, 1]])
    >>> bent.vertex_normals[0].round(3).tolist()
    [-0.577, -0.577, 0.577]

    A box with smooth shading keeps its edges (they turn by 90 degrees), a looser crease rounds them:

    >>> len(scene3d.Mesh(scene3d.box().vertices, scene3d.box().faces, shading="smooth").vertices)
    24
    >>> len(scene3d.Mesh(scene3d.box().vertices, scene3d.box().faces, shading="smooth", crease=100).vertices)
    8
    """

    _REMADE = ("_vertices", "_faces", "_sizes", "_face_colors", "_vertex_normals", "_pieces", "_crease", "_derived")

    @remade
    def __init__(self, vertices: ArrayLike, faces: ArrayLike, *, material: Material | str | None = None,
                 name: str | None = None, face_colors: Sequence[ColorLike] | ArrayLike | None = None,
                 visible: bool = True, render_order: int = 0, vertex_normals: ArrayLike | None = None,
                 shading: MeshShading | None = None, crease: AngleLike = CREASE_ANGLE) -> None:
        super().__init__(name=name, visible=visible)
        self.render_order: int = int(render_order)
        points = _as_vertices(vertices)
        crease = as_degrees(crease, "crease")
        if points.ndim != 2 or points.shape[1] != 3:
            raise ValueError(f"vertices have shape (N, 3), got {points.shape}")
        corners, sizes = _face_table(faces)
        if corners.size and (corners.min() < 0 or corners.max() >= len(points)):
            raise ValueError(f"faces name vertices 0 to {len(points) - 1} only")
        if shading is not None and shading not in SHADINGS:
            raise ValueError(f"shading is one of {', '.join(map(repr, SHADINGS))}, got {shading!r}")
        if shading is not None and vertex_normals is not None:
            raise ValueError("give vertex_normals or shading, not both: given normals shade smoothly")
        if not 0 <= crease <= 180:
            raise ValueError(f"crease is an angle from 0 to 180 degrees, got {crease}")
        self._crease = float(crease)
        self._derived = shading == "smooth"
        derived = None
        if self._derived and len(corners):
            counts = np.full(len(corners), corners.shape[1], dtype=np.intp) if sizes is None else sizes
            points, corners, derived = smooth_normals(points, corners, counts, self._crease)
            derived.setflags(write=False)
        points.setflags(write=False)
        corners.setflags(write=False)
        self._vertices = points
        self._faces = corners
        self._sizes = sizes
        self.material: Material = as_material(material)
        self._face_colors = None if face_colors is None else as_face_colors(face_colors, len(corners))
        self._vertex_normals = derived if vertex_normals is None else _as_normals(vertex_normals, len(points))
        self._pieces: tuple[list[np.ndarray], np.ndarray] | None | bool = False

    def __repr__(self) -> str:
        label = f" {self.name!r}" if self.name else ""
        return f"<Mesh{label} with {len(self.vertices)} vertices and {len(self.faces)} faces>"

    @property
    def vertices(self) -> np.ndarray:
        """Corner positions ``(N, 3)`` in the mesh's own coordinates (read-only).

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().vertices.shape
        (8, 3)
        """
        return self._current()._vertices

    @property
    def faces(self) -> np.ndarray:
        """Vertex indices of each face ``(M, K)`` (read-only), ``K`` the most corners of any face.

        A face with fewer corners repeats its last index to fill its row; :attr:`face_sizes` says how
        many corners each face has.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().faces.shape
        (6, 4)
        >>> scene3d.Mesh([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], [[0, 1, 2, 3], [0, 2, 3]]).faces.tolist()
        [[0, 1, 2, 3], [0, 2, 3, 3]]
        """
        return self._current()._faces

    @property
    def face_sizes(self) -> np.ndarray:
        """The number of corners of each face ``(M,)`` (read-only).

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().face_sizes.tolist()
        [4, 4, 4, 4, 4, 4]
        """
        mesh = self._current()
        if mesh._sizes is None:
            sizes = np.full(len(mesh._faces), mesh._faces.shape[1], dtype=np.intp)
            sizes.setflags(write=False)
            return sizes
        return mesh._sizes

    def face_list(self) -> list[list[int]]:
        """The vertex indices of each face, each as long as the face's corners.

        Returns
        -------
        list of list of int
            One list per face.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.Mesh([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], [[0, 1, 2, 3], [0, 2, 3]]).face_list()
        [[0, 1, 2, 3], [0, 2, 3]]
        """
        return [row[:size].tolist() for row, size in zip(self.faces, self.face_sizes, strict=True)]

    @property
    def face_colors(self) -> np.ndarray | None:
        """Base color of each face ``(M, 3)``, red, green and blue from 0 to 1, or None for the material's (read-only).

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().face_colors is None
        True
        """
        return self._current()._face_colors

    @property
    def vertex_normals(self) -> np.ndarray | None:
        """Unit normals ``(N, 3)`` at the vertices in the mesh's own coordinates, or None for flat faces (read-only).

        The given ones, or with ``shading="smooth"`` the ones worked out from the faces. To a parent's
        coordinates they turn with the inverse transpose of the transform's linear part, so they stay at
        right angles to the surface under uneven scales.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript import scene3d
        >>> ball = scene3d.sphere(2, segments=16, rings=8)
        >>> outward = np.einsum("ij,ij->i", ball.vertex_normals, ball.vertices / 2)
        >>> bool(outward.min() > 0.97), scene3d.box().vertex_normals is None
        (True, True)
        """
        return self._current()._vertex_normals

    @property
    def shading(self) -> MeshShading:
        """``"smooth"`` when the mesh has vertex normals (given or worked out from its faces), else ``"flat"``.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.sphere().shading, scene3d.box().shading
        ('smooth', 'flat')
        """
        return "flat" if self.vertex_normals is None else "smooth"

    @property
    def crease(self) -> float:
        """The largest angle in degrees between neighbouring faces that smooth shading rounds over.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.sphere().crease
        30.0
        """
        return self._crease

    @property
    def face_normals(self) -> np.ndarray:
        """Unit normals ``(M, 3)`` of the faces in the mesh's own coordinates, pointing out of the front.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.plane().face_normals.tolist()
        [[0.0, 1.0, 0.0]]
        """
        mesh = self._current()
        return unit(face_normals(mesh._vertices[mesh._faces]))

    @cached_property
    def _topology(self) -> Topology:
        from ._measures import topology

        sizes = self._sizes if self._sizes is not None else np.full(len(self._faces), self._faces.shape[1], dtype=np.intp)
        return topology(self._vertices, self._faces, sizes)

    @property
    def closed(self) -> bool:
        """Whether the mesh is a closed surface: every edge has a face on each side, running opposite ways.

        Corners at the same position count as one, so a sphere's poles and a lathe's seam close it.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box().closed, scene3d.sphere().closed, scene3d.plane().closed
        (True, True, False)
        """
        return self._current()._topology.closed

    @property
    def area(self) -> float:
        """The surface area of all faces, in square world units of the mesh's own coordinates.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box(2, 1, 1).area
        10.0
        """
        from ._measures import area

        mesh = self._current()
        found = mesh._topology
        return area(mesh._vertices, found.triangles, mesh.face_normals[found.owners])

    @property
    def volume(self) -> float:
        """The volume a closed mesh holds, in cubic world units of its own coordinates.

        Raises
        ------
        ValueError
            If the mesh is not :attr:`closed`.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.box(2, 1, 3).volume
        6.0
        >>> round(scene3d.sphere(1, segments=64, rings=32).volume, 2)
        4.17
        """
        from ._measures import volume_and_centroid

        mesh = self._current()
        found = mesh._topology
        if not found.closed:
            raise ValueError(f"{self!r} is not closed, so it holds no volume; see Mesh.closed")
        return abs(volume_and_centroid(mesh._vertices, found.triangles)[0])

    @property
    def centroid(self) -> Point3D:
        """The middle of the mesh's mass: of its volume when :attr:`closed`, else of its surface, in the mesh's own
        coordinates (assigning it to another node's point converts it, as for :attr:`bbox` points).

        Examples
        --------
        >>> from vecscript import scene3d
        >>> [round(v, 6) + 0.0 for v in scene3d.cone(1, 2).centroid]
        [0.0, -0.5, 0.0]
        """
        from .._spaced import spaced_point
        from ..bbox import Point3D
        from ._measures import surface_centroid, volume_and_centroid

        mesh = self._current()
        found = mesh._topology
        if found.closed:
            point = volume_and_centroid(mesh._vertices, found.triangles)[1]
        else:
            point = surface_centroid(mesh._vertices, found.triangles, mesh.face_normals[found.owners])
        return spaced_point(Point3D(*(float(value) + 0.0 for value in point)), self)

    def section(self, normal: str | Point3DLike = "y", at: LengthLike = 0.0) -> Path:
        """The outline where a plane cuts the mesh, as a flat path: a cross-section.

        Parameters
        ----------
        normal : {"x", "y", "z"} or (float, float, float), optional
            The direction the plane faces; the path is drawn as seen from that side (``"y"``: from above,
            x to the right and the back up the page; ``"z"``: from the front; ``"x"``: from the right).
            Defaults to ``"y"``.
        at : float or length, optional
            Where the plane is along *normal*, from the mesh's origin. Defaults to 0.

        Returns
        -------
        Path
            One closed subpath per loop of the cut, holes included (even-odd fill), in the mesh's own units
            with y down; empty when the plane misses the mesh.

        See Also
        --------
        projection : The outline of the whole mesh seen from one side.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> ring = scene3d.torus(1, 0.25, segments=16, rings=8)
        >>> cut = ring.section("y", 0)
        >>> len(cut.d.subpaths()), round(cut.bbox.width, 3)
        (2, 2.5)
        """
        from ._slicing import section

        return section(self, normal, at)

    def projection(self, direction: str | Point3DLike = "top") -> Path:
        """The outline of the mesh seen from far away along *direction*: its footprint or its silhouette.

        Parameters
        ----------
        direction : {"top", "bottom", "front", "back", "left", "right"} or (float, float, float), optional
            The side to look from, or a direction pointing from the mesh towards the eye. Defaults to
            ``"top"``, the footprint.

        Returns
        -------
        Path
            The outline, holes included, in the mesh's own units with y down.

        See Also
        --------
        section : The outline where one plane cuts the mesh.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> shape = scene3d.box(2, 1, 3)
        >>> shape.projection("top").bbox
        BBox(x=-1.0, y=-1.5, width=2.0, height=3.0)
        """
        from ._slicing import projection

        return projection(self, direction)

    def _convex_split(self) -> tuple[list[np.ndarray], np.ndarray] | None:
        """Faces that are not convex cut into convex pieces: their vertex indices and the face each piece is
        part of, every convex face as itself; None when all faces are convex (worked out once)."""
        mesh = self._current()
        if mesh is not self:
            return mesh._convex_split()
        if self._pieces is not False:
            return self._pieces  # type: ignore[return-value]
        from ._convex import convex_pieces

        polygons = self._vertices[self._faces]
        before = polygons - np.roll(polygons, 1, axis=1)
        after = np.roll(polygons, -1, axis=1) - polygons
        turns = np.einsum("fkc,fc->fk", np.cross(before, after), unit(face_normals(polygons)))
        scale = np.linalg.norm(before, axis=2) * np.linalg.norm(after, axis=2)
        bent = np.flatnonzero((turns < -1e-9 * np.maximum(scale, 1e-300)).any(axis=1))
        result = None
        if len(bent):
            corners = self.face_list()
            pieces: list[np.ndarray] = []
            owners: list[int] = []
            cut = set(bent.tolist())
            for number, face in enumerate(corners):
                parts = convex_pieces(self._vertices[face]) if number in cut else None
                if parts is None:
                    pieces.append(np.asarray(face, dtype=np.intp))
                    owners.append(number)
                else:
                    pieces.extend(np.asarray(face, dtype=np.intp)[part] for part in parts)
                    owners.extend([number] * len(parts))
            result = (pieces, np.asarray(owners, dtype=np.intp))
        self._pieces = result
        return result

    @remade
    def transformed(self, matrix: Matrix3D | ArrayLike) -> Mesh:
        """A new mesh with *matrix* baked into its vertices (same faces, material and name, no transform).

        Parameters
        ----------
        matrix : Matrix3D or array_like
            A :class:`~vecscript.Matrix3D` or a ``(4, 4)`` array read row by row.

        Returns
        -------
        Mesh
            The moved copy; this mesh is unchanged.

        Examples
        --------
        >>> import vecscript as vs
        >>> from vecscript import scene3d
        >>> scene3d.box().transformed(vs.Matrix3D.scale(2, 2, 2)).vertices.max().item()
        1.0
        """
        grid = np.asarray(as_matrix_3d(matrix))
        mesh = self._current()
        points = transform_points(grid, mesh._vertices)
        normals = None if mesh._vertex_normals is None or mesh._derived else transform_normals(grid, mesh._vertex_normals)
        faces: np.ndarray | list[list[int]] = mesh._faces
        if np.linalg.det(grid[:3, :3]) < 0:
            faces = [face[::-1] for face in mesh.face_list()] if mesh._sizes is not None else mesh._faces[:, ::-1]
        return Mesh(points, faces, material=self.material, name=self.name, face_colors=mesh._face_colors,
                    visible=self.visible, render_order=self.render_order, vertex_normals=normals,
                    shading="smooth" if mesh._derived else None, crease=mesh._crease)


def _as_normals(values: ArrayLike, count: int) -> np.ndarray:
    """*values* as read-only unit normals ``(count, 3)``; normals already of length 1 are kept to the last digit."""
    normals = np.array(values, dtype=float)
    if normals.shape != (count, 3):
        raise ValueError(f"vertex_normals has one normal per vertex, shape ({count}, 3), got {normals.shape}")
    if not np.allclose(np.linalg.norm(normals, axis=1), 1.0, rtol=0.0, atol=NORMAL_TOLERANCE):
        normals = unit(normals)
    normals.setflags(write=False)
    return normals


def _face_table(faces: ArrayLike | Sequence[Sequence[int]]) -> tuple[np.ndarray, np.ndarray | None]:
    """*faces* as an ``(M, K)`` index table, shorter faces padded with their last index, and their sizes
    (None when every face has ``K`` corners)."""
    try:
        corners = np.array(faces, dtype=np.intp)
    except ValueError:
        rows = [np.asarray(face, dtype=np.intp).reshape(-1) for face in faces]  # type: ignore[union-attr]
    else:
        if corners.ndim != 2 or corners.shape[1] < 3:
            raise ValueError(f"faces have shape (M, K) with K >= 3 corners, got {corners.shape}")
        return corners, None
    sizes = np.fromiter((len(row) for row in rows), dtype=np.intp, count=len(rows))
    if sizes.min() < 3:
        raise ValueError(f"every face has at least 3 corners, face {int(sizes.argmin())} has {int(sizes.min())}")
    widest = int(sizes.max())
    table = np.stack([np.pad(row, (0, widest - len(row)), mode="edge") for row in rows])
    sizes.setflags(write=False)
    return table, sizes


def as_face_colors(values: Sequence[ColorLike] | ArrayLike, count: int, unit: str = "face") -> np.ndarray:
    """*values*, one color per *unit*, as a read-only ``(count, 3)`` array of red, green and blue from 0 to 1."""
    from ....model.color import as_color

    if isinstance(values, np.ndarray) and values.dtype.kind in "fiu":
        rgb = np.array(values, dtype=float)
    else:
        rgb = np.array([as_color(value).rgb for value in values], dtype=float)  # type: ignore[union-attr]
    if rgb.shape != (count, 3):
        raise ValueError(f"face_colors has one color per {unit}, shape ({count}, 3), got {rgb.shape}")
    rgb.setflags(write=False)
    return rgb


def _as_vertices(vertices: ArrayLike) -> np.ndarray:
    """*vertices* as a float array, coordinates with units (``"1cm"``) converted to world units."""
    try:
        return np.array(vertices, dtype=float)
    except (TypeError, ValueError):
        return np.array([as_point_3d(corner, "vertex") for corner in vertices])  # type: ignore[union-attr]


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
