"""
Lines along edges, the way a pen drawing shows a solid: outlines (silhouettes and borders), sharp folds
(creases) or every edge, each cut into the parts the camera sees and the parts faces hide.

An edge part is hidden where an opaque face lies between it and the eye. Both tests are linear along the
edge in camera space (inside the wedge from the eye through a face's sides, and behind the face's plane), so
each face hides one exact interval of each edge; the visible parts are what is left.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from .._constants import EDGE_MODES, HIDDEN_EDGE_MODES, PLANE_TOLERANCE
from .._math import face_normals, transform_points, unit
from .clip import view_planes

if TYPE_CHECKING:
    from ....types import EdgeLines, HiddenEdges
    from ..camera import Camera
    from ..mesh import Mesh
    from ..world import Node

__all__ = ["EdgeParts", "check_edge_modes", "edge_parts"]

_BLOCK = 256


@dataclass(frozen=True)
class EdgeParts:
    """The edge lines of a view, as viewport segments ``(N, 2, 2)``: what shows and what faces hide.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.render.edges import EdgeParts
    >>> EdgeParts(np.zeros((0, 2, 2)), np.zeros((0, 2, 2))).visible.shape
    (0, 2, 2)
    """

    visible: np.ndarray
    hidden: np.ndarray


def check_edge_modes(edges: str | None, hidden: str | None, crease: float) -> None:
    """Raise ValueError unless the edge options are known.

    Examples
    --------
    >>> from vecscript.library.scene3d.render.edges import check_edge_modes
    >>> check_edge_modes("crease", "dashed", 30)
    """
    if edges is not None and edges not in EDGE_MODES:
        raise ValueError(f"edges is one of {', '.join(map(repr, EDGE_MODES))} or None, got {edges!r}")
    if hidden is not None and hidden not in HIDDEN_EDGE_MODES:
        raise ValueError(f"hidden_edges is one of {', '.join(map(repr, HIDDEN_EDGE_MODES))} or None, got {hidden!r}")
    if not 0 <= crease <= 180:
        raise ValueError(f"crease is an angle from 0 to 180 degrees, got {crease}")


def edge_parts(root: Node, camera: Camera, width: float, height: float, *, edges: EdgeLines,
               crease: float, hidden: HiddenEdges | None) -> EdgeParts:
    """The edge lines of the meshes at or below *root*, seen through *camera* in a *width* by *height* viewport.

    Parameters
    ----------
    root : Node
        What to draw.
    camera : Camera
        Where to look from.
    width, height : float
        The viewport, y down.
    edges : {"silhouette", "crease", "all"}
        Outlines and borders only; those and edges where faces meet at more than *crease* degrees; or every edge.
    crease : float
        The fold angle in degrees beyond which an edge is a crease.
    hidden : {"dashed"} or None
        Whether to return the hidden parts too.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.render.edges import edge_parts
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)
    >>> parts = edge_parts(scene3d.box(), camera, 100, 100, edges="crease", crease=30, hidden="dashed")
    >>> len(parts.visible), len(parts.hidden)
    (9, 3)
    """
    from ..camera import PerspectiveCamera

    check_edge_modes(edges, hidden, crease)
    view = np.linalg.inv(np.asarray(camera.world_matrix))
    perspective = isinstance(camera, PerspectiveCamera)
    fold = math.cos(math.radians(crease))
    starts, ends, behind = [], [], []
    occluders: list[np.ndarray] = []
    for mesh, matrix in _meshes(root):
        if not len(mesh.faces):
            continue
        local = view @ matrix
        points = transform_points(local, mesh.vertices)
        mirrored = np.linalg.det(local[:3, :3]) < 0
        normals = unit(face_normals(points[mesh.faces])) * (-1.0 if mirrored else 1.0)
        corners = points[mesh.faces[:, 0]]
        toward = -corners if perspective else np.array([0.0, 0.0, 1.0])
        front = np.einsum("ij,ij->i", normals, np.broadcast_to(toward, normals.shape)) > 0
        drawn = np.ones_like(front) if mesh.material.double_sided else front
        opaque = mesh.material.opacity >= 1
        if opaque:
            occluders.extend(_pieces(mesh, points, drawn))
        table = mesh._topology.edges
        one, two = table.faces[:, 0], table.faces[:, 1]
        keep = one != two
        border = two < 0
        other = np.where(border, one, two)
        outline = border | (front[one] != front[other])
        if edges == "all":
            chosen = keep.copy()
        else:
            chosen = keep & outline
            if edges == "crease":
                bend = np.einsum("ij,ij->i", mesh.face_normals[one], mesh.face_normals[other])
                chosen |= keep & ~border & (bend < fold - 1e-12)
        seen = drawn[one] | (~border & drawn[other])
        if not opaque:
            seen = np.ones_like(seen)
        for mask, back in ((chosen & seen, False), (chosen & ~seen, True)):
            if back and hidden is None:
                continue
            pairs = table.corners[mask]
            starts.append(points[pairs[:, 0]])
            ends.append(points[pairs[:, 1]])
            behind.append(np.full(len(pairs), back))
    empty = np.zeros((0, 2, 2))
    if not starts:
        return EdgeParts(empty, empty)
    a, b, back = np.concatenate(starts), np.concatenate(ends), np.concatenate(behind)
    aspect = width / height
    low, high = _clipped(a, b, view_planes(camera, aspect))
    inside = low < high
    a, b, back, low, high = a[inside], b[inside], back[inside], low[inside], high[inside]
    if not len(a):
        return EdgeParts(empty, empty)
    scale = max(float(np.ptp(np.concatenate([a, b]), axis=0).max()), 1.0)
    covered = _covered(a, b, low, high, occluders, perspective, PLANE_TOLERANCE * 10 * scale, camera, aspect)
    shown: list[np.ndarray] = []
    hid: list[np.ndarray] = []
    for number in range(len(a)):
        start, stop = float(low[number]), float(high[number])
        if back[number]:
            hid.append(_segments(a[number], b[number], [(start, stop)]))
            continue
        spans = _merge(covered.get(number, []), start, stop)
        shown.append(_segments(a[number], b[number], _complement(spans, start, stop)))
        if hidden is not None:
            hid.append(_segments(a[number], b[number], spans))
    return EdgeParts(_flat(shown, camera, aspect, width, height), _flat(hid, camera, aspect, width, height))


def _meshes(root: Node) -> list[tuple[Mesh, np.ndarray]]:
    from ..mesh import Mesh
    from ..world import placed

    parent = root.parent
    slot = None if parent is None else parent._slot(root)
    base = np.eye(4) if parent is None else np.asarray(parent.world_matrix)
    return [(node, matrix) for node, matrix in placed(root, base if slot is None else base @ slot)
            if isinstance(node, Mesh)]


def _pieces(mesh: Mesh, points: np.ndarray, drawn: np.ndarray) -> list[np.ndarray]:
    """The convex pieces of the drawn faces of *mesh*, as camera-space corner arrays."""
    split = mesh._convex_split()
    if split is None:
        return list(points[mesh.faces[drawn]])
    pieces, owners = split
    return [points[piece] for piece, owner in zip(pieces, owners.tolist(), strict=True) if drawn[owner]]


def _clipped(a: np.ndarray, b: np.ndarray, planes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For segments *a*-*b*, the part ``low..high`` (shares of the way) inside every plane."""
    low, high = np.zeros(len(a)), np.ones(len(a))
    for plane in planes:
        start = a @ plane[:3] + plane[3]
        step = (b - a) @ plane[:3]
        with np.errstate(divide="ignore", invalid="ignore"):
            cross = -start / step
        low = np.where(step > 0, np.maximum(low, cross), low)
        high = np.where(step < 0, np.minimum(high, cross), high)
        high = np.where((step == 0) & (start < 0), -1.0, high)
    return low, high


