"""
PDF and PostScript shadings read as SVG gradients, and PDF patterns as ``<pattern>`` paint servers.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ....model.transform.matrix import Matrix
from ._constants import (
    AXIAL,
    EXPONENTIAL,
    FADE_DIGITS,
    FADE_TOLERANCE,
    GRADIENT_GEOMETRY,
    IDENTITY_MATRIX,
    MASK_LUMA,
    RADIAL,
    SHADING,
    STITCHING,
    TILING,
)
from ._pdf_spaces import Space, color_space

if TYPE_CHECKING:
    from ....model.elements.core import Element
    from ._pdf_painter import _Painter

__all__ = ["fill_with_pattern", "gradient", "paint_shading", "pattern_paint"]


def _stops(objects: dict[Any, Any], function: Any, space: Space | None, low: float = 0.0,
           high: float = 1.0) -> list[tuple[float, Any]] | None:
    """Gradient stops ``(offset, paint)`` for an exponential or stitching function, offsets mapped to 0..1."""
    from ._pdf_objects import _resolve
    from ._pdf_painter import _color

    function = _resolve(objects, function)
    if isinstance(function, list):
        parts = [_stops(objects, f, space, low, high) for f in function]
        return parts[0] if parts and all(parts) else None
    info = function.info if hasattr(function, "info") else function
    if not isinstance(info, dict):
        return None
    kind = int(info.get("FunctionType", -1))
    if kind == EXPONENTIAL:
        start = _color(_resolve(objects, info.get("C0")) or [0.0], space)
        end = _color(_resolve(objects, info.get("C1")) or [1.0], space)
        return [(low, start), (high, end)]
    if kind == STITCHING:
        domain = [float(v) for v in _resolve(objects, info.get("Domain")) or [0, 1]]
        bounds = [float(v) for v in _resolve(objects, info.get("Bounds")) or []]
        edges = [domain[0], *bounds, domain[1]]
        span = (domain[1] - domain[0]) or 1.0
        stops: list[tuple[float, Any]] = []
        for part, (a, b) in zip(_resolve(objects, info.get("Functions")) or [], zip(edges, edges[1:], strict=False),
                                strict=False):
            piece = _stops(objects, part, space, low + (a - domain[0]) / span * (high - low),
                           low + (b - domain[0]) / span * (high - low))
            if piece is None:
                return None
            stops += piece if not stops else piece[1:] if stops[-1] == piece[0] else piece
        return stops or None
    return None


def gradient(objects: dict[Any, Any], shading: Any, matrix: Matrix) -> Element | None:
    """An axial or radial shading as a ``userSpaceOnUse`` gradient carrying *matrix*, or None if unsupported."""
    from ....model.color.color import Color
    from ....model.elements.paint import LinearGradient, RadialGradient, Stop
    from ._pdf_objects import _resolve

    info = shading.info if hasattr(shading, "info") else shading
    if not isinstance(info, dict):
        return None
    kind = int(info.get("ShadingType", 0))
    coords = [float(v) for v in _resolve(objects, info.get("Coords")) or []]
    stops = _stops(objects, info.get("Function"), color_space(objects, {}, info.get("ColorSpace")))
    if stops is None or kind not in (AXIAL, RADIAL) or len(coords) < (4 if kind == AXIAL else 6):
        return None
    children = [Stop(offset, paint if isinstance(paint, Color) else Color(*paint)) for offset, paint in stops]
    if kind == AXIAL:
        made: Element = LinearGradient(*children, x1=coords[0], y1=coords[1], x2=coords[2], y2=coords[3],
                                       gradient_units="userSpaceOnUse")
    else:
        made = RadialGradient(*children, fx=coords[0], fy=coords[1], cx=coords[3], cy=coords[4], r=coords[5],
                              gradient_units="userSpaceOnUse")
    made.matrix = matrix  # type: ignore[attr-defined]
    return made


def paint_shading(painter: _Painter, operands: list[Any], resources: dict[str, Any]) -> None:
    """``sh``: fill the clip (or the whole page) with the named shading."""
    from ._reading import Shape, _path

    shading = painter.resource(resources, "Shading", operands[-1])
    paint = gradient(painter.objects, shading, painter.state.ctm) if shading is not None else None
    region = painter.state.clip or painter.page
    if paint is None or not region:
        return
    area = _path(Shape(region))
    area.set("fill", paint)
    area.set("stroke", "none")
    painter.shapes.append(area)


def pattern_paint(painter: _Painter, pattern: Any) -> Element | None:
    """A PDF pattern (shading or tiling) as an SVG paint server in page coordinates."""
    from ._pdf_objects import _resolve

    info = pattern.info if hasattr(pattern, "info") else pattern
    if not isinstance(info, dict):
        return None
    matrix = painter.base @ Matrix(*map(float, _resolve(painter.objects, info.get("Matrix")) or IDENTITY_MATRIX))
    kind = int(info.get("PatternType", 0))
    if kind == SHADING:
        return gradient(painter.objects, _resolve(painter.objects, info.get("Shading")), matrix)
    if kind == TILING and hasattr(pattern, "raw"):
        return _tiling(painter, pattern, matrix)
    return None


def _tiling(painter: _Painter, pattern: Any, matrix: Matrix) -> Element | None:
    """A tiling pattern's cell drawn by a nested painter into a ``<pattern>``."""
    from ....model.elements.paint import Pattern
    from ._pdf_objects import _decode, _resolve
    from ._pdf_painter import _Painter
    from ._reading import to_elements

    info = pattern.info
    box = [float(v) for v in _resolve(painter.objects, info.get("BBox")) or [0, 0, 1, 1]]
    step_x = float(info.get("XStep", box[2] - box[0])) or 1.0
    step_y = float(info.get("YStep", box[3] - box[1])) or 1.0
    inner = _Painter(painter.objects, Matrix())
    resources = _resolve(painter.objects, info.get("Resources"))
    inner.run(_decode(pattern), resources if isinstance(resources, dict) else {})
    cell = Pattern(x=box[0], y=box[1], width=abs(step_x), height=abs(step_y), pattern_units="userSpaceOnUse")
    for element in to_elements(inner.shapes):
        cell.add(element)
    if not len(cell):
        return None
    faded = _faded_gradient(cell)
    if faded is not None:
        faded.matrix = matrix @ faded.matrix
        return faded
    cell.matrix = matrix
    return cell


