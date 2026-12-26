"""
Which way a mesh's faces face (:class:`MeshNormals`): turning them all around, and making them agree and point out.

A face's front is the side its corners run counter-clockwise around. Models read from files are often inside
out, or have some faces wound the wrong way (a triangle soup put together by hand), so their backs show and
they enclose a negative signed volume. :meth:`MeshNormals.orient` mends that: neighbours across an edge
are made to run it opposite ways, then each connected piece is turned so it encloses a positive volume.
"""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING, Any

import numpy as np

from .._kept import remade
from ._measures import _welded

if TYPE_CHECKING:
    from . import Mesh

__all__ = ["MeshNormals", "outside_flips"]


class MeshNormals:
    """The winding tools of a :class:`~vecscript.scene3d.Mesh`: each returns a new mesh, as plain verbs do."""

    if TYPE_CHECKING:
        def _current(self) -> Any: ...

    @remade
    def flip_normals(self) -> Mesh:
        """A copy with every face turned around: fronts become backs and normals point the other way.

        Given vertex normals are reversed too; worked-out smooth shading is worked out again. The copy keeps
        the name, material, colors, transform and anchor.

        Returns
        -------
        Mesh
            The flipped copy; this mesh is unchanged.

        See Also
        --------
        orient : Turn only the faces that point the wrong way.

        Examples
        --------
        >>> from vecscript import scene3d
        >>> scene3d.plane().flip_normals().face_normals.tolist()
        [[0.0, -1.0, 0.0]]
        >>> round(scene3d.box().flip_normals().flip_normals().volume, 6)
        1.0
        """
        mesh = self._current()
        return _rebuilt(self, mesh, np.ones(len(mesh._faces), dtype=bool), flip_given=True)

    @remade
    def orient(self) -> Mesh:
        """A copy whose faces agree on a side and face out, as needed after reading an inside-out or mixed model.

        Faces sharing an edge are made to run along it opposite ways, so each connected piece has one front
        side; then each piece is turned so its front is the outside (it encloses a positive volume). An open
        piece, such as a bowl, faces the side its bulge points to; a flat one keeps the side of its first face.
        Edges shared by more than two faces do not link them. Given vertex normals are turned to agree with
        their faces; worked-out smooth shading is worked out again.

        Returns
        -------
        Mesh
            The mended copy (the same faces when nothing needed turning); this mesh is unchanged.

        See Also
        --------
        flip_normals : Turn every face around.
        Mesh.closed : Whether the mesh is watertight, the case where outside is well defined.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript import scene3d
        >>> cube = scene3d.box()
        >>> faces = cube.face_list()
        >>> faces[2] = faces[2][::-1]                      # one face wound the wrong way
        >>> mixed = scene3d.Mesh(cube.vertices, faces)
        >>> mixed.closed, mixed.orient().closed, round(mixed.orient().volume, 6)
        (False, True, 1.0)
        >>> round(cube.flip_normals().orient().volume, 6)
        1.0
        """
        mesh = self._current()
        return _rebuilt(self, mesh, outside_flips(mesh._vertices, mesh._faces, mesh.face_sizes), flip_given=False)


def outside_flips(vertices: np.ndarray, faces: np.ndarray, sizes: np.ndarray) -> np.ndarray:
    """Which faces to turn around so neighbours agree and every connected piece faces out.

    Parameters
    ----------
    vertices : numpy.ndarray
        ``(N, 3)`` corner positions.
    faces : numpy.ndarray
        ``(M, K)`` vertex indices, short faces padded with their last index.
    sizes : numpy.ndarray
        ``(M,)`` corners of each face.

    Returns
    -------
    numpy.ndarray
        ``(M,)`` booleans, True for each face to reverse.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.mesh._winding import outside_flips
    >>> inside_out = scene3d.box().flip_normals()
    >>> outside_flips(inside_out.vertices, inside_out.faces, inside_out.face_sizes).all()
    np.True_
    """
    count = len(faces)
    if not count:
        return np.zeros(0, dtype=bool)
    ids = _welded(vertices)
    widest = faces.shape[1]
    columns = np.arange(widest)
    inside = columns[None, :] < sizes[:, None]
    start = ids[faces]
    end = ids[np.take_along_axis(faces, (columns[None, :] + 1) % sizes[:, None], axis=1)]
    owner = np.broadcast_to(np.arange(count)[:, None], faces.shape)
    keep = inside & (start != end)
    start, end, owner = start[keep], end[keep], owner[keep]
    flips, pieces = _agreeing(_links(start, end, owner, count, len(vertices)))
    return flips ^ (_piece_volumes(vertices, faces, sizes, flips, pieces) < 0)[pieces]


