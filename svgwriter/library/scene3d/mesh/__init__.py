"""
Meshes: vertices, polygon faces and a material, placed in a world like any :class:`~svgwriter.scene3d.Node`.

Primitives (``box``, ``sphere``, ``plane``) live in :mod:`svgwriter.library.scene3d.mesh.primitives` and in
``svg.registry.shape3d``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from .._math import as_matrix_3d, face_normals, transform_points, unit
from ..materials import Material, as_material
from ..world import Node

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ....model.transform.matrix3d import Matrix3D
    from ....types import ArrayLike, ColorLike

__all__ = ["Mesh"]


class Mesh(Node):
    """A surface made of flat polygons, painted with a material.

    Faces list vertex indices counter-clockwise as seen from outside; that side is the front, and
    faces seen from behind are skipped unless the material is double-sided. Every face has the same
    number of corners; a corner may repeat (a triangle written as a quad).

    Parameters
    ----------
    vertices : array_like
        Corner positions, shape ``(N, 3)``.
    faces : array_like
        Vertex indices, shape ``(M, K)`` with ``K >= 3``.
    material : Material or str, optional
        A material, or the name of a registered one. Defaults to None, a :class:`~svgwriter.scene3d.Lambert`.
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
        decal laid on a wall wins. Ties go to the material :attr:`~svgwriter.scene3d.Material.render_order`.
        Defaults to 0.

    Raises
    ------
    ValueError
        If the arrays have the wrong shape, a face names a missing vertex or the face colors do not match
        the faces.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> triangle = scene3d.Mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], material="flat")
    >>> triangle.face_normals.tolist()
    [[0.0, 0.0, 1.0]]
    >>> scene3d.Mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], face_colors=["red"]).face_colors.tolist()
    [[1.0, 0.0, 0.0]]
    """

    def __init__(self, vertices: ArrayLike, faces: ArrayLike, *, material: Material | str | None = None,
                 name: str | None = None, face_colors: Sequence[ColorLike] | ArrayLike | None = None,
                 visible: bool = True, render_order: int = 0) -> None:
        super().__init__(name=name, visible=visible)
        self.render_order: int = int(render_order)
        points = np.array(vertices, dtype=float)
        corners = np.array(faces, dtype=np.intp)
        if points.ndim != 2 or points.shape[1] != 3:
            raise ValueError(f"vertices have shape (N, 3), got {points.shape}")
        if corners.ndim != 2 or corners.shape[1] < 3:
            raise ValueError(f"faces have shape (M, K) with K >= 3 corners, got {corners.shape}")
        if corners.size and (corners.min() < 0 or corners.max() >= len(points)):
            raise ValueError(f"faces name vertices 0 to {len(points) - 1} only")
        points.setflags(write=False)
        corners.setflags(write=False)
        self._vertices = points
        self._faces = corners
        self.material: Material = as_material(material)
        self._face_colors = None if face_colors is None else as_face_colors(face_colors, len(corners))

    def __repr__(self) -> str:
        label = f" {self.name!r}" if self.name else ""
        return f"<Mesh{label} with {len(self._vertices)} vertices and {len(self._faces)} faces>"

    @property
    def vertices(self) -> np.ndarray:
        """Corner positions ``(N, 3)`` in the mesh's own coordinates (read-only).

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.box().vertices.shape
        (8, 3)
        """
        return self._vertices

    @property
    def faces(self) -> np.ndarray:
        """Vertex indices of each face ``(M, K)`` (read-only).

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.box().faces.shape
        (6, 4)
        """
        return self._faces

    @property
    def face_colors(self) -> np.ndarray | None:
        """Base color of each face ``(M, 3)``, red, green and blue from 0 to 1, or None for the material's (read-only).

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.box().face_colors is None
        True
        """
        return self._face_colors

    @property
    def face_normals(self) -> np.ndarray:
        """Unit normals ``(M, 3)`` of the faces in the mesh's own coordinates, pointing out of the front.

        Examples
        --------
        >>> from svgwriter import scene3d
        >>> scene3d.plane().face_normals.tolist()
        [[0.0, 1.0, 0.0]]
        """
        return unit(face_normals(self._vertices[self._faces]))

    def transformed(self, matrix: Matrix3D | ArrayLike) -> Mesh:
        """A new mesh with *matrix* baked into its vertices (same faces, material and name, no transform).

        Parameters
        ----------
        matrix : Matrix3D or array_like
            A :class:`~svgwriter.Matrix3D` or a ``(4, 4)`` array read row by row.

        Returns
        -------
        Mesh
            The moved copy; this mesh is unchanged.

        Examples
        --------
        >>> import svgwriter as svg
        >>> from svgwriter import scene3d
        >>> scene3d.box().transformed(svg.Matrix3D.scale(2, 2, 2)).vertices.max().item()
        1.0
        """
        grid = np.asarray(as_matrix_3d(matrix))
        points = transform_points(grid, self._vertices)
        faces = self._faces if np.linalg.det(grid[:3, :3]) >= 0 else self._faces[:, ::-1]
        return Mesh(points, faces, material=self.material, name=self.name, face_colors=self._face_colors,
                    visible=self.visible, render_order=self.render_order)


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
