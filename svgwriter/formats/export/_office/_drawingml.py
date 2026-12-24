"""
DrawingML paints and line styles: SVG gradients, dashes, caps and joins to and from ``<a:gradFill>`` and ``<a:ln>``.
"""

from __future__ import annotations

import itertools
import math
from typing import TYPE_CHECKING, Any

from ...._internal._losses import lost
from ._constants import A_NS, ALPHA_SCALE, ANGLE_UNIT, CAPS, JOINS, MITER_SCALE

if TYPE_CHECKING:
    from ...._internal._flat._paints import Shading
    from ....model.color.color import Color
    from ....model.elements.core import Element
    from ....model.pathdata.data import BBox

__all__ = ["gradient_xml", "line_style", "offset_dashes", "read_gradient", "read_line_style", "shapes_radial"]

Rgba = tuple[float, float, float, float]


def _a(tag: str) -> str:
    return f"{{{A_NS}}}{tag}"


def _at(stops: list[tuple[float, Rgba]], t: float) -> Rgba:
    """The padded color of a stop list at offset *t*."""
    if t <= stops[0][0]:
        return stops[0][1]
    for (o0, c0), (o1, c1) in zip(stops, stops[1:], strict=False):
        if t <= o1:
            k = (t - o0) / (o1 - o0) if o1 > o0 else 1.0
            return tuple(a + (b - a) * k for a, b in zip(c0, c1, strict=True))  # type: ignore[return-value]
    return stops[-1][1]


def _quantized(color: Color) -> Rgba:
    """The color's channels rounded to 8 bits, as floats in ``0..1``."""
    r, g, b, a = color.uint8
    return (r / 255, g / 255, b / 255, a / 255)


def _reposition(stops: list[tuple[float, Rgba]], low: float, high: float) -> list[tuple[float, Rgba]]:
    """Stops re-expressed over ``low..high`` of the original offsets, with end stops for the padding."""
    span = high - low or 1.0
    inner = [((o - low) / span, c) for o, c in stops if low < o < high]
    return [(0.0, _at(stops, low)), *inner, (1.0, _at(stops, high))]


def gradient_xml(shading: Shading, box: BBox, opacity: float) -> str:
    """``<a:gradFill>`` for a flattened gradient fill over the page box *box*.

    Parameters
    ----------
    shading : Shading
        The gradient with its page matrix.
    box : BBox
        The filled outline's page box; DrawingML stretches gradients over it.
    opacity : float
        Fill opacity multiplied into every stop.

    Returns
    -------
    str
        The fill, with its namespace declared. Linear gradients are exact, as
        are radial ones that :func:`shapes_radial` accepts; other radial ones
        are centered on the gradient center and reach its radius.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._flat._flatten import flatten
    >>> from svgwriter.formats.export._office._drawingml import gradient_xml
    >>> doc = svg.Document(100, 50)
    >>> _ = doc.rect(0, 0, 100, 50, fill=svg.LinearGradient.horizontal("red", "blue"))
    >>> item = flatten(doc).items[0]
    >>> '<a:lin ang="0" scaled="0"/>' in gradient_xml(item.shading, item.data.bbox, 1.0)
    True
    """
    opacities = shading.opacities or (1.0,) * len(shading.stops)
    stops = [(offset, (*_quantized(color)[:3], _quantized(color)[3] * opacity))
             for (offset, color), opacity in zip(shading.stops, opacities, strict=True)]
    matrix = shading.matrix
    corners = [(box.x, box.y), (box.x + box.width, box.y), (box.x, box.y + box.height),
               (box.x + box.width, box.y + box.height)]
    if shading.kind == "axial":
        x1, y1, x2, y2 = shading.coords[:4]
        dx, dy = x2 - x1, y2 - y1
        length = dx * dx + dy * dy or 1.0
        inverse = matrix.inverse()
        gx = (inverse.a * dx + inverse.b * dy) / length
        gy = (inverse.c * dx + inverse.d * dy) / length

        def param(x: float, y: float) -> float:
            u, v = inverse.map(x, y)
            return ((u - x1) * dx + (v - y1) * dy) / length

        values = [param(x, y) for x, y in corners]
        placed = _reposition(stops, min(values), max(values))
        angle = round(math.degrees(math.atan2(gy, gx)) % 360 * ANGLE_UNIT)
        shape = f'<a:lin ang="{angle}" scaled="0"/>'
    else:
        cx, cy, radius = shading.coords[3:6]
        center_x, center_y = matrix.map(cx, cy)
        reach = max(math.hypot(x - center_x, y - center_y) for x, y in corners) or 1.0
        placed = _reposition(stops, 0.0, reach / (radius * math.sqrt(abs(matrix.determinant)) or 1.0))
        left = round((center_x - box.x) / (box.width or 1.0) * ALPHA_SCALE)
        top = round((center_y - box.y) / (box.height or 1.0) * ALPHA_SCALE)
        shape = (f'<a:path path="circle"><a:fillToRect l="{left}" t="{top}" r="{ALPHA_SCALE - left}" '
                 f'b="{ALPHA_SCALE - top}"/></a:path>')
    entries = "".join(
        f'<a:gs pos="{round(offset * ALPHA_SCALE)}"><a:srgbClr val="{_hex(color)}">'
        f'<a:alpha val="{round(color[3] * opacity * ALPHA_SCALE)}"/></a:srgbClr></a:gs>'
        for offset, color in placed)
    return f'<a:gradFill xmlns:a="{A_NS}" rotWithShape="1"><a:gsLst>{entries}</a:gsLst>{shape}</a:gradFill>'