def _covered(a: np.ndarray, b: np.ndarray, low: np.ndarray, high: np.ndarray, occluders: list[np.ndarray],
             perspective: bool, epsilon: float, camera: Camera, aspect: float) -> dict[int, list[tuple[float, float]]]:
    """For each segment, the spans of it (shares of the way) that some occluder hides."""
    found: dict[int, list[tuple[float, float]]] = {}
    if not occluders:
        return found
    widest = max(len(piece) for piece in occluders)
    polygons = np.stack([np.concatenate([piece, np.repeat(piece[-1:], widest - len(piece), axis=0)])
                         for piece in occluders])
    near_side = polygons[..., 2].max(axis=1) < 0 if perspective else np.ones(len(polygons), dtype=bool)
    polygons = polygons[near_side]
    if not len(polygons):
        return found
    flat = camera.project(polygons.reshape(-1, 3), aspect).reshape(len(polygons), widest, 2)
    p_low, p_high = flat.min(axis=1), flat.max(axis=1)
    p_near = (-polygons[..., 2]).min(axis=1)
    ends = np.stack([a + low[:, None] * (b - a), a + high[:, None] * (b - a)], axis=1)
    seg = camera.project(ends.reshape(-1, 3), aspect).reshape(len(a), 2, 2)
    s_low, s_high = seg.min(axis=1), seg.max(axis=1)
    s_far = (-ends[..., 2]).max(axis=1)
    following = np.roll(polygons, -1, axis=1)
    middle = polygons.mean(axis=1)
    normal = unit(face_normals(polygons))
    if perspective:
        walls = np.cross(polygons, following)
        wall_side = np.sign(np.einsum("pkc,pc->pk", walls, middle))
        wall_offset = np.zeros(walls.shape[:2])
        eye_side = np.sign(-np.einsum("pc,pc->p", normal, polygons[:, 0]))
    else:
        walls = np.cross(following - polygons, np.array([0.0, 0.0, 1.0]))
        wall_side = np.sign(np.einsum("pkc,pkc->pk", walls, middle[:, None, :] - polygons))
        wall_offset = np.einsum("pkc,pkc->pk", walls, polygons)
        eye_side = np.sign(normal[:, 2])
    plane_offset = np.einsum("pc,pc->p", normal, polygons[:, 0])
    for first in range(0, len(a), _BLOCK):
        rows = slice(first, first + _BLOCK)
        near = ((s_low[rows, None, 0] <= p_high[None, :, 0]) & (s_high[rows, None, 0] >= p_low[None, :, 0])
                & (s_low[rows, None, 1] <= p_high[None, :, 1]) & (s_high[rows, None, 1] >= p_low[None, :, 1])
                & (p_near[None, :] < s_far[rows, None]))
        which, polygon = np.nonzero(near)
        if not len(which):
            continue
        segment = which + first
        start, step = a[segment], b[segment] - a[segment]
        w, side = walls[polygon], wall_side[polygon]
        alpha = side * (np.einsum("nkc,nc->nk", w, start) - wall_offset[polygon])
        beta = side * np.einsum("nkc,nc->nk", w, step)
        lean = eye_side[polygon]
        depth_alpha = -(lean * (np.einsum("nc,nc->n", normal[polygon], start) - plane_offset[polygon]) + epsilon)
        depth_beta = -lean * np.einsum("nc,nc->n", normal[polygon], step)
        alpha = np.concatenate([alpha, depth_alpha[:, None]], axis=1)
        beta = np.concatenate([beta, depth_beta[:, None]], axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            cross = -alpha / beta
        lows = np.maximum(np.where(beta > 0, cross, -np.inf).max(axis=1), low[segment])
        highs = np.minimum(np.where(beta < 0, cross, np.inf).min(axis=1), high[segment])
        never = ((beta == 0) & (alpha < 0)).any(axis=1) | (lean == 0)
        hit = ~never & (highs > lows + 1e-9)
        for number, start_share, end_share in zip(segment[hit].tolist(), lows[hit].tolist(), highs[hit].tolist(),
                                                  strict=True):
            found.setdefault(number, []).append((start_share, end_share))
    return found


def _merge(spans: list[tuple[float, float]], low: float, high: float) -> list[tuple[float, float]]:
    merged: list[tuple[float, float]] = []
    for start, end in sorted(spans):
        start, end = max(start, low), min(end, high)
        if end <= start:
            continue
        if merged and start <= merged[-1][1] + 1e-9:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _complement(spans: list[tuple[float, float]], low: float, high: float) -> list[tuple[float, float]]:
    gaps, cursor = [], low
    for start, end in spans:
        if start > cursor + 1e-9:
            gaps.append((cursor, start))
        cursor = max(cursor, end)
    if high > cursor + 1e-9:
        gaps.append((cursor, high))
    return gaps


def _segments(a: np.ndarray, b: np.ndarray, spans: list[tuple[float, float]]) -> np.ndarray:
    if not spans:
        return np.zeros((0, 2, 3))
    shares = np.array(spans)
    return a + shares[..., None] * (b - a)


def _flat(parts: list[np.ndarray], camera: Camera, aspect: float, width: float, height: float) -> np.ndarray:
    from . import to_viewport

    pieces = [part for part in parts if len(part)]
    if not pieces:
        return np.zeros((0, 2, 2))
    joined = np.concatenate(pieces)
    return to_viewport(joined.reshape(-1, 3), camera, aspect, width, height).reshape(-1, 2, 2)


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
