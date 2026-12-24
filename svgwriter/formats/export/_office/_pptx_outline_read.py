"""
PowerPoint shape geometry in: preset and custom outlines with their theme-aware fills and lines.
"""

from __future__ import annotations

import colorsys
import math
import warnings
from typing import Any

from ...._internal._numbers import clamp01
from ._constants import (
    ALPHA_SCALE,
    ANGLE_UNIT,
    EMU_PER_UNIT,
    ROUND_RECT_ADJUST,
    SCHEME_ALIASES,
    STYLE_LINE_WIDTH,
)
from ._drawingml import _a, read_gradient, read_line_style
from ._pptx_curved import preset_data
from ._pptx_presets import preset_points


def outline(properties: Any, left: float, top: float, width: float, height: float, *,
            scheme: dict[str, str] | None = None, style: Any = None) -> Any:
    """The geometry of a DrawingML ``spPr`` as a ``<path>`` with its solid or gradient fill and outline.

    Parameters
    ----------
    properties : lxml element
        The shape properties holding a preset or custom geometry.
    left, top, width, height : float
        The shape's box on the page, in user units.
    scheme : dict of str to str, optional
        Theme colors by slot (``accent1``, ``dk1``, ...) for ``<a:schemeClr>`` fills. Defaults to None.
    style : lxml element, optional
        The shape's ``<p:style>``: its fill and line references paint a shape without its own. Defaults
        to None.

    Returns
    -------
    Path, Group or None
        A group of paths, back to front, for a shape of overlapping pieces (the multiple documents of a
        flowchart); None when the geometry is unknown or nothing is painted.

    Examples
    --------
    >>> from lxml import etree
    >>> from svgwriter.formats.export._office._pptx_outline_read import outline
    >>> sp = etree.fromstring('<p:spPr xmlns:p="urn:p" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    ...     '<a:prstGeom prst="rect"/><a:solidFill><a:srgbClr val="FF0000"/></a:solidFill></p:spPr>')
    >>> outline(sp, 0, 0, 10, 5).get("fill").hex
    '#ff0000'
    """
    from ....model.elements.shapes import Path

    custom, preset = properties.find(_a("custGeom")), properties.find(_a("prstGeom"))
    if custom is not None:
        data = _custom_path(custom, left, top, width, height)
    elif preset is not None:
        data = _preset_path(preset.get("prst"), left, top, width, height, _adjustments(preset))
    else:
        return None
    if data is None:
        return None
    parts = data if isinstance(data, list) else [data]
    path = Path(parts[0])
    if custom is not None and sum(command.letter == "M" for command in parts[0]) > 1:
        path.set("fill-rule", "evenodd")
    fill, stroke = solid_color(properties.find(_a("solidFill")), scheme), None
    shade = properties.find(_a("gradFill"))
    if fill is None and shade is not None:
        fill = read_gradient(shade, left, top, width, height)
    if fill is None and shade is None and properties.find(_a("noFill")) is None and style is not None:
        fill = solid_color(_painting(style.find(_a("fillRef"))), scheme)
    line = properties.find(_a("ln"))
    if line is None and style is not None:
        stroke = solid_color(_painting(style.find(_a("lnRef"))), scheme)
        if stroke is not None:
            path.set("stroke-width", STYLE_LINE_WIDTH)
    if line is not None and line.find(_a("noFill")) is None:
        stroke = solid_color(line.find(_a("solidFill")), scheme)
        line_shade = line.find(_a("gradFill"))
        if stroke is None and line_shade is not None:
            stroke = read_gradient(line_shade, left, top, width, height)
        if stroke is not None:
            stroke_width = int(line.get("w", EMU_PER_UNIT)) / EMU_PER_UNIT
            path.set("stroke-width", stroke_width)
            read_line_style(path, line, stroke_width)
    if fill is None and stroke is None:
        return None
    path.set("fill", fill if fill is not None else "none")
    if stroke is not None:
        path.set("stroke", stroke)
    if len(parts) == 1:
        return path
    from ....model.elements.structure import Group

    group = Group(path)
    for part in parts[1:]:
        piece = path.clone()
        piece.d = part
        group.add(piece)
    return group


def solid_color(fill: Any, scheme: dict[str, str] | None = None) -> Any:
    """The color of an ``<a:solidFill>`` (or a style reference): an RGB value or a theme slot, alpha included."""
    from ....model.color.color import Color

    if fill is None:
        return None
    rgb, slot = fill.find(_a("srgbClr")), fill.find(_a("schemeClr"))
    if rgb is not None:
        value, source = Color.from_string("#" + rgb.get("val")), rgb
    elif slot is not None and scheme:
        name: str = slot.get("val", "")
        code = scheme.get(SCHEME_ALIASES.get(name, name))
        if code is None:
            return None
        value, source = Color.from_string(code), slot
    else:
        return None
    value = _modified(value, source)
    alpha = source.find(_a("alpha"))
    return value.with_alpha(int(alpha.get("val")) / ALPHA_SCALE) if alpha is not None else value


