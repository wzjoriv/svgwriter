"""
The ``arrow`` primitive: a round shaft and a cone head from one point to another, the 3D counterpart of a 2D
line with an arrowhead marker.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ...._internal._presets import SHAPES3D
from .._constants import ARROW_HEAD_RADIUS, ARROW_HEAD_SHARE, ARROW_RADIUS, ARROW_SEGMENTS
from .._kept import remade
from .._math import as_point_3d, unit
from .._units import world_length
from . import Mesh

if TYPE_CHECKING:
    from ....types import LengthLike, Point3DLike
    from ..materials import Material

__all__ = ["arrow"]


@SHAPES3D.register
@remade
def arrow(start: Point3DLike = (0.0, 0.0, 0.0), end: Point3DLike = (0.0, 1.0, 0.0), *,
          radius: LengthLike = ARROW_RADIUS, head_radius: LengthLike | None = None,
          head_length: LengthLike | None = None, segments: int = ARROW_SEGMENTS,
          material: Material | str | None = None, name: str | None = None) -> Mesh:
    """An arrow from *start* to *end*: a round shaft with a cone head whose tip is at *end*.

    Unlike the other primitives it is not centered on the origin: it runs between the two points, so it
    can join two things in a world (``arrow(a.world_bbox.center_right, b.world_bbox.center_left)``), as a 2D line with an
    arrowhead marker does on a page.

    Parameters
    ----------
    start, end : (float, float, float), optional
        Where the arrow starts and where its tip is. Default to the origin and one unit up.
    radius : float or length, optional
        Radius of the shaft. Defaults to 0.04.
    head_radius : float or length, optional
        Radius of the head's base. Defaults to None, 2.5 times *radius*.
    head_length : float or length, optional
        Length of the head. Defaults to None, a quarter of the arrow, at most 4 head radii.
    segments : int, optional
        Sides around the shaft and head, at least 3. Defaults to 16.
    material : Material or str, optional
        A material or a registered name. Defaults to None, a :class:`~vecscript.scene3d.Lambert`.
    name : str, optional
        A name to find the mesh by. Defaults to None.

    Returns
    -------
    Mesh
        A closed mesh: the shaft's end cap, its sides, the ring under the head and the head's sides.

    Raises
    ------
    ValueError
        If the points are the same, a size is not positive, the head is longer than the arrow or narrower
        than the shaft, or there are fewer than 3 segments.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> pointer = scene3d.arrow((0, 0, 0), (2, 0, 0), radius=0.05)
    >>> [round(v, 6) for v in pointer.bbox.high], pointer.closed
    ([2.0, 0.125, 0.125], True)

    Joining two boxes, from the right of one to the left of the other:

    >>> world = scene3d.World()
    >>> source = world.add(scene3d.box())
    >>> target = world.add(scene3d.box()).right_of(source, gap=2)
    >>> link = world.add(scene3d.arrow(source.world_bbox.center_right, target.world_bbox.center_left))
    >>> link.bbox.left, link.bbox.right
    (0.5, 2.5)
    """
    begin, tip = as_point_3d(start, "start"), as_point_3d(end, "end")
    along = tip - begin
    length = float(np.linalg.norm(along))
    if length <= 0:
        raise ValueError("an arrow needs two different points")
    shaft = world_length(radius, "radius")
    wide = shaft * ARROW_HEAD_RADIUS if head_radius is None else world_length(head_radius, "head radius")
    tall = min(length * ARROW_HEAD_SHARE, 4 * wide) if head_length is None else world_length(head_length, "head length")
    if not (shaft > 0 and wide > 0 and tall > 0):
        raise ValueError(f"arrow sizes are positive, got radius {shaft}, head radius {wide} and head length {tall}")
    if wide < shaft or tall > length:
        raise ValueError("an arrow's head is at least as wide as its shaft and no longer than the arrow")
    if segments < 3:
        raise ValueError(f"an arrow has at least 3 segments, got {segments}")
    turn = np.linspace(0.0, 2 * np.pi, segments, endpoint=False)
    circle = np.stack([np.sin(turn), np.zeros(segments), np.cos(turn)], axis=-1)
    neck = length - tall
    points = np.concatenate([circle * shaft, circle * shaft + (0, neck, 0), circle * wide + (0, neck, 0),
                             [[0.0, length, 0.0]]])
    order = np.arange(segments)
    following = (order + 1) % segments
    faces = [order[::-1].tolist(),
             *np.stack([order, following, following + segments, order + segments], axis=-1).tolist(),
             *np.stack([order + segments, following + segments, following + 2 * segments, order + 2 * segments],
                       axis=-1).tolist(),
             *np.stack([order + 2 * segments, following + 2 * segments, np.full(segments, 3 * segments)],
                       axis=-1).tolist()]
    forward = along / length
    side = unit(np.cross(forward, (0.0, 0.0, 1.0) if abs(forward[2]) < 0.9 else (1.0, 0.0, 0.0)))
    back = np.cross(side, forward)
    frame = np.stack([side, forward, back], axis=-1)
    vertices = np.round(points @ frame.T + begin, 12) + 0.0
    mesh = Mesh(vertices, faces, material=material, name=name)
    if (mesh.face_normals[1] @ (vertices[faces[1]].mean(axis=0) - begin - forward * (neck / 2))) < 0:
        mesh = Mesh(vertices, [face[::-1] for face in faces], material=material, name=name)
    return mesh


from ...._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
