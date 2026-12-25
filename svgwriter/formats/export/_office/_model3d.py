"""
3D models in PowerPoint and Word: a GLB part shown as a model the reader turns, the drawing as its picture.

Office places its camera, the model's offset and its lights in units of :data:`EMU_PER_METER`; the model is
scaled (``meterPerModelUnit``) so the camera stands as far as Office stands it from a model it inserts, and
the camera is put where the view's camera is, so Office shows the model as the drawing does.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

import numpy as np

from .._constants import MODEL_ATTRIBUTE
from .._fallback import FALLBACK_DPI
from .._model3d import model_views
from ._constants import (
    A_NS,
    AM3D_NS,
    ANGLE_UNIT,
    EMU_PER_METER,
    EMU_PER_UNIT,
    GLB_CONTENT_TYPE,
    MC_NS,
    MODEL3D_RELATIONSHIP,
    MODEL_LIGHTS,
    MODEL_REACH,
    MODEL_UNIT,
    P_NS,
    REL,
)

if TYPE_CHECKING:
    from ....document import Document
    from ....model.elements.core import Element
    from ....types import View3DExport
    from .._pictures import Picture

__all__ = ["docx_model_run", "model3d_xml", "pictured_models", "pptx_model"]


def pictured_models(document: Document, view3d: View3DExport, scale: float | None) -> tuple[Document, list[dict[str, Any]]]:
    """A copy of *document* with each 3D model drawn as a picture of its whole view box, marked with its number,
    and the models' data; *document* itself when it has no model. A view's painted background stays a shape
    behind the picture, as the model shows without it.

    Parameters
    ----------
    document : Document
        The drawing; it is not changed.
    view3d : {"picture", "model"}
        The export's ``view3d`` option.
    scale : float, optional
        Pixels per user unit of the pictures. Defaults to the fallback pictures' resolution when None.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter import scene3d
    >>> doc = svg.Document(200, 100)
    >>> _ = doc.add(svg.Model3D(scene3d.box(), width=120, height=90)).translate(40, 5)
    >>> copy, models = pictured_models(doc, "picture", 1.0)
    >>> picture = copy.root.children[-1]
    >>> picture.tag, (picture.x, picture.y, picture.width, picture.height), len(models)
    ('image', (40.0, 5.0, 120.0, 90.0), 1)
    """
    from ....model.elements import Group, Rect

    models = model_views(document, view3d)
    if not models:
        return document, []
    copy = type(document)(root=document.root.clone(), theme=document.theme)
    twins = dict(zip(map(id, document.root.iter()), copy.root.iter(), strict=True))
    for number, (element, model) in enumerate(models):
        twin = twins[id(element)]
        parent = twin.parent
        if parent is None:
            continue
        first = twin.children[0] if twin.children else None
        if model["viewer"]["backed"] and isinstance(first, Rect):
            twin.remove(first)
            parent.insert(parent.children.index(twin), Group(first, transform=twin.get("transform")))
        twin.insert(0, Rect(0, 0, *model["viewer"]["size"], fill="none"))
        picture = twin.to_image(scale=FALLBACK_DPI / 96 if scale is None else scale)
        picture.attributes[MODEL_ATTRIBUTE] = str(number)
        _carry_names(twin, picture)
        place = parent.children.index(twin)
        parent.remove(twin)
        parent.insert(place, picture)
    return copy, [model for _, model in models]


def model3d_xml(viewer: dict[str, Any], model_id: str, picture_id: str, cx: int, cy: int) -> str:
    """The ``<am3d:model3d>`` element showing the model part *model_id* as the view's camera sees it in a *cx* by
    *cy* frame, with the picture *picture_id* as its last render.

    Office aims its camera at the middle of the model's bounding box, from where its bounding sphere just fills
    the field of view (it moves the camera there whenever it draws the model again). So the model is turned to
    face that camera as it faces the view's, shifted after turning so the view's target is where Office looks,
    and given the field of view that puts Office's camera as far away as the view's; the viewport size then
    draws it at the view's scale.

    Examples
    --------
    >>> viewer = {"eye": [0, 0, 5], "target": [0, 0, 0], "up": [0, 1, 0], "fov": 45, "ortho": None,
    ...           "corners": [[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]]}
    >>> xml = model3d_xml(viewer, "rId2", "rId3", 3048000, 2286000)
    >>> import re
    >>> re.findall(r'<am3d:perspective fov="(\\d+)"/>|viewportSz="(\\d+)"', xml)
    [('1196907', ''), ('', '970570')]
    """
    eye, target, up = (np.asarray(viewer[key], dtype=float) for key in ("eye", "target", "up"))
    back = eye - target
    reach = float(np.linalg.norm(back)) or 1.0
    ahead = back / reach
    right = np.cross(up, ahead)
    right /= np.linalg.norm(right) or 1.0
    turn = np.stack([right, np.cross(ahead, right), ahead])
    fov = viewer["fov"] if viewer["fov"] is not None else math.degrees(2 * math.atan(viewer["ortho"] / 2 / reach))
    low, high = (np.asarray(corner, dtype=float) for corner in viewer["corners"] or (target, target))
    middle, radius = (low + high) / 2, float(np.linalg.norm(high - low)) / 2
    field = math.degrees(2 * math.asin(radius / reach)) if 0 < radius < reach else fov
    distance = radius / math.sin(math.radians(field) / 2) if radius > 0 else reach
    ratio = max(round(MODEL_REACH / EMU_PER_METER / distance * MODEL_UNIT), 1)
    scale = ratio / MODEL_UNIT * EMU_PER_METER
    viewport = cy * distance * math.tan(math.radians(field) / 2) / (reach * math.tan(math.radians(fov) / 2))
    ambient, points = MODEL_LIGHTS
    lights = "".join(
        f'<am3d:ptLight rad="0"><am3d:clr><a:scrgbClr r="{red}" g="{green}" b="{blue}"/></am3d:clr>'
        f'<am3d:intensity n="{strength}" d="{MODEL_UNIT}"/><am3d:pos {_point(np.asarray(place), _AXES)}/></am3d:ptLight>'
        for (red, green, blue), strength, place in points)
    unit = f'n="{MODEL_UNIT}" d="{MODEL_UNIT}"'
    return (
        f'<am3d:model3d xmlns:am3d="{AM3D_NS}" r:embed="{model_id}"><am3d:spPr><a:xfrm><a:off x="0" y="0"/>'
        f'<a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></am3d:spPr>'
        f'<am3d:camera><am3d:pos x="0" y="0" z="{round(distance * scale)}"/>'
        f'<am3d:up dx="0" dy="{EMU_PER_METER}" dz="0"/><am3d:lookAt x="0" y="0" z="0"/>'
        f'<am3d:perspective fov="{round(field * ANGLE_UNIT)}"/></am3d:camera>'
        f'<am3d:trans><am3d:meterPerModelUnit n="{ratio}" d="{MODEL_UNIT}"/>'
        f'<am3d:preTrans {_point(-middle * scale, _SHIFTS)}/>'
        f'<am3d:scale><am3d:sx {unit}/><am3d:sy {unit}/><am3d:sz {unit}/></am3d:scale>'
        f'<am3d:rot {_point(_angles(turn), ("ax", "ay", "az"))}/>'
        f'<am3d:postTrans {_point(turn @ (middle - target) * scale, _SHIFTS)}/></am3d:trans>'
        f'<am3d:raster rName="Office3DRenderer" rVer="16.0.8326"><am3d:blip r:embed="{picture_id}"/></am3d:raster>'
        f'<am3d:objViewport viewportSz="{max(round(viewport), 1)}"/>{ambient}{lights}</am3d:model3d>')


def pptx_model(slide: Any, shape: Any, model: dict[str, Any], source: Element) -> None:
    """Turn the picture *shape* on *slide* into the 3D model *model*, the picture kept as what programs without
    3D models show; the model takes the picture's title, alt text, link, turn and flips, and the name of the
    element *source* it was drawn from (else a numbered ``3D Model`` name)."""
    import copy

    from pptx.opc.package import Part
    from pptx.oxml import parse_xml

    from ._xfrm import name_of

    package = slide.part.package
    part = Part(package.next_partname("/ppt/media/model3d%d.glb"), GLB_CONTENT_TYPE, package, model["glb"])
    model_id = slide.part.relate_to(part, MODEL3D_RELATIONSHIP)
    picture = shape._element
    cx, cy = int(shape.width), int(shape.height)
    graphic = model3d_xml(model["viewer"], model_id, picture.blip_rId, cx, cy)
    frame = picture.find(f"{{{P_NS}}}spPr/{{{A_NS}}}xfrm")
    turned = "".join(f' {name}="{frame.get(name)}"' for name in ("rot", "flipH", "flipV")
                     if frame is not None and frame.get(name) is not None)
    choice = parse_xml(
        f'<mc:AlternateContent xmlns:mc="{MC_NS}"><mc:Choice xmlns:am3d="{AM3D_NS}" Requires="am3d">'
        f'<p:graphicFrame xmlns:p="{P_NS}" xmlns:a="{A_NS}" xmlns:r="{REL}"><p:nvGraphicFramePr>'
        f'<p:cNvPr id="{shape.shape_id}" name="3D Model {shape.shape_id}"/><p:cNvGraphicFramePr>'
        f'<a:graphicFrameLocks noChangeAspect="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm{turned}><a:off x="{int(shape.left)}" y="{int(shape.top)}"/><a:ext cx="{cx}" cy="{cy}"/></p:xfrm>'
        f'<a:graphic><a:graphicData uri="{AM3D_NS}">{graphic}</a:graphicData></a:graphic></p:graphicFrame>'
        f"</mc:Choice><mc:Fallback/></mc:AlternateContent>")
    named = picture.find(f"{{{P_NS}}}nvPicPr/{{{P_NS}}}cNvPr")
    if named is not None:
        properties = choice[0][0][0]
        properties.replace(properties[0], copy.deepcopy(named))
        properties[0].set("name", name_of(source) or f"3D Model {shape.shape_id}")
    picture.addprevious(choice)
    choice[1].append(picture)


def docx_model_run(part: Any, number: int, picture_id: str, placed: Picture, source: Element,
                   model: dict[str, Any]) -> str:
    """A run holding the 3D model *model* where the picture *placed* goes, with the package picture *picture_id*
    as what programs without 3D models show; the drawing is named and titled from *source*."""
    from docx.opc.part import Part

    from ._docx import NAMESPACES, anchored_drawing, picture_graphic

    glb = Part(part.package.next_partname("/word/media/model3d%d.glb"), GLB_CONTENT_TYPE, model["glb"], part.package)
    model_id = part.relate_to(glb, MODEL3D_RELATIONSHIP)
    box = (placed.x, placed.y, placed.width, placed.height)
    cx, cy = (max(round(side * EMU_PER_UNIT), 1) for side in box[2:])
    flips = (placed.flip_x, placed.flip_y)
    graphic = model3d_xml(model["viewer"], model_id, picture_id, cx, cy)
    shown = anchored_drawing(number, "3D Model", box, graphic, uri=AM3D_NS, angle=placed.angle, flips=flips,
                             source=source)
    fallback = anchored_drawing(number, "3D Model", box, picture_graphic(number, picture_id, placed),
                                angle=placed.angle, flips=flips, source=source)
    return (f'<w:r {NAMESPACES}><mc:AlternateContent><mc:Choice xmlns:am3d="{AM3D_NS}" Requires="am3d">{shown}'
            f"</mc:Choice><mc:Fallback>{fallback}</mc:Fallback></mc:AlternateContent></w:r>")


def _carry_names(view: Element, picture: Element) -> None:
    """Give *picture* the id, label, title, description and aria-label of the *view* it stands for."""
    from ....model.elements.structure import Desc, Title

    for name in ("id", "aria-label"):
        value = view.attributes.get(name)
        if value:
            picture.attributes[name] = value
    if view.label:
        picture.label = view.label
    for child in view.children:
        if isinstance(child, (Title, Desc)):
            picture.add(child.clone())


_AXES = ("x", "y", "z")
_SHIFTS = ("dx", "dy", "dz")
_GIMBAL = 1e-9


def _angles(matrix: np.ndarray) -> np.ndarray:
    """The turns about x, then y, then z (``matrix = Rz @ Ry @ Rx``) in Office angle units, each in [0, 360)."""
    tilt = math.asin(max(-1.0, min(1.0, -float(matrix[2, 0]))))
    if abs(math.cos(tilt)) > _GIMBAL:
        roll, spin = math.atan2(matrix[2, 1], matrix[2, 2]), math.atan2(matrix[1, 0], matrix[0, 0])
    else:
        roll, spin = 0.0, math.atan2(-matrix[0, 1], matrix[1, 1])
    return np.array([math.degrees(angle) % 360 * ANGLE_UNIT for angle in (roll, tilt, spin)])


def _point(values: np.ndarray, names: tuple[str, str, str]) -> str:
    return " ".join(f'{name}="{int(value)}"' for name, value in zip(names, np.rint(values) + 0.0, strict=True))
