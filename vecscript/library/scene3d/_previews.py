"""
Pictures of 3D things for the docs, notebooks and the component catalog: a node framed from above and to the
right, a sample scene seen through a camera, drawn by a renderer or painted with a material.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from ._constants import PREVIEW_AZIMUTH, PREVIEW_ELEVATION, PREVIEW_FOV, PREVIEW_MARGIN, PREVIEW_SIZE
from ._math import transform_points

if TYPE_CHECKING:
    from .camera import Camera
    from .materials import Material
    from .view import View3D
    from .world import Node

__all__ = ["camera_preview", "framing", "material_preview", "preview", "renderer_preview", "sample_world", "swatch"]


def swatch() -> View3D:
    """The catalog picture of :class:`~vecscript.scene3d.View3D`: the sample world, framed.

    Examples
    --------
    >>> from vecscript.library.scene3d._previews import swatch
    >>> len(swatch().faces) > 3
    True
    """
    return framing(sample_world())


def framing(root: Node, size: float = PREVIEW_SIZE, renderer: str | None = None) -> View3D:
    """*root* from the preview angle, close enough that its meshes fill a *size* square view.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._previews import framing
    >>> framing(scene3d.box(), size=50).bbox.width <= 50
    True
    """
    from .camera import PerspectiveCamera
    from .render.project import collect
    from .view import View3D

    points = [transform_points(matrix, mesh.vertices) for mesh, matrix in collect(root)]
    cloud = np.concatenate(points) if points else np.zeros((1, 3))
    center = (cloud.max(axis=0) + cloud.min(axis=0)) / 2
    radius = max(float(np.linalg.norm(cloud - center, axis=1).max()), 1.0 if not points else 1e-6)
    distance = radius * PREVIEW_MARGIN / math.sin(math.radians(PREVIEW_FOV) / 2)
    camera = PerspectiveCamera(fov=PREVIEW_FOV).orbit(azimuth=PREVIEW_AZIMUTH, elevation=PREVIEW_ELEVATION,
                                                      distance=distance, target=center)
    return View3D(root, camera, width=size, height=size, renderer=renderer)


def preview(node: Node) -> View3D:
    """The picture of a node: it and its children, framed from above and to the right.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._previews import preview
    >>> len(preview(scene3d.box()).faces)
    3
    """
    return framing(node)


def sample_world() -> Node:
    """A floor, a box and a ball near the origin, the scene previews show.

    Examples
    --------
    >>> from vecscript.library.scene3d._previews import sample_world
    >>> [node.name for node in sample_world()]
    ['floor', 'box', 'ball']
    """
    from .mesh.primitives import box, plane, sphere
    from .world import World

    world = World()
    world.add(plane(4, 4, name="floor"))
    world.add(box(name="box")).translate(-0.7, 0.5, 0)
    world.add(sphere(name="ball")).translate(0.8, 0.5, 0.3)
    return world


def camera_preview(camera: Camera) -> View3D:
    """A floor, a box and a ball near the origin, seen through *camera*.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._previews import camera_preview
    >>> len(camera_preview(scene3d.PerspectiveCamera(position=(3, 3, 5))).faces) > 3
    True
    """
    from .view import View3D

    return View3D(sample_world(), camera, width=PREVIEW_SIZE, height=PREVIEW_SIZE)


def renderer_preview(name: str) -> View3D:
    """A floor, a box and a ball drawn by the renderer called *name*.

    Examples
    --------
    >>> from vecscript.library.scene3d._previews import renderer_preview
    >>> renderer_preview("vector").renderer
    'vector'
    """
    return framing(sample_world(), renderer=name)


def material_preview(material: Material) -> View3D:
    """A box and a ball painted with *material*.

    Examples
    --------
    >>> from vecscript import scene3d
    >>> from vecscript.library.scene3d._previews import material_preview
    >>> len(material_preview(scene3d.Flat("gold")).faces) > 3
    True
    """
    from .mesh.primitives import box, sphere
    from .world import Group3D

    pair = Group3D()
    pair.add(box(material=material)).translate(-0.7, 0, 0)
    pair.add(sphere(material=material)).translate(0.7, 0, 0)
    return framing(pair)

from ..._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
