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
    from ....model.transform.matrix3d import Matrix3D
    from ....types import ArrayLike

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
    visible : bool, optional
        Whether the mesh is drawn. Defaults to True.
    render_order : int, optional
        Which of two coplanar faces of different meshes shows: the higher order paints on top, so a
        decal laid on a wall wins. Ties go to the material :attr:`~svgwriter.scene3d.Material.render_order`.
        Defaults to 0.

    Raises
    ------
    ValueError
        If the arrays have the wrong shape or a face names a missing vertex.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> triangle = scene3d.Mesh([[0, 0, 0], [1, 0, 0], [0, 1, 0]], [[0, 1, 2]], material="flat")
    >>> triangle.face_normals.tolist()
    [[0.0, 0.0, 1.0]]
    """

    def __init__(self, vertices: ArrayLike, faces: ArrayLike, *, material: Material | str | None = None,
                 name: str | None = None, visible: bool = True, render_order: int = 0) -> None:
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
        return Mesh(points, faces, material=self.material, name=self.name, visible=self.visible,
                    render_order=self.render_order)