def _agreeing(links: list[list[tuple[int, bool]]]) -> tuple[np.ndarray, np.ndarray]:
    """Flips that make faces across each two-sided edge run it opposite ways (the first face of a piece kept),
    and the connected piece of each face."""
    count = len(links)
    flips = np.zeros(count, dtype=bool)
    pieces = np.full(count, -1, dtype=np.intp)
    label = 0
    for first in range(count):
        if pieces[first] >= 0:
            continue
        pieces[first] = label
        queue = deque([first])
        while queue:
            face = queue.popleft()
            for other, same in links[face]:
                if pieces[other] < 0:
                    pieces[other] = label
                    flips[other] = flips[face] ^ same
                    queue.append(other)
        label += 1
    return flips, pieces


def _links(start: np.ndarray, end: np.ndarray, owner: np.ndarray, count: int, corners: int) -> list[list[tuple[int, bool]]]:
    """For each face, its neighbours across two-sided edges and whether they run that edge the same way."""
    low, high = np.minimum(start, end), np.maximum(start, end)
    keys = low.astype(np.int64) * corners + high
    order = np.argsort(keys, kind="stable")
    keys, start, owner = keys[order], start[order], owner[order]
    _, first, counts = np.unique(keys, return_index=True, return_counts=True)
    pairs = first[counts == 2]
    a, b = owner[pairs], owner[pairs + 1]
    same = start[pairs] == start[pairs + 1]
    links: list[list[tuple[int, bool]]] = [[] for _ in range(count)]
    for left, right, agree in zip(a.tolist(), b.tolist(), same.tolist(), strict=True):
        if left != right:
            links[left].append((right, agree))
            links[right].append((left, agree))
    return links


def _piece_volumes(vertices: np.ndarray, faces: np.ndarray, sizes: np.ndarray, flips: np.ndarray,
                   pieces: np.ndarray) -> np.ndarray:
    """The signed volume each piece encloses with *flips* applied, measured from the piece's own middle."""
    from ._measures import _fans

    triangles, owners = _fans(faces, sizes)
    labels = pieces[owners]
    total = int(pieces.max()) + 1
    middles = np.zeros((total, 3))
    np.add.at(middles, labels, vertices[triangles].mean(axis=1))
    middles /= np.maximum(np.bincount(labels, minlength=total), 1)[:, None]
    a, b, c = (vertices[triangles[:, k]] - middles[labels] for k in range(3))
    signed = np.einsum("ij,ij->i", a, np.cross(b, c)) * np.where(flips[owners], -1.0, 1.0)
    return np.bincount(labels, weights=signed, minlength=total)


def _rebuilt(node: Any, mesh: Any, flips: np.ndarray, *, flip_given: bool) -> Mesh:
    from . import Mesh

    faces: Any = mesh._faces
    if flips.any():
        rows = mesh.face_list()
        faces = [row[::-1] if flip else row for row, flip in zip(rows, flips.tolist(), strict=True)]
        if mesh._sizes is None:
            faces = np.asarray(faces, dtype=np.intp)
    normals = None if mesh._derived else mesh._vertex_normals
    if normals is not None:
        normals = -normals if flip_given else _agreeing_normals(mesh._vertices, faces, normals)
    made = Mesh(mesh._vertices, faces, material=node.material, name=node.name, face_colors=mesh._face_colors,
                visible=node.visible, render_order=node.render_order, vertex_normals=normals,
                shading="smooth" if mesh._derived else None, crease=mesh._crease)
    made.t = node.t
    made._anchor = node._anchor
    return made


def _agreeing_normals(vertices: np.ndarray, faces: Any, normals: np.ndarray) -> np.ndarray:
    """*normals* with each one that points against the faces around its vertex turned around."""
    from .._math import face_normals

    around = np.zeros_like(normals)
    for row in faces:
        corners = np.asarray(row, dtype=np.intp)
        around[corners] += face_normals(vertices[corners][None])[0]
    against = np.einsum("ij,ij->i", normals, around) < 0
    return np.where(against[:, None], -normals, normals)


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
