"""
3D models out of PowerPoint and Word: the GLB part and how Office shows it, read back into a Model3D.

Office draws a model through ``P = R (s X + pre) + post`` (``R`` the turn ``Rz Ry Rx``, ``s`` the meters per
model unit, the shifts in :data:`EMU_PER_METER` units) from a camera whose field of view spans ``viewportSz``
of the frame; undoing that gives a camera in the model's own space whose view of the frame matches.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import numpy as np

from ._constants import A_NS, AM3D_NS, ANGLE_UNIT, EMU_PER_METER, EMU_PER_UNIT, MC_NS, P_NS, REL

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from ....model.elements.core import Element

__all__ = ["model_frame", "read_model", "shape_items"]


def shape_items(shapes: Any) -> Iterator[tuple[Any, Element | None]]:
    """The shapes of a slide's or a group's *shapes* in drawing order, each with None, and each 3D model as its
    shape id and the :class:`~svgwriter.Model3D` it reads as; a model that cannot be read gives its picture's
    shape instead. A model takes its frame's name, title and alt text."""
    from ._xfrm import read_names

    tags = {f"{{{P_NS}}}{name}" for name in ("sp", "grpSp", "graphicFrame", "cxnSp", "pic", "contentPart")}
    for child in shapes._spTree.iterchildren():
        if child.tag in tags:
            yield shapes._shape_factory(child), None
        elif child.tag == f"{{{MC_NS}}}AlternateContent":
            frame = child.find(f"{{{MC_NS}}}Choice/{{{P_NS}}}graphicFrame")
            model = None if frame is None else read_model(frame, _part_blob(shapes.part), *model_frame(frame))
            if model is not None and frame is not None:
                read_names(model, frame)
                yield int(frame.find(f".//{{{P_NS}}}cNvPr").get("id", 0)), model
                continue
            for fallback in child.iterfind(f"{{{MC_NS}}}Fallback/*"):
                if fallback.tag in tags:
                    yield shapes._shape_factory(fallback), None


def model_frame(frame: Any) -> tuple[float, float, float, float]:
    """The box of a slide's ``<p:graphicFrame>`` in user units: left, top, width and height.

    Examples
    --------
    >>> from lxml import etree
    >>> frame = etree.fromstring(
    ...     '<p:graphicFrame xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
    ...     'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:xfrm><a:off x="95250" y="0"/>'
    ...     '<a:ext cx="190500" cy="95250"/></p:xfrm></p:graphicFrame>')
    >>> model_frame(frame)
    (10.0, 0.0, 20.0, 10.0)
    """
    offset, extent = frame.find(f"{{{P_NS}}}xfrm/{{{A_NS}}}off"), frame.find(f"{{{P_NS}}}xfrm/{{{A_NS}}}ext")
    x, y = (0, 0) if offset is None else (int(offset.get("x", 0)), int(offset.get("y", 0)))
    cx, cy = (0, 0) if extent is None else (int(extent.get("cx", 0)), int(extent.get("cy", 0)))
    return x / EMU_PER_UNIT, y / EMU_PER_UNIT, cx / EMU_PER_UNIT, cy / EMU_PER_UNIT


def read_model(node: Any, blob: Callable[[str], bytes | None], x: float, y: float, width: float,
               height: float) -> Element | None:
    """The :class:`~svgwriter.Model3D` of the ``<am3d:model3d>`` inside *node*, in an *x*, *y*, *width* by
    *height* box; None when there is none or its GLB part cannot be read.

    Parameters
    ----------
    node : element
        A drawing holding the model (a slide's graphic frame, a Word anchor).
    blob : callable
        The bytes of the package part a relationship id names, or None.
    x, y, width, height : float
        Where the drawing is, in user units.
    """
    from ....library.scene3d.camera import PerspectiveCamera
    from ....library.scene3d.model import Model3D

    model = next(node.iter(f"{{{AM3D_NS}}}model3d"), None)
    data = None if model is None else blob(model.get(f"{{{REL}}}embed", ""))
    if model is None or data is None or not width > 0 or not height > 0:
        return None
    eye, target, up, fov = _camera(model, height * EMU_PER_UNIT)
    try:
        return Model3D(data, format="glb", camera=PerspectiveCamera(fov=fov, position=eye, target=target, up=up),
                       width=width, height=height).translate(x, y)
    except ValueError:
        return None


def _camera(model: Any, cy: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Where the model's camera stands, looks and points up in the model's own space, and the field of view that
    spans the *cy* frame height as Office's spans ``viewportSz``."""
    def numbers(path: str, names: tuple[str, ...], default: float = 0.0) -> np.ndarray:
        found = model.find(path)
        return np.array([float(found.get(name, default)) if found is not None else default for name in names])

    camera, trans, xyz, shift = f"{{{AM3D_NS}}}camera", f"{{{AM3D_NS}}}trans", ("x", "y", "z"), ("dx", "dy", "dz")
    position = numbers(f"{camera}/{{{AM3D_NS}}}pos", xyz) / EMU_PER_METER
    aim = numbers(f"{camera}/{{{AM3D_NS}}}lookAt", xyz) / EMU_PER_METER
    upward = numbers(f"{camera}/{{{AM3D_NS}}}up", shift)
    angles = np.radians(numbers(f"{trans}/{{{AM3D_NS}}}rot", ("ax", "ay", "az")) / ANGLE_UNIT)
    turn = _turn(*angles)
    ratio = numbers(f"{trans}/{{{AM3D_NS}}}meterPerModelUnit", ("n", "d"), 1.0)
    scale = ratio[0] / ratio[1] if ratio[0] > 0 and ratio[1] > 0 else 1.0
    pre = numbers(f"{trans}/{{{AM3D_NS}}}preTrans", shift) / EMU_PER_METER
    post = numbers(f"{trans}/{{{AM3D_NS}}}postTrans", shift) / EMU_PER_METER

    def back(point: np.ndarray) -> np.ndarray:
        return (turn.T @ (point - post) - pre) / scale

    field = numbers(f"{camera}/{{{AM3D_NS}}}perspective", ("fov",), 45 * ANGLE_UNIT)[0] / ANGLE_UNIT
    viewport = numbers(f"{{{AM3D_NS}}}objViewport", ("viewportSz",), cy)[0] or cy
    fov = math.degrees(2 * math.atan(math.tan(math.radians(field) / 2) * cy / viewport))
    return back(position), back(aim), turn.T @ (upward if upward.any() else np.array([0.0, 1.0, 0.0])), fov


def _turn(ax: float, ay: float, az: float) -> np.ndarray:
    """Office's model turn: about x, then y, then z (``Rz @ Ry @ Rx``)."""
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))


def _part_blob(part: Any) -> Callable[[str], bytes | None]:
    def blob(identifier: str) -> bytes | None:
        try:
            return part.related_part(identifier).blob
        except KeyError:
            return None
    return blob