def _modified(value: Any, source: Any) -> Any:
    """*value* with DrawingML's color changes applied in order: ``lumMod``/``lumOff`` (lighter, darker),
    ``tint`` (towards white) and ``shade`` (towards black)."""
    from ....model.color.color import Color

    red, green, blue = value.r, value.g, value.b
    for change in source:
        name, amount = local_name(change), int(change.get("val", ALPHA_SCALE)) / ALPHA_SCALE
        if name in ("lumMod", "lumOff"):
            hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
            lightness = clamp01(lightness * amount if name == "lumMod" else lightness + amount)
            red, green, blue = colorsys.hls_to_rgb(hue, lightness, saturation)
        elif name == "tint":
            red, green, blue = (channel + (1 - channel) * (1 - amount) for channel in (red, green, blue))
        elif name == "shade":
            red, green, blue = (channel * amount for channel in (red, green, blue))
    if (red, green, blue) == (value.r, value.g, value.b):
        return value
    return Color(red, green, blue, value.a)


def local_name(node: Any) -> str:
    """The local name of an XML element (``lumMod`` for ``{ns}lumMod``)."""
    tag = node.tag if isinstance(node.tag, str) else ""
    return tag.rsplit("}", 1)[-1]


def _custom_path(geometry: Any, left: float, top: float, width: float, height: float) -> Any:
    """The ``<a:path>`` commands mapped from their own ``w``/``h`` box onto the shape."""
    from ...._internal._pathbuilder import PathBuilder

    builder = PathBuilder()
    for path in geometry.iter(_a("path")):
        scale_x = width / int(path.get("w", 1) or 1)
        scale_y = height / int(path.get("h", 1) or 1)
        for command in path:
            points = [(left + int(p.get("x")) * scale_x, top + int(p.get("y")) * scale_y)
                      for p in command.iter(_a("pt"))]
            name = command.tag.rsplit("}", 1)[-1]
            if name == "moveTo":
                builder.move_to(*points[0])
            elif name == "lnTo":
                builder.line_to(*points[0])
            elif name == "cubicBezTo":
                builder.curve_to(*points[0], *points[1], *points[2])
            elif name == "quadBezTo":
                builder.quad_to(*points[0], *points[1])
            elif name == "arcTo":
                _arc(builder, command, scale_x, scale_y)
            elif name == "close":
                builder.close()
    data = builder.build()
    return data if len(data) else None


def _adjustments(preset: Any) -> dict[str, float]:
    """A preset's adjust-handle values (``<a:avLst><a:gd name="adj" fmla="val 25000"/>``) as fractions."""
    values = {}
    for guide in preset.iter(_a("gd")):
        formula = str(guide.get("fmla", "")).split()
        if len(formula) == 2 and formula[0] == "val":
            values[str(guide.get("name"))] = float(formula[1]) / ALPHA_SCALE
    return values


def _preset_path(name: str | None, left: float, top: float, width: float, height: float,
                 adjust: dict[str, float] | None = None) -> Any:
    """Outlines of the common preset shapes."""
    from ....model.elements.shapes import Ellipse, Line, Polygon, Rect

    if name == "rect":
        return Rect(left, top, width, height).local_outline()
    if name == "roundRect":
        radius = min(width, height) * (adjust or {}).get("adj", ROUND_RECT_ADJUST / ALPHA_SCALE)
        return Rect(left, top, width, height, rx=radius).local_outline()
    if name == "ellipse":
        return Ellipse(left + width / 2, top + height / 2, width / 2, height / 2).local_outline()
    if name in ("line", "straightConnector1"):
        return Line(left, top, left + width, top + height).local_outline()
    points = preset_points(str(name), left, top, width, height, adjust)
    if points is None:
        curved = preset_data(str(name), left, top, width, height, adjust)
        if curved is not None:
            return curved
        warnings.warn(f"PowerPoint shape {name!r} is not supported yet; drawn as its box", stacklevel=6)
        return Rect(left, top, width, height).local_outline()
    return Polygon(points).local_outline()


def _painting(reference: Any) -> Any:
    """A style's fill or line reference, or None when it is ``idx="0"`` (no fill, no line)."""
    return None if reference is None or reference.get("idx") == "0" else reference


def _arc(builder: Any, command: Any, scale_x: float, scale_y: float) -> None:
    """An ``<a:arcTo>``: the arc of the ellipse with radii ``wR``, ``hR`` from the pen, by its start and swing angles.

    DrawingML angles are visual angles on the ellipse; they are turned into its parametric angles first.
    Arcs whose sizes are guide names rather than numbers are skipped.
    """
    try:
        rx, ry = abs(int(command.get("wR")) * scale_x), abs(int(command.get("hR")) * scale_y)
        start, swing = (math.radians(int(command.get(name)) / ANGLE_UNIT) for name in ("stAng", "swAng"))
    except (TypeError, ValueError):
        return
    if not rx or not ry or not swing:
        return
    first = math.atan2(rx * math.sin(start), ry * math.cos(start))
    last = math.atan2(rx * math.sin(start + swing), ry * math.cos(start + swing))
    turns = round((swing - (last - first)) / math.tau)
    last += turns * math.tau
    x, y = builder.current_point
    center_x, center_y = x - rx * math.cos(first), y - ry * math.sin(first)
    pieces = max(1, math.ceil(abs(last - first) / math.pi - 1e-9))
    for piece in range(1, pieces + 1):
        angle = first + (last - first) * piece / pieces
        builder.arc_to(rx, ry, 0, False, swing > 0, center_x + rx * math.cos(angle), center_y + ry * math.sin(angle))
