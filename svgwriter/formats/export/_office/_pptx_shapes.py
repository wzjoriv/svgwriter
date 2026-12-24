"""
PowerPoint shapes out: outlines as custom-geometry shapes with their paints, and images as pictures or movies.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

from . import require
from ._constants import (
    A_NS,
    ALPHA_SCALE,
    ANGLE_UNIT,
    BLOCK_PIXELS,
    BLOCK_SCALE,
    GRADIENT_PIXELS,
    GRADIENT_SCALE,
    MOVIE_TYPES,
)
from ._drawingml import _a, gradient_xml, line_style, shapes_radial

if TYPE_CHECKING:
    from pathlib import Path

    from ...._internal._flat._flatten import Item
    from ...._internal._flat._paints import Shading
    from ....model.color.color import Color
    from ....model.elements.core import Element
    from ....model.elements.structure import Image
    from ....model.pathdata.data import BBox, PathData
    from .._pictures import Picture


@dataclass(frozen=True)
class Place:
    """Maps page user units onto a slide: EMU per unit and the offset that centers the page."""

    scale: float
    dx: float = 0.0
    dy: float = 0.0

    def emu(self, x: float, y: float, width: float, height: float) -> tuple[int, int, int, int]:
        return (round((x + self.dx) * self.scale), round((y + self.dy) * self.scale),
                round(width * self.scale), round(height * self.scale))


def freeform(slide: Any, item: Item, place: Place) -> Any:
    """One flattened item as a custom-geometry shape with its paints; None when it has no extent."""
    shapes_module = require("pptx.enum.shapes")
    oxml = require("pptx.oxml")
    from ....ops import from_skia, to_skia

    data = from_skia(to_skia(item.data))
    box = data.bbox
    if box is None:
        return None
    scale = place.scale
    left, top, _, _ = place.emu(box.x, box.y, 0, 0)
    width, height = max(box.width * scale, 1.0), max(box.height * scale, 1.0)
    geometry = geometry_xml(data, box.x, box.y, scale, round(width), round(height))
    if item.shading is not None and not shapes_radial(item.shading):
        image = slide.shapes.add_picture(io.BytesIO(shading_png(item.shading, box, item.fill_opacity)), left, top,
                                         round(width), round(height))
        frame = image._element.spPr
        frame.replace(frame.find(_a("prstGeom")), oxml.parse_xml(geometry))
        if item.stroke is None or item.stroke_width <= 0:
            return image
        item = replace(item, shading=None, fill=None)
    shape = slide.shapes.add_shape(shapes_module.MSO_SHAPE.RECTANGLE, left, top, round(width), round(height))
    element = shape._element
    style = element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style")
    if style is not None:
        element.remove(style)
    properties = element.spPr
    preset = properties.find(_a("prstGeom"))
    properties.replace(preset, oxml.parse_xml(geometry))
    paint(shape.fill, item.fill, item.fill_opacity)
    solid = properties.find(_a("solidFill"))
    if item.shading is not None and solid is not None:
        properties.replace(solid, oxml.parse_xml(gradient_xml(item.shading, box, item.fill_opacity)))
    if item.stroke is None or item.stroke_width <= 0:
        shape.line.fill.background()
    else:
        paint(shape.line.fill, item.stroke, item.stroke_opacity)
        shape.line.width = round(item.stroke_width * scale)
        line = properties.find(_a("ln"))
        solid_line = line.find(_a("solidFill"))
        if item.stroke_shading is not None and solid_line is not None and shapes_radial(item.stroke_shading):
            line.replace(solid_line, oxml.parse_xml(gradient_xml(item.stroke_shading, box, item.stroke_opacity)))
        line_style(line, item.stroke_width, item.dashes, item.linecap, item.linejoin, item.miter_limit,
                   item.dash_offset)
    return shape


def shading_png(shading: Shading, box: BBox, opacity: float) -> bytes:
    """The gradient *shading* painted over the page box *box* as PNG bytes, for fills DrawingML can't shape."""
    from ....document import Document
    from ....model.color.color import Color
    from ....model.elements.structure import Image

    m = shading.matrix
    fx, fy, _, cx, cy, radius = shading.coords
    opacities = shading.opacities or (1.0,) * len(shading.stops)
    stops = "".join(f'<stop offset="{offset}" stop-color="{Color(*color.rgb).hex}" '
                    f'stop-opacity="{color.uint8[3] / 255 * alpha * opacity}"/>'
                    for (offset, color), alpha in zip(shading.stops, opacities, strict=True))
    markup = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{box.width}" height="{box.height}"><defs>'
              f'<radialGradient id="g" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{radius}" fx="{fx}" '
              f'fy="{fy}" gradientTransform="matrix({m.a} {m.b} {m.c} {m.d} {m.e - box.x} {m.f - box.y})">{stops}'
              f'</radialGradient></defs><rect width="{box.width}" height="{box.height}" fill="url(#g)"/></svg>')
    side = max(box.width, box.height) or 1.0
    pixels = Document.from_string(markup, "svg").rasterize(scale=min(GRADIENT_PIXELS / side, GRADIENT_SCALE))
    return Image(pixels, 0, 0, box.width, box.height).encode("png")


