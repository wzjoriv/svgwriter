"""
Rendering a world to flat faces.

The steps: meshes to world and camera space (``project``), back-face culling and lighting
(``visibility``), the painting order (``bsp`` for ``visibility="exact"``, a depth sort for ``"sort"``),
cutting to the view volume (``clip``), projection, dropping faces that end up wholly covered
(``occlusion``) and SVG paths (``emit``).

Examples
--------
>>> from vecscript import scene3d
>>> from vecscript.library.scene3d.render import render
>>> faces = render(scene3d.box(), scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=20), 100, 100)
>>> len(faces), faces[0].polygons[0].shape
(3, (4, 2))
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, TypeVar

import numpy as np

from ....model.color import Color
from .._constants import FLAT_CACHE_SIZE, JOIN_CHECKS, KEY_LIGHT, PLANE_TOLERANCE, SEAM_WIDTH
from .._math import as_point_3d, columns, transform_points, unit
from .bsp import build, cached, convex, face_planes, geometry_key
from .clip import clip, view_planes
from .polygons import Polygons
from .project import drawn
from .visibility import facing, paint_order

if TYPE_CHECKING:
    from ....types import HiddenFaces, Point3DLike, Visibility3D
    from ..camera import Camera
    from ..materials import Material
    from ..world import Node
    from .emit import Face

__all__ = ["HIDDEN_MODES", "VISIBILITY_MODES", "Rendered", "render", "render_shaded", "to_viewport"]

VISIBILITY_MODES = ("exact", "sort")
HIDDEN_MODES = ("drop", "keep")

T = TypeVar("T")

_FLAT_RESULTS: OrderedDict[str, Any] = OrderedDict()
"""The latest pictures' hidden faces and joined runs, by kind and a digest of their viewport polygons."""


class _Shading:
    """The colors of a world's faces from their materials, read when called (so under the theme in effect then).

    Parameters
    ----------
    meshes : list of tuple
        For each mesh: its material, the unit normals of its faces turned towards the camera and its face
        colors (or None).
    light : numpy.ndarray
        Unit vector towards the light, in the frame of the normals.

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.render import _Shading
    >>> _Shading([(scene3d.Flat("red"), np.array([[0.0, 0.0, 1.0]]), None)], np.array([0.0, 0.0, 1.0]))().tolist()
    [[1.0, 0.0, 0.0]]
    """

    __slots__ = ("light", "meshes")

    def __init__(self, meshes: list[tuple[Material, np.ndarray, np.ndarray | None]], light: np.ndarray) -> None:
        self.meshes = meshes
        self.light = light

    def __call__(self) -> np.ndarray:
        """Red, green and blue from 0 to 1 of every face ``(F, 3)``, mesh after mesh."""
        if not self.meshes:
            return np.zeros((0, 3))
        return np.concatenate([np.clip(material.shade(normals, self.light) if tint is None
                                       else material.shade(normals, self.light, tint), 0.0, 1.0)
                               for material, normals, tint in self.meshes])


@dataclass(frozen=True)
class Rendered:
    """What :func:`render_shaded` gives: the faces, the world face each shows, the shading and the faces on the ground.

    Examples
    --------
    >>> from vecscript.library.scene3d.render import Rendered
    >>> Rendered([], [], None).under
    0
    """

    faces: list[Face]
    sources: list[int]
    shade: _Shading
    under: int = 0


def check_modes(visibility: str, hidden: str) -> None:
    """Raise ValueError unless *visibility* and *hidden* are known modes.

    Examples
    --------
    >>> from vecscript.library.scene3d.render import check_modes
    >>> check_modes("sort", "keep")
    """
    if visibility not in VISIBILITY_MODES:
        raise ValueError(f"visibility is one of {', '.join(map(repr, VISIBILITY_MODES))}, got {visibility!r}")
    if hidden not in HIDDEN_MODES:
        raise ValueError(f"hidden is one of {', '.join(map(repr, HIDDEN_MODES))}, got {hidden!r}")


