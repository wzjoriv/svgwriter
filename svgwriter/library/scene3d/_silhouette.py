"""
The outline a view shows of a node: its faces turned to the camera, projected and merged into one flat path.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ._math import face_normals, transform_points, unit
from ._outlines import flat_path, signed_area

if TYPE_CHECKING:
    from ...model.elements import Path
    from .view import View3D
    from .world import Node

__all__ = ["view_silhouette"]


def view_silhouette(view: View3D, node: Node) -> Path:
    """The outline of *node* as *view* shows it, cut to the view's box, in the view's parent coordinates.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d._silhouette import view_silhouette
    >>> view = scene3d.View3D(scene3d.box(), scene3d.OrthographicCamera(height=2), width=100, height=100)
    >>> view_silhouette(view, view.world).bbox
    BBox(x=25.0, y=25.0, width=50.0, height=50.0)
    """
    from ...model.elements import Path
    from ...ops import intersection, simplify
    from .camera import PerspectiveCamera
    from .render import to_viewport
    from .render.project import collect

    camera = view.camera
    across, down = view._size
    aspect = across / down
    eye = np.linalg.inv(np.asarray(camera.world_matrix))
    perspective = isinstance(camera, PerspectiveCamera)
    polygons: list[np.ndarray] = []
    for mesh, matrix in collect(node, camera):
        if not len(mesh.faces):
            continue
        local = eye @ matrix
        points = transform_points(local, mesh.vertices)
        corners = points[mesh.faces]
        normals = unit(face_normals(corners)) * (-1.0 if np.linalg.det(local[:3, :3]) < 0 else 1.0)
        toward = -corners[:, 0] if perspective else np.array([0.0, 0.0, 1.0])
        front = np.einsum("ij,ij->i", normals, np.broadcast_to(toward, normals.shape)) > 0
        keep = (np.ones_like(front) if mesh.material.double_sided else front) & (corners[..., 2].max(axis=1) < -camera.near)
        for face, shown in zip(mesh.face_list(), keep.tolist(), strict=True):
            if shown:
                flat = view.matrix @ to_viewport(points[face], camera, aspect, across, down)
                polygons.append(flat if signed_area(flat) > 0 else flat[::-1])
    if not polygons:
        return Path(d="", fill_rule="evenodd")
    frame = view.matrix @ np.array([[0.0, 0.0], [across, 0.0], [across, down], [0.0, down]])
    merged = simplify(flat_path(polygons, close=True).d)
    return Path(d=intersection(merged, flat_path([frame], close=True).d), fill_rule="evenodd")


from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