def geometry_xml(data: PathData, x0: float, y0: float, scale: float, width: int, height: int) -> str:
    """``<a:custGeom>`` with the path in shape-local EMU."""
    from ....model.pathdata.commands import ClosePath, CurveTo, LineTo, MoveTo, QuadTo

    def point(x: float, y: float) -> str:
        return f'<a:pt x="{round((x - x0) * scale)}" y="{round((y - y0) * scale)}"/>'

    parts = []
    for command in data:
        if isinstance(command, MoveTo):
            parts.append(f"<a:moveTo>{point(command.x, command.y)}</a:moveTo>")
        elif isinstance(command, LineTo):
            parts.append(f"<a:lnTo>{point(command.x, command.y)}</a:lnTo>")
        elif isinstance(command, QuadTo):
            parts.append(f"<a:quadBezTo>{point(command.x1, command.y1)}{point(command.x, command.y)}</a:quadBezTo>")
        elif isinstance(command, CurveTo):
            parts.append(f"<a:cubicBezTo>{point(command.x1, command.y1)}{point(command.x2, command.y2)}"
                         f"{point(command.x, command.y)}</a:cubicBezTo>")
        elif isinstance(command, ClosePath):
            parts.append("<a:close/>")
    return (f'<a:custGeom xmlns:a="{A_NS}"><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
            f'<a:rect l="0" t="0" r="r" b="b"/><a:pathLst><a:path w="{width}" h="{height}">'
            f'{"".join(parts)}</a:path></a:pathLst></a:custGeom>')


def paint(fill: Any, color: Color | None, opacity: float) -> None:
    """A solid fill (with alpha) or none."""
    dml = require("pptx.dml.color")
    if color is None or opacity <= 0:
        fill.background()
        return
    fill.solid()
    red, green, blue, _ = color.uint8
    fill.fore_color.rgb = dml.RGBColor(red, green, blue)
    if opacity < 1:
        solid = fill._xPr.find(_a("solidFill")) if hasattr(fill, "_xPr") else None
        target = solid.find(_a("srgbClr")) if solid is not None else None
        if target is not None:
            alpha = target.makeelement(_a("alpha"), {"val": str(round(opacity * ALPHA_SCALE))})
            target.append(alpha)



def glue_targets(glued: dict[str, Any], shape: Any, source: Any) -> None:
    """Remember *shape* as the first drawn shape of *source* and of each ancestor with an id."""
    node = source
    while shape is not None and node is not None:
        name = node.attributes.get("id")
        if name is not None:
            glued.setdefault(str(name), shape)
        node = node.parent


def picture(slide: Any, placed: Picture, place: Place) -> Any:
    """A placed image as a picture (turned, mirrored, clipped to its outline and faded as drawn), or as a movie
    with the image as its poster when it is a video PowerPoint can play."""
    oxml = require("pptx.oxml")
    image = placed.image
    box = place.emu(placed.x, placed.y, placed.width, placed.height)
    movie = _movie_file(image)
    if movie is not None:
        shape = slide.shapes.add_movie(str(movie[0]), *box, poster_frame_image=io.BytesIO(image.encode("png")),
                                       mime_type=movie[1])
    else:
        shape = slide.shapes.add_picture(io.BytesIO(_blocky_png(image, placed.width, placed.height)), *box)
    properties = shape._element.spPr
    turn(properties, placed.angle, placed.flip_x, placed.flip_y)
    outline = placed.local_clip
    if outline is not None:
        geometry = geometry_xml(outline, 0.0, 0.0, place.scale, max(box[2], 1), max(box[3], 1))
        properties.replace(properties.find(_a("prstGeom")), oxml.parse_xml(geometry))
    if placed.opacity < 1:
        blip = shape._element.find(f".//{{{A_NS}}}blip")
        if blip is not None:
            blip.insert(0, blip.makeelement(_a("alphaModFix"), {"amt": str(round(placed.opacity * ALPHA_SCALE))}))
    return shape


def turn(properties: Any, angle: float, flip_x: bool, flip_y: bool) -> None:
    """Set the rotation and flips of a shape's ``<a:xfrm>``.

    Examples
    --------
    >>> from lxml import etree
    >>> from svgwriter.formats.export._office._pptx_shapes import turn
    >>> sp = etree.fromstring('<p:spPr xmlns:p="urn:p" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    ...                       '<a:xfrm/></p:spPr>')
    >>> turn(sp, 90.0, True, False)
    >>> dict(sp[0].attrib)
    {'rot': '5400000', 'flipH': '1'}
    """
    transform = properties.find(_a("xfrm"))
    if transform is None:
        return
    if angle:
        transform.set("rot", str(round(angle * ANGLE_UNIT)))
    if flip_x:
        transform.set("flipH", "1")
    if flip_y:
        transform.set("flipV", "1")


def _blocky_png(image: Image, width: float, height: float) -> bytes:
    """*image* as PNG bytes; a pixelated one enlarged by whole pixels so smoothing keeps its squares hard."""
    from ...._internal._render._layers import pixelated
    from ....model.elements.structure import Image

    if not pixelated(image):
        return image.encode("png")
    rgba = image.to_array(mode="rgba")
    rows, columns = rgba.shape[:2]
    wanted = max(width * BLOCK_SCALE / columns, height * BLOCK_SCALE / rows)
    factor = max(1, min(math.ceil(wanted), BLOCK_PIXELS // max(rows, columns, 1)))
    if factor == 1:
        return image.encode("png")
    return Image(rgba.repeat(factor, axis=0).repeat(factor, axis=1)).encode("png")


def _movie_file(image: Element) -> tuple[Path, str] | None:
    """The video file and its media type for a video whose footage is a whole file PowerPoint can play."""
    from ....motion.video import Video

    if not isinstance(image, Video):
        return None
    try:
        footage = image.footage
    except FileNotFoundError:
        return None
    kind = MOVIE_TYPES.get(footage.path.suffix.lower()) if footage.path is not None else None
    if kind is None or footage.path is None or not footage._whole_file():
        return None
    return footage.path, kind