def render(root: Node, camera: Camera, width: float, height: float, *, visibility: Visibility3D = "exact",
           hidden: HiddenFaces = "drop", seam: float = SEAM_WIDTH, light: Point3DLike | None = None) -> list[Face]:
    """The visible faces of *root* and the nodes below it, farthest first, in viewport coordinates.

    Parameters
    ----------
    root : Node
        The world, or any node, to draw.
    camera : Camera
        Where to look from.
    width, height : float
        Viewport size in user units; y grows down, as on the page.
    visibility : {"exact", "sort"}, optional
        ``"exact"`` splits faces by each other's planes for an order that is always right; ``"sort"``
        paints by distance, faster but wrong where faces interleave. Defaults to ``"exact"``.
    hidden : {"drop", "keep"}, optional
        Leave out faces that end up wholly covered, or keep them beneath. Defaults to ``"drop"``.
    seam : float, optional
        Width of the same-color stroke around opaque faces. Defaults to 0.75.
    light : (float, float, float), optional
        Direction towards the light in world coordinates. Defaults to None, the key light that moves with
        the camera (above, to the left of and in front of it).

    Returns
    -------
    list of Face
        Faces in painting order.

    Raises
    ------
    ValueError
        If a mode is unknown or the light direction is not three numbers.
    """
    return render_shaded(root, camera, width, height, visibility=visibility, hidden=hidden, seam=seam, light=light).faces


