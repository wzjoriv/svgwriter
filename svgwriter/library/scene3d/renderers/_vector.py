"""
The vector renderer: one ``<path>`` per visible face, painted back to front, with the ground's shadows between
the faces lying on the ground and the rest.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Any

import numpy as np

from .._math import as_point_3d, unit

if TYPE_CHECKING:
    from ....model.elements import Group
    from ....model.elements.core import Element
    from ....types import Point3DLike
    from ..camera import Camera
    from ..render.emit import Face
    from ..view import View3D
    from ..ground import Ground
    from . import RenderJob, RenderResult

__all__ = ["light_in_world", "render_vector", "shadow_group"]


def render_vector(job: RenderJob) -> RenderResult:
    """The faces of *job* as paths in painting order, the ground's shadow group among them.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers import RenderJob
    >>> from svgwriter.library.scene3d.renderers._vector import render_vector
    >>> camera = scene3d.PerspectiveCamera().orbit(azimuth=30, elevation=25, distance=4)
    >>> drawn = render_vector(RenderJob(scene3d.box(), camera, 200, 150))
    >>> len(drawn.children), drawn.attributes
    (3, {'stroke-width': 0.75, 'stroke-linejoin': 'round'})
    """
    from .._shadow import shadow_outlines
    from ..render import render_shaded
    from ..render.emit import face_path
    from . import RenderResult

    ground = job.ground
    level = ground.y if ground is not None and ground.shadow is not None else None
    drawn = render_shaded(job.world, job.camera, job.width, job.height, visibility=job.visibility, hidden=job.hidden,
                          seam=float(job.seam), light=job.light, ground=level)
    cast: tuple[list[np.ndarray], list[float]] = ([], [])
    shadow: Group | None = None
    if ground is not None and level is not None:
        cast = shadow_outlines(job.world, job.camera, job.width, job.height, ground, light_in_world(job.camera, job.light))
        if cast[0]:
            shadow = shadow_group(cast[0], cast[1], ground)
    faces = drawn.faces
    children: list[Element] = []
    for number, face in enumerate(faces):
        if number == drawn.under and shadow is not None:
            children.append(shadow)
        children.append(face_path(face, grouped=True))
    if shadow is not None and drawn.under >= len(faces):
        children.append(shadow)
    attributes: dict[str, Any] = {}
    if job.seam > 0 and any(face.opacity >= 1 for face in faces):
        attributes = {"stroke-width": float(job.seam), "stroke-linejoin": "round"}
    painted = (faces, drawn.sources, drawn.shade, cast, ground)
    return RenderResult(children, attributes, shadow, partial(_repaint, painted))


def light_in_world(camera: Camera, light: Point3DLike | None) -> np.ndarray:
    """The unit direction towards the light in world coordinates: *light*, or the key light that moves with *camera*.

    Examples
    --------
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers._vector import light_in_world
    >>> light_in_world(scene3d.PerspectiveCamera(), (2, 0, 0)).tolist()
    [1.0, 0.0, 0.0]
    """
    from .._constants import KEY_LIGHT

    if light is not None:
        return unit(as_point_3d(light, "light direction"))
    return unit(np.asarray(camera.world_matrix)[:3, :3] @ np.asarray(KEY_LIGHT, dtype=float))


def shadow_group(outlines: list[np.ndarray], strengths: list[float], ground: Ground) -> Group:
    """The shadows as a group: one path per strength, in the ground's color (read from the theme in effect),
    its opacity and blur.

    Examples
    --------
    >>> import numpy as np
    >>> from svgwriter import scene3d
    >>> from svgwriter.library.scene3d.renderers._vector import shadow_group
    >>> group = shadow_group([np.array([[0, 0], [4, 0], [0, 3]])], [1.0], scene3d.Ground())
    >>> len(group), group.opacity
    (1, 0.3)
    """
    from ....model.color import Color
    from ....model.elements import Group
    from ...filters import blur
    from ..materials import Flat
    from ..render.emit import Face, face_path

    color = Color(Flat(ground.color).rgb).hex
    group = Group(fill=color, opacity=ground.opacity, stroke="none",
                  filter=blur(ground.blur) if ground.blur > 0 else None)
    for strength in sorted(set(strengths), reverse=True):
        shapes = tuple(outline for outline, value in zip(outlines, strengths, strict=True) if value == strength)
        path = face_path(Face(shapes, color, 1.0, seam=0.0))
        path.attributes.pop("fill", None)
        if strength < 1:
            path.fill_opacity = round(strength, 4)
        group.add(path)
    return group


def _repaint(painted: tuple[list[Face], list[int], Any, tuple[list[np.ndarray], list[float]], Ground | None],
             view: View3D) -> None:
    """Paint *view*'s faces again from their materials, under the theme in effect (a document's, as it is written).

    A view whose face paths were added or removed since it was drawn keeps its colors.
    """
    from dataclasses import replace

    from ....model.color import Color
    from ....model.elements import Path
    from ....model.elements.core import Element
    from ..render.emit import face_path

    faces, sources, shade, cast, ground = painted
    children = list(view.children)
    places = [number for number, child in enumerate(children) if isinstance(child, Path)]
    if len(places) != len(faces):
        return
    hexes = np.ravel(Color(shade()).hex)
    for place, face, source in zip(places, faces, sources, strict=True):
        children[place] = face_path(replace(face, fill=str(hexes[source])), grouped=True)
    old = view.__dict__.get("_shadow")
    if old is not None and ground is not None and any(child is old for child in children):
        fresh = shadow_group(cast[0], cast[1], ground)
        children[next(number for number, child in enumerate(children) if child is old)] = fresh
        vars(view)["_shadow"] = fresh
    for child in view.children:
        if isinstance(child, Element):
            child.parent = None
    view.children = []
    for child in children:
        view.add(child)
