"""
draw.io cells for the parts of a flattened drawing: shapes, lines, text and pictures, with their styles.
"""

from __future__ import annotations

import base64
import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ...._internal._losses import lost
from .._nodes import nonzero, outline_of
from ._constants import (
    GEOMETRY_TOLERANCE,
    LINE_HEIGHT,
    MIN_EXTENT,
    PERCENT,
    SHAPE_ELLIPSE,
    SHAPE_IMAGE,
    SHAPE_RECT,
    SHAPE_RHOMBUS,
    SHAPE_STENCIL,
    SHAPE_TEXT,
)
from ._stencil import stencil_style

if TYPE_CHECKING:
    from ...._internal._flat._flatten import Item, Point
    from ...._internal._flat._text_runs import TextRun
    from ....model.elements.core import Element

__all__ = ["Cell", "font_style", "image_cell", "item_cell", "paint_style", "text_cell"]

Box = tuple[float, float, float, float]


@dataclass
class Cell:
    """One draw.io cell before it is written: a shape (``box``) or a line (``points``), its style and value.

    Attributes
    ----------
    kind : str
        ``"rect"``, ``"ellipse"``, ``"stencil"``, ``"text"``, ``"image"``, ``"line"``, ``"edge"`` or ``"group"``.
    style : dict
        The style keys in order.
    box : tuple of float or None
        ``(x, y, width, height)`` on the page, for shapes.
    points : list of Point
        The line's points on the page, first and last included, for lines and edges.
    value : str
        The label.
    link : str or None
        The cell's hyperlink.
    element : Element or None
        What the cell draws, in the flattened copy (ties connectors to the cells of their ends).
    id, parent : str
        The cell's id and its parent's, once known.
    ends : tuple of str or None
        The ids an edge's start and end are glued to.
    offset : Point or None
        How far an edge's label sits from the middle of the edge.
    """

    kind: str
    style: dict[str, Any]
    box: Box | None = None
    points: list[Point] = field(default_factory=list)
    value: str = ""
    link: str | None = None
    element: Element | None = None
    id: str = ""
    parent: str = ""
    ends: tuple[str | None, str | None] = (None, None)
    offset: Point | None = None


def paint_style(item: Item, closed: bool = True) -> dict[str, Any]:
    """The fill, stroke, opacity, dash and gradient keys of *item* (no fill when it is an open line)."""
    style: dict[str, Any] = {}
    filled = item.fill is not None and closed
    style["fillColor"] = item.fill.hex if filled and item.fill is not None else "none"
    style["strokeColor"] = item.stroke.hex if item.stroke is not None and item.stroke_width > 0 else "none"
    if item.stroke is not None:
        style["strokeWidth"] = float(item.stroke_width)
    if filled and item.fill_opacity < 1:
        style["fillOpacity"] = float(round(item.fill_opacity * PERCENT))
    if item.stroke is not None and item.stroke_opacity < 1:
        style["strokeOpacity"] = float(round(item.stroke_opacity * PERCENT))
    if item.dashes:
        style.update(dashed=1, dashPattern=" ".join(f"{dash:g}" for dash in item.dashes), fixDash=1)
    if filled and item.shading is not None:
        style.update(_gradient(item))
    return style


def _gradient(item: Item) -> dict[str, Any]:
    """The two-color draw.io gradient nearest *item*'s gradient."""
    shading = item.shading
    assert shading is not None
    stops = shading.stops
    if len(stops) > 2 or (shading.kind == "radial" and shading.coords[:2] != shading.coords[3:5]):
        lost("gradient simplified to its end colors", "gradients simplified to their end colors")
    first, last = stops[0][1].hex, stops[-1][1].hex
    if shading.kind == "radial":
        return {"fillColor": first, "gradientColor": last, "gradientDirection": "radial"}
    x1, y1, x2, y2 = shading.coords[:4]
    start, end = shading.matrix.map(x1, y1), shading.matrix.map(x2, y2)
    dx, dy = end.x - start.x, end.y - start.y
    direction = ("east" if dx >= 0 else "west") if abs(dx) >= abs(dy) else ("south" if dy >= 0 else "north")
    if abs(dx) > GEOMETRY_TOLERANCE and abs(dy) > GEOMETRY_TOLERANCE:
        lost("slanted gradient turned to the nearest side", "slanted gradients turned to the nearest side")
    return {"fillColor": first, "gradientColor": last, "gradientDirection": direction}