def render_shaded(root: Node, camera: Camera, width: float, height: float, *, visibility: Visibility3D = "exact",
                  hidden: HiddenFaces = "drop", seam: float = SEAM_WIDTH, light: Point3DLike | None = None,
                  ground: float | None = None) -> Rendered:
    """:func:`render`, with the world face each painted face shows and a way to shade the faces again.

    The shading reads the materials' colors when called, so calling it under another theme gives that
    theme's colors for palette-named materials; the geometry and the light stay as they were. Labels
    ``on_top`` paint last; with *ground*, the height of a ground seen from above, the faces lying on it
    paint first, so shadows can go between them and the rest.

    Returns
    -------
    Rendered
        The faces, the index of the world face each shows, a function giving the color ``(F, 3)`` of
        every world face, and how many of the first faces lie on the ground.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d.render import render_shaded
    >>> drawn = render_shaded(scene3d.box(), scene3d.PerspectiveCamera().orbit(azimuth=30), 100, 100)
    >>> len(drawn.faces) == len(drawn.sources), drawn.shade().shape, drawn.under
    (True, (6, 3), 0)
    """
    from .emit import Face

    check_modes(visibility, hidden)
    view = np.linalg.inv(np.asarray(camera.world_matrix))
    if light is None:
        toward = unit(np.asarray(KEY_LIGHT, dtype=float))
    else:
        toward = unit(view[:3, :3] @ as_point_3d(light, "light direction"))
    aspect = width / height
    parts: list[Polygons] = []
    outlines: list[Polygons] = []
    solids: list[np.ndarray] = []
    planes: list[np.ndarray] = []
    shown: list[np.ndarray] = []
    shading: list[tuple[Material, np.ndarray, np.ndarray | None]] = []
    opacity: list[np.ndarray] = []
    clusters: list[np.ndarray] = []
    tops: list[np.ndarray] = []
    keys: list[tuple[np.ndarray, np.ndarray, np.ndarray, float, float]] = []
    orders: list[np.ndarray] = []
    priorities: list[np.ndarray] = []
    total = 0
    for mesh, matrix, top in drawn(root, camera):
        count = len(mesh.faces)
        if not count:
            continue
        faces = transform_points(matrix, mesh.vertices)[mesh.faces]
        sizes = mesh.face_sizes
        corners = None if (sizes == faces.shape[1]).all() else np.arange(faces.shape[1]) < sizes[:, None]
        if np.linalg.det(matrix[:3, :3]) < 0:
            faces = faces[:, ::-1]
            corners = None if corners is None else corners[:, ::-1]
        keep, normals = facing(transform_points(view, faces.reshape(-1, 3)).reshape(faces.shape), camera,
                               double_sided=mesh.material.double_sided)
        here = face_planes(faces)
        material = mesh.material
        ids = np.arange(total, total + count)
        entire = Polygons.from_faces(faces, ids, corners)
        outlines.append(entire)
        split = mesh._convex_split()
        if split is None:
            parts.append(entire)
        else:
            points = transform_points(matrix, mesh.vertices)
            flip = np.linalg.det(matrix[:3, :3]) < 0
            parts.append(Polygons.from_list([points[piece[::-1] if flip else piece] for piece in split[0]], ids[split[1]]))
        solids.append(faces)
        planes.append(here)
        shown.append(keep & (np.abs(here[:, :3]).sum(axis=1) > 0))
        shading.append((material, normals, mesh.face_colors))
        opacity.append(np.full(count, material.opacity))
        orders.append(np.full(count, mesh.render_order))
        priorities.append(np.full(count, material.render_order))
        clusters.append(np.arange(total, total + count))
        tops.append(np.full(count, top))
        if not top:
            keys.append((mesh.vertices, mesh.faces if corners is None else np.column_stack([mesh.faces, sizes]), matrix,
                         mesh.render_order, material.render_order))
        total += count
    shade = _Shading(shading, toward)
    if not total:
        return Rendered([], [], shade)
    world = Polygons.join(parts)
    over = np.concatenate(tops)
    face_plane = np.concatenate(planes)
    show = np.concatenate(shown)
    alpha = np.concatenate(opacity)
    epsilon = PLANE_TOLERANCE * max(float(np.ptp(world.points, axis=0).max()), 1.0)
    if visibility == "exact":
        def make() -> object:
            for faces, plane, group in zip(solids, planes, clusters, strict=True):
                if convex(faces, plane, epsilon):
                    group[:] = group[0]
            ranks = np.empty(total, dtype=np.intp)
            ranks[np.lexsort((np.concatenate(priorities), np.concatenate(orders)))] = np.arange(total)
            valid = (np.abs(face_plane[:, :3]).sum(axis=1) > 0) & ~over
            return build(world.take(valid[world.source]), np.concatenate(clusters), ranks, epsilon, face_plane)

        tree = cached(geometry_key(keys), make)  # type: ignore[arg-type]
        frame = np.asarray(camera.world_matrix)
        eye = frame[:, 3] if _perspective(camera) else frame[:, 2] * np.array([1.0, 1.0, 1.0, 0.0])
        fragments = tree.fragments.take(tree.order(eye))
        fragments = Polygons.join([fragments.take(show[fragments.source]), world.take((show & over)[world.source])])
        fragments = Polygons(transform_points(view, fragments.points), fragments.counts, fragments.source)
        fragments = clip(fragments, view_planes(camera, aspect), epsilon)
    else:
        fragments = world.take(show[world.source])
        fragments = clip(Polygons(transform_points(view, fragments.points), fragments.counts, fragments.source),
                         view_planes(camera, aspect), epsilon)
        depth = -fragments.points[:, 2]
        farthest = fragments.extent(depth)[1] if len(fragments) else np.zeros(0)
        center = np.add.reduceat(depth, fragments.starts) / fragments.counts if len(fragments) else np.zeros(0)
        fragments = fragments.take(paint_order(np.stack([farthest, center], axis=-1)))
        fragments = fragments.take(np.argsort(over[fragments.source], kind="stable"))
    lying = np.zeros(total, dtype=bool)
    if ground is not None:
        lying = (np.abs(face_plane[:, 1]) > 1 - PLANE_TOLERANCE) & (np.abs(face_plane[:, 1] * ground + face_plane[:, 3])
                                                                     <= epsilon) & ~over
        fragments = fragments.take(np.argsort(~lying[fragments.source], kind="stable"))
    if not len(fragments):
        return Rendered([], [], shade)
    flat = Polygons(to_viewport(fragments.points, camera, aspect, width, height), fragments.counts, fragments.source)
    pieces = np.bincount(flat.source, minlength=total)
    if hidden == "drop":
        from .occlusion import hidden as covered

        opaque, tolerance = alpha[flat.source] >= 1, 1e-9 * max(width, height)
        gone = _kept("hidden", flat, opaque, tolerance, lambda: covered(flat, opaque, tolerance)).copy()
        flat = flat.take(~gone)
        fragments = fragments.take(~gone)
    if not len(flat):
        return Rendered([], [], shade)
    hexes = np.ravel(Color(shade()).hex)
    polygons = flat.split_list()
    joined = _kept("joined", flat, np.zeros(0), 1e-9 * max(width, height),
                   lambda: tuple(tuple(run) for run in _join_runs(flat, polygons, 1e-9 * max(width, height))))
    groups = [list(run) for run in joined]
    whole = _whole_faces(Polygons.join(outlines), [int(flat.source[group[0]]) for group in groups
                                 if len(group) > 1 and len(group) == pieces[flat.source[group[0]]]],
                         view, camera, aspect, width, height, epsilon)
    faces_out: list[Face] = []
    sources: list[int] = []
    for group in groups:
        index = int(flat.source[group[0]])
        sources.append(index)
        outline = whole.get(index) if len(group) > 1 and len(group) == pieces[index] else None
        shapes = (outline,) if outline is not None else tuple(polygons[i] for i in group)
        faces_out.append(Face(shapes, str(hexes[index]), float(alpha[index]), seam))
    under = 0
    while under < len(sources) and lying[sources[under]]:
        under += 1
    return Rendered(faces_out, sources, shade, under)