def shapes_radial(shading: Shading) -> bool:
    """Whether DrawingML draws *shading* as it is: an axial one, or a radial one that stays a centered circle.

    Parameters
    ----------
    shading : Shading
        The gradient with its page matrix.

    Returns
    -------
    bool
        False for a radial gradient with a focal point off its center, or
        whose matrix stretches or skews it into an ellipse.

    Examples
    --------
    >>> from svgwriter._internal._flat._paints import Shading
    >>> from svgwriter.formats.export._office._drawingml import shapes_radial
    >>> from svgwriter.model.transform.matrix import Matrix
    >>> shapes_radial(Shading("radial", (5, 5, 0, 5, 5, 5), [], Matrix(2, 0, 0, 2, 0, 0)))
    True
    >>> shapes_radial(Shading("radial", (5, 5, 0, 5, 5, 5), [], Matrix(2, 0, 0, 1, 0, 0)))
    False
    """
    if shading.kind != "radial":
        return True
    fx, fy, _, cx, cy, radius = shading.coords
    m = shading.matrix
    size = max(abs(m.a), abs(m.b), abs(m.c), abs(m.d)) or 1.0
    tolerance = 1e-6 * size
    conformal = ((abs(m.a - m.d) <= tolerance and abs(m.b + m.c) <= tolerance)
                 or (abs(m.a + m.d) <= tolerance and abs(m.b - m.c) <= tolerance))
    return conformal and math.hypot(fx - cx, fy - cy) <= 1e-6 * (abs(radius) or 1.0)


def srgb_hex(color: Color) -> str:
    """The color's 8-bit sRGB channels as ``RRGGBB``, the form of an ``srgbClr`` value."""
    red, green, blue, _ = color.uint8
    return f"{red:02X}{green:02X}{blue:02X}"


def _hex(color: Rgba) -> str:
    return "".join(f"{round(channel * 255):02X}" for channel in color[:3])