def _faded_gradient(cell: Element) -> Element | None:
    """The gradient of a cell that only paints a gradient under a luminosity mask of the same gradient geometry.

    This is how translucent gradient stops are written to PDF; the mask's grey levels become the stop
    opacities again. None when the cell is anything else.
    """
    from ....model.color.color import Color

    group = cell[0] if len(cell) == 1 else None
    mask = getattr(group.get("mask"), "element", group.get("mask")) if group is not None else None
    if group is None or mask is None or len(group) != 1 or len(mask) != 1:
        return None
    painted, shade = group[0], mask[0]
    paint, gray = painted.get("fill"), shade.get("fill")
    paint, gray = getattr(paint, "element", paint), getattr(gray, "element", gray)
    if (getattr(paint, "tag", None) not in ("linearGradient", "radialGradient") or getattr(gray, "tag", None) != paint.tag
            or str(painted.get("d")) != str(shade.get("d")) or len(paint) != len(gray)
            or any(paint.get(name) != gray.get(name) for name in GRADIENT_GEOMETRY)
            or paint.matrix != gray.matrix):
        return None
    for stop, level in zip(paint, gray, strict=True):
        if stop.get("offset") != level.get("offset"):
            return None
        tone = level.get("stop-color")
        tone = tone if isinstance(tone, Color) else Color.from_string(str(tone))
        opacity = float(tone.r * MASK_LUMA[0] + tone.g * MASK_LUMA[1] + tone.b * MASK_LUMA[2])
        if opacity < 1 - FADE_TOLERANCE:
            stop.set("stop-opacity", round(opacity, FADE_DIGITS))
    return paint


def fill_with_pattern(painter: _Painter, ops: list[Any], evenodd: bool, stroke: bool) -> bool:
    """Paint *ops* with the current fill pattern; True when the pattern could be used."""
    from ._reading import Shape, _path, _svg_paint

    paint = pattern_paint(painter, painter.state.fill_pattern)
    if paint is None:
        return False
    state = painter.state
    shape = _path(Shape(ops, evenodd=evenodd, clip=state.clip,
                        stroke=state.stroke if stroke else None, stroke_width=state.line_width))
    shape.set("fill", paint)
    if stroke:
        shape.set("stroke", _svg_paint(state.stroke))
    if state.fill_alpha * state.group_alpha < 1:
        shape.set("fill-opacity", state.fill_alpha * state.group_alpha)
    if state.clip:
        shape.clip(_path(Shape(state.clip)))
    painter.shapes.append(shape)
    return True
