"""
What exports need to write a view as a 3D model the reader can turn: its GLB file, camera and light.
"""

from __future__ import annotations

import base64
from typing import TYPE_CHECKING, Any

import numpy as np

from ._constants import KEY_LIGHT

if TYPE_CHECKING:
    from .view import View3D

__all__ = ["model_data"]


def model_data(view: View3D) -> dict[str, Any]:
    """The model *view* shows, as Office and HTML exports write it.

    Returns
    -------
    dict
        ``"glb"``: the GLB file (the bytes the model was read from while it is an unchanged GLB), and
        ``"viewer"``: JSON data for the page's viewer: the GLB as svgwriter writes it (base64), the camera
        (``eye``, ``target``, ``up``, ``fov`` or ``ortho`` height, ``near``, ``far``), the light (``light``
        fixed in the world, or ``key`` in the camera's frame), the drawing's ``size`` and whether its
        first child is a painted background (``backed``), and the low and high corners of the model in the world
        (``corners``, None when it shows nothing).

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> view = scene3d.View3D(scene3d.box(), scene3d.PerspectiveCamera(), width=120, height=90)
    >>> data = model_data(view)
    >>> data["glb"][:4], data["viewer"]["size"], data["viewer"]["eye"]
    (b'glTF', [120.0, 90.0], [0.0, 0.0, 5.0])
    """
    from ...model.elements import Rect
    from .camera import PerspectiveCamera
    from .formats import Glb

    camera = view.camera
    frame = np.asarray(camera.world_matrix)
    eye = frame[:3, 3]
    reach = float(np.linalg.norm(np.asarray(camera.target) - np.asarray(camera.position))) or 1.0
    first = view.children[0] if view.children else None
    perspective = isinstance(camera, PerspectiveCamera)
    box = view.world.world_bbox
    glb = view.world.export("glb")
    fresh = glb if view.world.source is None else Glb().write(view.world)
    viewer = {"glb": base64.b64encode(fresh).decode("ascii"),
              "eye": (eye + 0.0).tolist(), "target": (eye - frame[:3, 2] * reach + 0.0).tolist(),
              "up": (frame[:3, 1] + 0.0).tolist(),
              "fov": camera.fov if perspective else None,
              "ortho": None if perspective else float(getattr(camera, "height", 1.0)),
              "near": camera.near, "far": camera.far, "light": view._options.get("light"), "key": list(KEY_LIGHT),
              "size": [float(value) for value in view._size],
              "corners": None if box is None else [list(map(float, box.low)), list(map(float, box.high))],
              "backed": isinstance(first, Rect) and str(first.get("fill", "none")) != "none"}
    return {"glb": glb, "viewer": viewer}