def line_style(line: Any, width: float, dashes: tuple[float, ...], cap: str, join: str, miter: float,
               offset: float = 0.0) -> None:
    """Add dashes, cap and join to an ``<a:ln>`` that already holds its fill.

    DrawingML dashes start at the line's start, so a dash offset turns the pattern instead (see
    :func:`offset_dashes`); an offset that starts the line inside a gap of a capped line is reported.

    Parameters
    ----------
    line : lxml element
        The ``<a:ln>``.
    width : float
        Stroke width, in the same units as *dashes*.
    dashes : tuple of float
        SVG dash lengths; empty for a solid line.
    cap, join : str
        ``stroke-linecap`` and ``stroke-linejoin``.
    miter : float
        ``stroke-miterlimit``.
    offset : float, optional
        ``stroke-dashoffset``, in the units of *dashes*. Defaults to 0.

    Examples
    --------
    >>> from lxml import etree
    >>> from svgwriter.formats.export._office._drawingml import line_style
    >>> line = etree.Element("{http://schemas.openxmlformats.org/drawingml/2006/main}ln")
    >>> line_style(line, 2.0, (4.0, 2.0), "round", "bevel", 4.0)
    >>> line.get("cap"), [child.tag.split("}")[1] for child in line]
    ('rnd', ['custDash', 'bevel'])
    """
    line.set("cap", CAPS.get(cap, "flat"))
    if dashes and width > 0:
        pattern, exact = offset_dashes(dashes, offset, cap)
        if not exact:
            lost("dash offset approximated (the line starts with a dot)",
                 "dash offsets approximated (the lines start with a dot)")
        custom = line.makeelement(_a("custDash"), {})
        for dash, space in zip(pattern[::2], pattern[1::2], strict=True):
            custom.append(line.makeelement(_a("ds"), {"d": str(round(dash / width * ALPHA_SCALE)),
                                                     "sp": str(round(space / width * ALPHA_SCALE))}))
        line.append(custom)
    tag = JOINS.get(join, "miter")
    attributes = {"lim": str(round(miter * MITER_SCALE))} if tag == "miter" else {}
    line.append(line.makeelement(_a(tag), attributes))


def offset_dashes(dashes: tuple[float, ...], offset: float, cap: str = "butt") -> tuple[list[float], bool]:
    """A dash and gap list turned so it starts *offset* along the pattern, as DrawingML (no dash offset) takes it.

    Parameters
    ----------
    dashes : tuple of float
        SVG dash lengths; an odd count repeats once, as SVG does.
    offset : float
        ``stroke-dashoffset``.
    cap : str, optional
        ``stroke-linecap``. Defaults to "butt".

    Returns
    -------
    tuple of (list of float, bool)
        Dash and gap lengths in pairs, and whether they draw exactly: an offset that starts inside a gap
        becomes a zero-length dash, invisible only with butt caps.

    Examples
    --------
    >>> from svgwriter.formats.export._office._drawingml import offset_dashes
    >>> offset_dashes((10.0, 5.0), 3.0)
    ([7.0, 5.0, 3.0, 0], True)
    >>> offset_dashes((10.0, 5.0), 12.0, "round")
    ([0, 3.0, 10.0, 2.0], False)
    """
    pattern = list(dashes) * (2 if len(dashes) % 2 else 1)
    period = sum(pattern)
    shift = offset % period if period > 0 else 0.0
    if not shift:
        return pattern, True
    ends = list(itertools.accumulate(pattern))
    index = next((number for number, end in enumerate(ends) if shift < end), len(pattern) - 1)
    length = pattern[index]
    into = shift - (ends[index] - length)
    rest, done = pattern[index + 1:], pattern[:index]
    if index % 2 == 0:
        turned = [length - into, *rest, *done, into]
        return turned + ([0] if len(turned) % 2 else []), True
    turned = [0, length - into, *rest, *done, into]
    return turned + ([0] if len(turned) % 2 else []), cap == "butt"


