"""
Exact painting order: a binary space partition of the world's faces, walked from the camera's side.

Each node of the tree is the plane of one face. Faces in front of it, behind it and on it are kept
apart; a face crossing it is split in two. Walking the tree and painting the far side of every plane
first gives an order that is right for any arrangement, including faces that cut through each other
and cycles where every object overlaps the next.

Two things keep the tree small. The faces of a convex mesh never hide one another from outside, so a
convex mesh is one leaf unless another face's plane cuts it; and its faces turned away are painted
before those turned towards the camera, which is right from anywhere. And the tree is built in world
coordinates and depends on the geometry only, so it is cached and reused while just the camera moves.

Coplanar faces of different meshes share a node and paint by mesh ``render_order``, then material
``render_order``, so a decal laid on a wall wins.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .._constants import BSP_CACHE_SIZE, BSP_CANDIDATES, BSP_SPLIT_COST
from .polygons import Polygons, split

__all__ = ["Tree", "build", "cached", "convex", "geometry_key"]

_CACHE: OrderedDict[str, Tree] = OrderedDict()
_CHUNK = 64


@dataclass(frozen=True, slots=True)
class Tree:
    """A built partition: fragments in world space and the nodes and leaves that order them.

    Attributes
    ----------
    fragments : Polygons
        Every face or piece of a face, with the face it came from as its source.
    face_planes : numpy.ndarray
        ``(F, 4)`` plane of every source face, its normal towards the face's front.
    planes : numpy.ndarray
        ``(N, 4)`` splitting plane of every node.
    front, back : list of int or None
        Children of each node: a node index, ``-1 - j`` for leaf ``j``, or None.
    on : list of numpy.ndarray
        Fragments lying in each node's plane, in painting order.
    leaves : list of numpy.ndarray
        Fragments of each leaf; they form one convex surface.
    root : int or None
        The top node or leaf.
    """

    fragments: Polygons
    face_planes: np.ndarray
    planes: np.ndarray
    front: list[int | None]
    back: list[int | None]
    on: list[np.ndarray]
    leaves: list[np.ndarray]
    root: int | None

    def order(self, eye: np.ndarray) -> np.ndarray:
        """Fragment indices, farthest first, seen from *eye*.

        Parameters
        ----------
        eye : numpy.ndarray
            ``(x, y, z, 1)`` for a camera at a point, ``(dx, dy, dz, 0)`` towards an orthographic camera.

        Examples
        --------
        >>> import numpy as np
        >>> from vecscript.library.scene3d.render.bsp import build
        >>> from vecscript.library.scene3d.render.polygons import Polygons
        >>> near = [[0.0, 0, 1], [1, 0, 1], [0, 1, 1]]
        >>> far = [[0.0, 0, 0], [1, 0, 0], [0, 1, 0]]
        >>> tree = build(Polygons.from_faces(np.array([near, far])), np.array([0, 1]), np.zeros(2), 1e-9)
        >>> tree.order(np.array([0.0, 0, 5, 1])).tolist()
        [1, 0]
        """
        sides = self.planes @ eye if len(self.planes) else np.zeros(0)
        out: list[np.ndarray] = []
        stack: list[int | None | np.ndarray] = [self.root]
        while stack:
            item = stack.pop()
            if item is None:
                continue
            if isinstance(item, np.ndarray):
                out.append(item)
            elif item < 0:
                ids = self.leaves[-1 - item]
                towards = self.face_planes[self.fragments.source[ids]] @ eye >= 0
                out.extend((ids[~towards], ids[towards]))
            elif sides[item] >= 0:
                stack.extend((self.front[item], self.on[item], self.back[item]))
            else:
                stack.extend((self.back[item], self.on[item], self.front[item]))
        return np.concatenate(out) if out else np.zeros(0, dtype=np.intp)


def convex(polygons: np.ndarray, planes: np.ndarray, epsilon: float) -> bool:
    """Whether every corner of the faces ``(M, K, 3)`` lies on or behind every face's plane.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.render.bsp import convex, face_planes
    >>> cube = scene3d.box()
    >>> faces = cube.vertices[cube.faces]
    >>> convex(faces, face_planes(faces), 1e-9)
    True
    """
    corners = np.unique(polygons.reshape(-1, 3), axis=0)
    for start in range(0, len(planes), _CHUNK * 16):
        chunk = planes[start:start + _CHUNK * 16]
        if (corners @ chunk[:, :3].T + chunk[:, 3] > epsilon).any():
            return False
    return True


def face_planes(polygons: np.ndarray) -> np.ndarray:
    """The ``(M, 4)`` planes of faces ``(M, K, 3)``: unit Newell normal and offset through the center.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.bsp import face_planes
    >>> face_planes(np.array([[[0.0, 0, 2], [1, 0, 2], [0, 1, 2]]])).tolist()
    [[0.0, 0.0, 1.0, -2.0]]
    """
    from .._math import face_normals, unit

    normals = unit(face_normals(polygons))
    return np.concatenate([normals, -(normals * polygons.mean(axis=1)).sum(axis=1, keepdims=True)], axis=1)


def geometry_key(parts: list[tuple[np.ndarray, np.ndarray, np.ndarray, float, float]]) -> str:
    """A digest of meshes as ``(vertices, faces, world matrix, mesh render order, material render order)``: equal digests, same tree.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.bsp import geometry_key
    >>> part = (np.zeros((3, 3)), np.array([[0, 1, 2]]), np.eye(4), 0, 0)
    >>> geometry_key([part]) == geometry_key([part]), len(geometry_key([part]))
    (True, 32)
    """
    digest = hashlib.blake2b(digest_size=16)
    for vertices, faces, matrix, mesh_order, material_order in parts:
        for array in (vertices, faces, matrix, np.array([mesh_order, material_order], dtype=float)):
            digest.update(np.ascontiguousarray(array).tobytes())
            digest.update(str(array.shape).encode())
    return digest.hexdigest()


def cached(key: str, make: Callable[[], Tree]) -> Tree:
    """The tree stored under *key*, made (and kept, with the few most recent others) on first use.

    Examples
    --------
    >>> from vecscript.library.scene3d.render.bsp import cached
    >>> made = []
    >>> first = cached("doctest", lambda: made.append(1) or "tree")
    >>> second = cached("doctest", lambda: made.append(1) or "tree")
    >>> first, len(made)
    ('tree', 1)
    """
    tree = _CACHE.get(key)
    if tree is None:
        tree = make()
        _CACHE[key] = tree
        while len(_CACHE) > BSP_CACHE_SIZE:
            _CACHE.popitem(last=False)
    else:
        _CACHE.move_to_end(key)
    return tree


def _classify(faces: Polygons, planes: np.ndarray, epsilon: float) -> tuple[np.ndarray, ...]:
    distances = faces.points @ planes[:, :3].T + planes[:, 3]
    low, high = faces.extent(distances)
    front = (low >= -epsilon) & (high > epsilon)
    back = (high <= epsilon) & (low < -epsilon)
    across = (low < -epsilon) & (high > epsilon)
    on = ~(front | back | across)
    return front, back, across, on


def _choose(faces: Polygons, clusters: np.ndarray, candidates: np.ndarray, planes: np.ndarray,
            epsilon: float) -> tuple[int, tuple[np.ndarray, ...], bool] | None:
    chosen = planes[faces.source[candidates]]
    front, back, across, on = _classify(faces, chosen, epsilon)
    same = clusters[:, None] == clusters[candidates][None, :]
    at_node = (on & ~same).any(axis=0) | ~(same & ~on).any(axis=0)
    ahead = front.sum(axis=0) + across.sum(axis=0)
    behind = back.sum(axis=0) + across.sum(axis=0) + np.where(at_node, 0, on.sum(axis=0))
    useful = at_node | ((ahead > 0) & (behind > 0))
    if not useful.any():
        return None
    sizes = np.unique(clusters, return_inverse=True, return_counts=True)
    weight = (1.0 / sizes[2])[sizes[1]][:, None]
    balance = ((front | across) * weight).sum(axis=0) - ((back | across | (on & ~at_node)) * weight).sum(axis=0)
    score = np.where(useful, BSP_SPLIT_COST * across.sum(axis=0) + np.abs(balance), np.inf)
    best = int(np.argmin(score))
    return int(candidates[best]), (front[:, best], back[:, best], across[:, best], on[:, best]), bool(at_node[best])


def build(faces: Polygons, clusters: np.ndarray, ranks: np.ndarray, epsilon: float,
          planes: np.ndarray | None = None) -> Tree:
    """The partition of world-space *faces*.

    Parameters
    ----------
    faces : Polygons
        The faces; ``faces.source`` indexes *clusters*, *ranks* and *planes*.
    clusters : numpy.ndarray
        ``(F,)`` group of each face; faces of one group must form a convex surface.
    ranks : numpy.ndarray
        ``(F,)`` painting rank of coplanar faces, lowest first.
    epsilon : float
        Distances this close to a plane count as on it.
    planes : numpy.ndarray, optional
        ``(F, 4)`` face planes; computed from the faces when None.

    Returns
    -------
    Tree
        The partition.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.bsp import build
    >>> from vecscript.library.scene3d.render.polygons import Polygons
    >>> wall = [[-1.0, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]]
    >>> crossing = [[0.0, -1, -1], [0, -1, 1], [0, 1, 1], [0, 1, -1]]
    >>> tree = build(Polygons.from_faces(np.array([wall, crossing])), np.array([0, 1]), np.zeros(2), 1e-9)
    >>> len(tree.fragments)
    3
    """
    if planes is None:
        sizes = set(faces.counts.tolist())
        if len(sizes) != 1:
            raise ValueError("pass planes for faces with different corner counts")
        planes = face_planes(faces.points.reshape(len(faces), sizes.pop(), -1))
    pieces: list[Polygons] = []
    total = 0
    tree_planes: list[np.ndarray] = []
    front_of: list[int | None] = []
    back_of: list[int | None] = []
    on_of: list[np.ndarray] = []
    leaves: list[np.ndarray] = []
    root: list[int | None] = [None]

    def keep(part: Polygons) -> np.ndarray:
        nonlocal total
        pieces.append(part)
        total += len(part)
        return np.arange(total - len(part), total)

    def attach(slot: tuple[str, int] | None, code: int) -> None:
        if slot is None:
            root[0] = code
        elif slot[0] == "front":
            front_of[slot[1]] = code
        else:
            back_of[slot[1]] = code

    stack: list[tuple[Polygons, tuple[str, int] | None]] = [(faces, None)]
    while stack:
        group, slot = stack.pop()
        if not len(group):
            continue
        groups = clusters[group.source]
        found = None
        if len(group) > 1 and (groups != groups[0]).any():
            distinct = np.unique(groups, return_index=True)[1]
            sample = distinct[np.linspace(0, len(distinct) - 1, min(BSP_CANDIDATES, len(distinct))).astype(np.intp)]
            found = _choose(group, groups, sample, planes, epsilon)
            for start in range(0, len(group) if found is None else 0, _CHUNK):
                found = _choose(group, groups, np.arange(start, min(start + _CHUNK, len(group))), planes, epsilon)
                if found is not None:
                    break
        if found is None:
            leaves.append(keep(group))
            attach(slot, -len(leaves))
            continue
        splitter, (front, back, across, on), at_node = found
        plane = planes[group.source[splitter]]
        ahead: list[np.ndarray] = []
        behind: list[np.ndarray] = []
        cut = np.flatnonzero(across)
        for index in cut.tolist():
            polygon = group.polygon(index)
            part_ahead, part_behind = split(polygon, polygon @ plane[:3] + plane[3], epsilon)
            ahead.append(part_ahead)
            behind.append(part_behind)
        sources = group.source[cut]
        node = len(tree_planes)
        tree_planes.append(plane)
        front_of.append(None)
        back_of.append(None)
        if at_node:
            lying = group.take(on)
            on_of.append(keep(lying.take(np.argsort(ranks[lying.source], kind="stable"))))
            behind_mask = back
        else:
            on_of.append(np.zeros(0, dtype=np.intp))
            behind_mask = back | on
        attach(slot, node)
        stack.append((_with(group.take(behind_mask), behind, sources), ("back", node)))
        stack.append((_with(group.take(front), ahead, sources), ("front", node)))
    return Tree(Polygons.join(pieces), planes, np.array(tree_planes).reshape(-1, 4), front_of, back_of, on_of,
                leaves, root[0])


def _with(group: Polygons, extra: list[np.ndarray], sources: np.ndarray) -> Polygons:
    filled = [i for i, part in enumerate(extra) if len(part)]
    if not filled:
        return group
    return Polygons.join([group, Polygons.from_list([extra[i] for i in filled], sources[filled])])


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