def _join_runs(flat: Polygons, polygons: list[np.ndarray], epsilon: float) -> list[list[int]]:
    """Pieces in painting order gathered into paths: one per run of the same face, and runs of one face
    joined where nothing painted between them overlaps the run that moves, so cuts leave no hairlines."""
    from .occlusion import apart

    source = flat.source
    runs = [run.tolist() for run in np.split(np.arange(len(source)), np.flatnonzero(np.diff(source)) + 1)]
    low, high = flat.extent(flat.points)
    by_face: dict[int, list[int]] = {}
    for position, run in enumerate(runs):
        by_face.setdefault(int(source[run[0]]), []).append(position)

    place = np.repeat(np.arange(len(runs)), [len(run) for run in runs])

    def clear(run: list[int], first: int, last: int) -> bool:
        lo, hi = low[run].min(axis=0), high[run].max(axis=0)
        between = np.flatnonzero((place > first) & (place < last))
        near = between[(low[between] < hi - epsilon).all(axis=1) & (high[between] > lo + epsilon).all(axis=1)]
        if len(near) * len(run) > JOIN_CHECKS:
            return False
        return all(apart(polygons[i], polygons[j], epsilon) for i in near.tolist() for j in run)

    for positions in by_face.values():
        anchor = positions[0]
        for later in positions[1:]:
            if clear(runs[later], anchor, later):
                place[runs[later]] = anchor
                runs[anchor] += runs[later]
                runs[later] = []
            elif clear(runs[anchor], anchor, later):
                place[runs[anchor]] = later
                runs[later] = runs[anchor] + runs[later]
                runs[anchor] = []
                anchor = later
            else:
                anchor = later
    return [run for run in runs if run]


def _kept(kind: str, flat: Polygons, extra: np.ndarray, epsilon: float, make: Callable[[], T]) -> T:
    """*make*'s result for the viewport polygons *flat*, kept for the few latest pictures: a view drawn again from its
    parameters, or a frame whose camera and meshes stayed put, has the same polygons."""
    digest = hashlib.blake2b(kind.encode(), digest_size=16)
    for array in (flat.points, flat.counts, flat.source, extra, np.array([epsilon])):
        digest.update(np.ascontiguousarray(array).tobytes())
        digest.update(f"{array.dtype}{array.shape}".encode())
    key = digest.hexdigest()
    if key in _FLAT_RESULTS:
        _FLAT_RESULTS.move_to_end(key)
        return _FLAT_RESULTS[key]  # type: ignore[no-any-return]
    result = _FLAT_RESULTS[key] = make()
    while len(_FLAT_RESULTS) > FLAT_CACHE_SIZE:
        _FLAT_RESULTS.popitem(last=False)
    return result


def _perspective(camera: Camera) -> bool:
    from ..camera import PerspectiveCamera

    return isinstance(camera, PerspectiveCamera)


def to_viewport(points: np.ndarray, camera: Camera, aspect: float, width: float, height: float) -> np.ndarray:
    """Project camera-space points onto a *width* by *height* viewport, y down.

    Parameters
    ----------
    points : numpy.ndarray
        Points in the camera's space, shape (N, 3).
    camera : Camera
        The camera that projects them.
    aspect : float
        The viewport's width divided by its height.
    width : float
        The viewport width in user units.
    height : float
        The viewport height in user units.

    Returns
    -------
    numpy.ndarray
        Viewport points, shape (N, 2).

    Examples
    --------
    >>> import numpy as np
    >>> from vecscript.library.scene3d.camera import OrthographicCamera
    >>> from vecscript.library.scene3d.render import to_viewport
    >>> to_viewport(np.zeros((1, 3)), OrthographicCamera(), 1.0, 100, 100).tolist()
    [[50.0, 50.0]]
    """
    flat = camera.project(points, aspect)
    return columns((flat[:, 0] + 1.0) / 2.0 * width, (1.0 - flat[:, 1]) / 2.0 * height)


def _whole_faces(world: Polygons, sources: list[int], view: np.ndarray, camera: Camera, aspect: float, width: float,
                 height: float, epsilon: float) -> dict[int, np.ndarray]:
    """Faces whose pieces all paint together, as one clipped outline each (no cuts left in the path)."""
    if not sources:
        return {}
    faces = world.take(np.array(sources))
    faces = clip(Polygons(transform_points(view, faces.points), faces.counts, faces.source), view_planes(camera, aspect),
                 epsilon)
    points = to_viewport(faces.points, camera, aspect, width, height)
    outlines = np.split(points, np.cumsum(faces.counts)[:-1]) if len(faces) else []
    return dict(zip(faces.source.tolist(), outlines, strict=True))


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