def read_line_style(path: Element, line: Any, width: float) -> None:
    """Copy an ``<a:ln>``'s dashes, cap and join onto *path* (the inverse of :func:`line_style`).

    Parameters
    ----------
    path : Element
        The stroked element.
    line : lxml element
        The ``<a:ln>``.
    width : float
        The stroke width in user units.

    Examples
    --------
    >>> from lxml import etree
    >>> import svgwriter as svg
    >>> from svgwriter.formats.export._office._drawingml import line_style, read_line_style
    >>> line = etree.Element("{http://schemas.openxmlformats.org/drawingml/2006/main}ln")
    >>> line_style(line, 2.0, (4.0, 2.0), "round", "round", 4.0)
    >>> path = svg.path("M0 0 L10 0")
    >>> read_line_style(path, line, 2.0)
    >>> path.get("stroke-dasharray"), path.get("stroke-linecap"), path.get("stroke-linejoin")
    ('4 2', 'round', 'round')
    """
    caps = {value: key for key, value in CAPS.items()}
    if line.get("cap") in caps and line.get("cap") != "flat":
        path.set("stroke-linecap", caps[line.get("cap")])
    custom = line.find(_a("custDash"))
    if custom is not None:
        lengths = [int(segment.get(name, 0)) / ALPHA_SCALE * width for segment in custom.iter(_a("ds"))
                   for name in ("d", "sp")]
        if lengths:
            path.set("stroke-dasharray", " ".join(f"{round(value, 3):g}" for value in lengths))
    for name, tag in JOINS.items():
        if tag != "miter" and line.find(_a(tag)) is not None:
            path.set("stroke-linejoin", name)


def read_gradient(fill: Any, left: float, top: float, width: float, height: float) -> Element | None:
    """A ``userSpaceOnUse`` gradient for an ``<a:gradFill>`` over the shape box, or None.

    Parameters
    ----------
    fill : lxml element
        The ``<a:gradFill>``.
    left, top, width, height : float
        The shape's box in user units.

    Returns
    -------
    Element or None
        A linear gradient for ``<a:lin>`` (and for fills without a shade
        shape), a radial one for ``<a:path>``; None without explicit RGB stops.

    Examples
    --------
    >>> from lxml import etree
    >>> from svgwriter.formats.export._office._drawingml import read_gradient
    >>> xml = ('<a:gradFill xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:gsLst>'
    ...        '<a:gs pos="0"><a:srgbClr val="FF0000"/></a:gs><a:gs pos="100000"><a:srgbClr val="0000FF"/></a:gs>'
    ...        '</a:gsLst><a:lin ang="0" scaled="0"/></a:gradFill>')
    >>> gradient = read_gradient(etree.fromstring(xml), 0, 0, 100, 50)
    >>> gradient.tag, gradient.get("x1"), gradient.get("x2")
    ('linearGradient', 0.0, 100.0)
    """
    from ....model.color.color import Color
    from ....model.elements.paint import LinearGradient, RadialGradient, Stop

    stops = []
    for entry in fill.iter(_a("gs")):
        rgb = entry.find(_a("srgbClr"))
        if rgb is None:
            return None
        alpha = rgb.find(_a("alpha"))
        color = Color.from_string("#" + rgb.get("val"))
        stops.append(Stop(int(entry.get("pos", 0)) / ALPHA_SCALE, color,
                          stop_opacity=int(alpha.get("val")) / ALPHA_SCALE if alpha is not None else None))
    if not stops:
        return None
    center_x, center_y = left + width / 2, top + height / 2
    shade = fill.find(_a("path"))
    if shade is not None:
        rect = shade.find(_a("fillToRect"))
        fx = left + int(rect.get("l", ALPHA_SCALE // 2)) / ALPHA_SCALE * width if rect is not None else center_x
        fy = top + int(rect.get("t", ALPHA_SCALE // 2)) / ALPHA_SCALE * height if rect is not None else center_y
        reach = max(math.hypot(x - fx, y - fy) for x in (left, left + width) for y in (top, top + height))
        return RadialGradient(*stops, cx=fx, cy=fy, r=reach, gradient_units="userSpaceOnUse")
    linear = fill.find(_a("lin"))
    turn = math.radians(int(linear.get("ang", 0)) / ANGLE_UNIT) if linear is not None else 0.0
    ux, uy = math.cos(turn), math.sin(turn)
    half = (abs(width * ux) + abs(height * uy)) / 2
    return LinearGradient(*stops, x1=center_x - ux * half, y1=center_y - uy * half, x2=center_x + ux * half,
                          y2=center_y + uy * half, gradient_units="userSpaceOnUse")
