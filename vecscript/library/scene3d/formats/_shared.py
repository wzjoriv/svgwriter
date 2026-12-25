"""
What the model file readers and writers share: meshes made from file arrays, meshes cut into triangles or
merged into one, and the sRGB curve.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from .._math import transform_normals, transform_points
from ._constants import LINEAR_GAMMA, LINEAR_KNEE, LINEAR_OFFSET, LINEAR_SLOPE

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ..materials import Material
    from ..mesh import Mesh
    from ..world import Node

__all__ = ["Merged", "color_material", "linear_to_srgb", "make_mesh", "merged", "mesh_colors", "placed_meshes",
           "single", "srgb_to_linear", "triangles"]


@dataclass(frozen=True)
class Merged:
    """Every visible mesh of a node in one: corners in the node's parent frame, faces and their colors.

    Attributes
    ----------
    vertices : numpy.ndarray
        Corner positions ``(N, 3)``.
    faces : list of numpy.ndarray
        Vertex indices of each face.
    colors : numpy.ndarray or None
        Red, green and blue from 0 to 1 per face ``(M, 3)``, or None when every face has the first mesh's
        material color and no face colors were given.
    normals : numpy.ndarray or None
        Unit vertex normals ``(N, 3)``, or None unless every mesh has them.
    """

    vertices: np.ndarray
    faces: list[np.ndarray]
    colors: np.ndarray | None
    normals: np.ndarray | None


def srgb_to_linear(rgb: np.ndarray) -> np.ndarray:
    """sRGB values from 0 to 1 as linear light, the way glTF stores colors.

    Examples
    --------
    >>> import numpy as np
    >>> srgb_to_linear(np.array([0.0, 0.5, 1.0])).round(4).tolist()
    [0.0, 0.214, 1.0]
    """
    rgb = np.clip(np.asarray(rgb, dtype=float), 0.0, 1.0)
    return np.where(rgb <= LINEAR_KNEE, rgb / LINEAR_SLOPE, ((rgb + LINEAR_OFFSET) / (1 + LINEAR_OFFSET)) ** LINEAR_GAMMA)


def linear_to_srgb(linear: np.ndarray) -> np.ndarray:
    """Linear light from 0 to 1 as sRGB values, undoing :func:`srgb_to_linear`.

    Examples
    --------
    >>> import numpy as np
    >>> linear_to_srgb(srgb_to_linear(np.array([0.2, 0.7]))).round(12).tolist()
    [0.2, 0.7]
    """
    linear = np.clip(np.asarray(linear, dtype=float), 0.0, 1.0)
    knee = LINEAR_KNEE / LINEAR_SLOPE
    return np.where(linear <= knee, linear * LINEAR_SLOPE,
                    (1 + LINEAR_OFFSET) * linear ** (1 / LINEAR_GAMMA) - LINEAR_OFFSET)


def color_material(rgb: Sequence[float] | np.ndarray | None, opacity: float = 1.0, *, double_sided: bool = False,
                   flat: bool = False) -> Material:
    """A :class:`~vecscript.scene3d.Lambert` (or :class:`~vecscript.scene3d.Flat`) of a file's color, the
    default color when the file names none.

    Examples
    --------
    >>> color_material((1.0, 0.0, 0.0), 0.5).rgb, color_material(None).opacity
    ((1.0, 0.0, 0.0), 1.0)
    """
    from ....model.color import Color
    from ..materials import Flat, Lambert

    kind = Flat if flat else Lambert
    settings = {"opacity": float(np.clip(opacity, 0.0, 1.0)), "double_sided": double_sided}
    if rgb is None:
        return kind(**settings)
    red, green, blue = (float(value) for value in np.clip(np.asarray(rgb, dtype=float)[:3], 0.0, 1.0))
    return kind(Color(red, green, blue), **settings)


def make_mesh(vertices: np.ndarray, faces: Sequence[Sequence[int]] | np.ndarray, *, name: str | None = None,
              material: Material | None = None, vertex_colors: np.ndarray | None = None,
              face_colors: np.ndarray | None = None, normals: np.ndarray | None = None) -> Mesh:
    """A mesh from file arrays: vertex colors become face colors (each face the mean of its corners), and
    normals of zero length (none given for that vertex) drop the normals.

    Examples
    --------
    >>> import numpy as np
    >>> triangle = make_mesh(np.eye(3), [[0, 1, 2]], vertex_colors=np.eye(3))
    >>> triangle.face_colors.round(3).tolist()
    [[0.333, 0.333, 0.333]]
    """
    from ..mesh import Mesh

    if face_colors is None and vertex_colors is not None:
        colors = np.asarray(vertex_colors, dtype=float)[:, :3]
        face_colors = np.array([colors[np.asarray(face)].mean(axis=0) for face in faces])
    if normals is not None and (np.linalg.norm(normals, axis=1) == 0).any():
        normals = None
    return Mesh(vertices, faces, name=name, material=material,
                face_colors=None if face_colors is None else np.clip(face_colors, 0.0, 1.0), vertex_normals=normals)


def single(nodes: list[Node], name: str | None = None) -> Node:
    """The one node of *nodes* when there is one and no name is asked for, else a group holding them.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> type(single([scene3d.box()])).__name__, len(single([scene3d.box(), scene3d.box()]))
    ('Mesh', 2)
    """
    from ..world import Group3D

    if len(nodes) == 1 and name is None:
        return nodes[0]
    group = Group3D(name=name)
    for node in nodes:
        group.add(node)
    return group


def placed_meshes(node: Node) -> list[tuple[Mesh, np.ndarray]]:
    """Every visible mesh at or below *node* with its matrix to *node*'s parent frame.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> group = scene3d.Group3D()
    >>> _ = group.add(scene3d.box()).translate(2, 0, 0)
    >>> [matrix[0, 3].item() for _, matrix in placed_meshes(group)]
    [2.0]
    """
    from ..mesh import Mesh
    from ..world import placed

    return [(item, matrix) for item, matrix in placed(node, np.eye(4)) if isinstance(item, Mesh)]


def mesh_colors(mesh: Mesh) -> np.ndarray:
    """The base color of each face of *mesh* ``(M, 3)``: its face colors, else its material's color.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> mesh_colors(scene3d.box(material=scene3d.Flat("red")))[0].tolist()
    [1.0, 0.0, 0.0]
    """
    if mesh.face_colors is not None:
        return np.asarray(mesh.face_colors, dtype=float)
    return np.broadcast_to(np.asarray(mesh.material.rgb, dtype=float), (len(mesh.faces), 3))


def triangles(mesh: Mesh) -> tuple[np.ndarray, np.ndarray]:
    """*mesh*'s faces cut into triangles ``(T, 3)`` (convex pieces fanned from their first corner), and the
    face each triangle comes from; triangles with a repeated corner are left out.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> cut, owners = triangles(scene3d.box())
    >>> cut.shape, owners[:4].tolist()
    ((12, 3), [0, 0, 1, 1])
    """
    split = mesh._convex_split()
    if split is None:
        table, sizes = mesh.faces, mesh.face_sizes
        spans = [np.column_stack([table[:, 0], table[:, step], table[:, step + 1]])[sizes > step + 1]
                 for step in range(1, table.shape[1] - 1)]
        owners = [np.flatnonzero(sizes > step + 1) for step in range(1, table.shape[1] - 1)]
        cut = np.concatenate(spans) if spans else np.zeros((0, 3), dtype=np.intp)
        owner = np.concatenate(owners) if owners else np.zeros(0, dtype=np.intp)
        order = np.argsort(owner, kind="stable")
        cut, owner = cut[order], owner[order]
    else:
        pieces, piece_owners = split
        rows: list[list[int]] = []
        found: list[int] = []
        for piece, face in zip(pieces, piece_owners.tolist(), strict=True):
            for step in range(1, len(piece) - 1):
                rows.append([int(piece[0]), int(piece[step]), int(piece[step + 1])])
                found.append(face)
        cut = np.array(rows, dtype=np.intp).reshape(-1, 3)
        owner = np.array(found, dtype=np.intp)
    keep = (cut[:, 0] != cut[:, 1]) & (cut[:, 1] != cut[:, 2]) & (cut[:, 0] != cut[:, 2])
    return cut[keep], owner[keep]


def merged(node: Node, *, cut: bool = False) -> Merged:
    """Every visible mesh at or below *node* as one set of corners and faces in *node*'s parent frame.

    Faces carry colors when meshes differ in color or have face colors, so single-mesh files keep how
    each part looked. With *cut*, the faces are the :func:`triangles` of each mesh.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> pair = scene3d.Group3D()
    >>> _ = pair.add(scene3d.box(material=scene3d.Flat("red")), scene3d.box(material=scene3d.Flat("blue")))
    >>> found = merged(pair)
    >>> found.vertices.shape, len(found.faces), found.colors[[0, -1]].tolist()
    ((16, 3), 12, [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    >>> len(merged(pair, cut=True).faces)
    24
    """
    vertices: list[np.ndarray] = []
    faces: list[np.ndarray] = []
    colors: list[np.ndarray] = []
    normals: list[np.ndarray | None] = []
    start = 0
    for mesh, matrix in placed_meshes(node):
        vertices.append(transform_points(matrix, mesh.vertices))
        normals.append(None if mesh.vertex_normals is None else transform_normals(matrix, mesh.vertex_normals))
        flipped = np.linalg.det(matrix[:3, :3]) < 0
        if cut:
            pieces, owners = triangles(mesh)
            faces.extend((pieces[:, ::-1] if flipped else pieces) + start)
            colors.append(mesh_colors(mesh)[owners])
        else:
            faces.extend(np.asarray(face[::-1] if flipped else face, dtype=np.intp) + start for face in mesh.face_list())
            colors.append(mesh_colors(mesh))
        start += len(mesh.vertices)
    if not vertices:
        return Merged(np.zeros((0, 3)), [], None, None)
    tint = np.concatenate(colors)
    plain = all(mesh.face_colors is None for mesh, _ in placed_meshes(node)) and bool((tint == tint[0]).all())
    whole = None if any(item is None for item in normals) else np.concatenate(normals)  # type: ignore[arg-type]
    return Merged(np.concatenate(vertices), faces, None if plain else tint, whole)


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