def item_cell(item: Item) -> Cell:
    """The cell drawing one painted outline: a rectangle or ellipse when it is one, a line, else a stencil.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> doc = svg.Document(40, 20)
    >>> _ = doc.rect(2, 2, 10, 8, rx=2, fill="teal")
    >>> _ = doc.circle(30, 10, 5, fill="red")
    >>> [(cell.kind, cell.box) for cell in map(item_cell, flatten(doc).items)]
    [('rect', (2.0, 2.0, 10.0, 8.0)), ('ellipse', (25.0, 5.0, 10.0, 10.0))]
    """
    found = outline_of(item)
    if found.box is None:
        return Cell("line", paint_style(item, closed=False), points=[], element=item.source, link=item.link)
    if found.kind == "rect":
        style: dict[str, Any] = {"rounded": 1 if found.radius else 0, "whiteSpace": "wrap", "html": 1}
        if found.radius:
            style.update(absoluteArcSize=1, arcSize=float(found.radius * 2))
        return Cell(SHAPE_RECT, {**style, **paint_style(item)}, found.box, element=item.source, link=item.link)
    if found.kind in ("ellipse", "diamond"):
        shape = {"ellipse": {"ellipse": ""}, "diamond": {"rhombus": ""}}[found.kind]
        return Cell(SHAPE_ELLIPSE if found.kind == "ellipse" else SHAPE_RHOMBUS,
                    {**shape, "whiteSpace": "wrap", "html": 1, **paint_style(item)}, found.box,
                    element=item.source, link=item.link)
    if found.kind == "line":
        style = {"endArrow": "none", "html": 1, "rounded": 0, **paint_style(item, closed=False)}
        style.pop("fillColor", None)
        return Cell("line", style, points=found.points, element=item.source, link=item.link)
    x, y, w, h = found.box
    size = (max(w, MIN_EXTENT), max(h, MIN_EXTENT))
    style = {"shape": stencil_style(nonzero(item), (x, y), size), "whiteSpace": "wrap", "html": 1,
             **paint_style(item, closed=found.closed or item.fill is not None)}
    return Cell(SHAPE_STENCIL, style, (x, y, *size), element=item.source, link=item.link)


def font_style(run: TextRun, size: float) -> dict[str, Any]:
    """The draw.io font keys of a text run drawn at *size*."""
    family = run.family.split(",")[0].strip().strip("'\"") or "Helvetica"
    bits = (1 if run.bold else 0) | (2 if run.italic else 0) | (4 if "underline" in run.decorations else 0)
    style: dict[str, Any] = {"fontFamily": family, "fontSize": float(size), "fontColor": run.fill.hex if run.fill else "none"}
    if bits:
        style["fontStyle"] = bits
    if "line-through" in run.decorations:
        style["fontStyle"] = bits | 8
    if run.opacity < 1:
        style["textOpacity"] = float(round(run.opacity * PERCENT))
    return style


def text_cell(run: TextRun) -> Cell:
    """A plain-text label cell holding one run, its box set so draw.io puts the baseline where the run has it.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> doc = svg.Document(100, 40)
    >>> _ = doc.text("Hi", x=10, y=30, font_size=20)
    >>> cell = text_cell(flatten(doc, text=True).texts[0])
    >>> cell.value, cell.box[:2], cell.style["fontSize"]
    ('Hi', (10.0, 11.0), 20.0)
    """
    matrix = run.matrix
    stretch = math.sqrt(abs(matrix.determinant))
    size, width = run.size * stretch, run.width * stretch
    height = size * LINE_HEIGHT
    angle = math.atan2(matrix.b, matrix.a)
    top = 1 - size
    center_x = matrix.e + math.cos(angle) * width / 2 - math.sin(angle) * (top + height / 2)
    center_y = matrix.f + math.sin(angle) * width / 2 + math.cos(angle) * (top + height / 2)
    style: dict[str, Any] = {SHAPE_TEXT: "", "html": 0, "strokeColor": "none", "fillColor": "none", "align": "left",
                             "verticalAlign": "top", "spacing": 0, "whiteSpace": "nowrap", **font_style(run, size)}
    degrees = math.degrees(angle) % 360
    if abs(degrees) > GEOMETRY_TOLERANCE and abs(degrees - 360) > GEOMETRY_TOLERANCE:
        style["rotation"] = float(degrees)
    box = (center_x - width / 2, center_y - height / 2, width, height)
    return Cell(SHAPE_TEXT, style, box, value=run.text, element=run.source)


def image_cell(image: Any, matrix: Any) -> Cell:
    """A picture cell holding the image's pixels as a PNG, over its upright page box."""
    from ...._internal._render._layers import pixel_box

    box = pixel_box(image, matrix)
    data = base64.b64encode(image.encode("png")).decode("ascii")
    style = {"shape": SHAPE_IMAGE, "imageAspect": 0, "html": 1, "image": f"data:image/png,{data}"}
    return Cell(SHAPE_IMAGE, style, (box.x, box.y, box.width, box.height), element=image)
