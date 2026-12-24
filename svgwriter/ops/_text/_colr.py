"""
COLR color glyphs as shapes: COLRv0 layers and COLRv1 paint graphs become paths filled with colors and gradients.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ..._internal._backend import lazy_backend
from ..._internal._boxes import measured_box
from ..._internal._typography._color_constants import (
    FOREGROUND_INDEX,
    FULL_TURN,
    SPREADS,
    SWEEP_WEDGES_PER_TURN,
)
from ..._internal._typography._color_tables import ColorTables
from ..._internal._typography._outlines import glyph_outline
from .._skia import from_skia, to_skia

if TYPE_CHECKING:
    import skia as sk

    from ...model.elements import Element
    from ...model.pathdata import PathData
    from ...model.transform.matrix import Matrix
else:
    sk = lazy_backend(globals(), "drawing color glyphs")

__all__ = ["ColorShapes", "boolean", "colr_shapes"]


@dataclass
class ColorShapes:
    """The shapes of a color glyph and the regions they fill.

    Attributes
    ----------
    elements : list of Element
        Paths (and groups of sweep wedges) in paint order, in the glyph's frame: origin on the
        baseline, y down, user units at the font's size.
    regions : list of PathData
        The outline of each painted area, for the glyph's silhouette.

    Examples
    --------
    >>> from svgwriter.ops._text._colr import ColorShapes
    >>> ColorShapes().elements
    []
    """

    elements: list[Element] = field(default_factory=list)
    regions: list[PathData] = field(default_factory=list)

    def __add__(self, other: ColorShapes) -> ColorShapes:
        return ColorShapes(self.elements + other.elements, self.regions + other.regions)


def boolean(first: PathData, second: PathData, operation: str) -> PathData:
    """Two outlines combined by a skia path operation (``"kIntersect"``, ``"kUnion"``, ``"kDifference"``).

    Unlike :func:`svgwriter.ops.combine`, an empty result is not reported: a layer cut away is normal.

    Parameters
    ----------
    first, second : PathData
        The outlines.
    operation : str
        The skia ``PathOp`` name without its ``_PathOp`` suffix.

    Returns
    -------
    PathData
        The combined outline.

    Examples
    --------
    >>> from svgwriter import PathData
    >>> from svgwriter.ops._text._colr import boolean
    >>> len(boolean(PathData("M0 0H1V1Z"), PathData("M5 5H6V6Z"), "kIntersect"))
    0
    """
    from ...model.pathdata import PathData

    result = sk.Op(to_skia(first), to_skia(second), getattr(sk.PathOp, f"{operation}_PathOp"))
    return PathData() if result is None else from_skia(result)


def _union(regions: list[PathData]) -> PathData:
    from ...model.pathdata import PathData

    merged = PathData()
    for region in regions:
        merged = boolean(merged, region, "kUnion") if len(merged) else region
    return merged


def _hex(red: float, green: float, blue: float) -> str:
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in (red, green, blue))


class _Painter:
    """Walks one glyph's COLR paint graph; font space is y up in font units, the glyph frame y down."""

    def __init__(self, font: Any, tables: ColorTables, glyph: int, foreground: str) -> None:
        from ...model.transform.matrix import Matrix

        self.font, self.tables, self.glyph, self.foreground = font, tables, glyph, foreground
        scale = font.getSize() / tables.units
        self.frame = Matrix(scale, 0, 0, -scale, 0, 0)

    def color(self, index: int, alpha: float) -> tuple[str, float]:
        """A palette entry as a paint and an opacity."""
        if index == FOREGROUND_INDEX or index >= len(self.tables.palette):
            return self.foreground, alpha
        red, green, blue, opacity = self.tables.palette[index]
        return _hex(red, green, blue), opacity * alpha

    def outline(self, glyph: int, space: Matrix) -> PathData:
        """A glyph's outline mapped by a font-space transform, in the glyph frame."""
        from ...model.pathdata import PathData

        found = glyph_outline(self.font, glyph)
        if found is None:
            return PathData()
        return found.transformed(self.frame @ space @ self.frame.inverse())

    def area(self) -> PathData:
        """The region a fill paint covers when no glyph clips it: the clip box, else the glyph's bounds."""
        from ...model.pathdata import PathData

        box = self.tables.clips.get(self.glyph)
        if box is not None:
            left, bottom, right, top = box
            return PathData(f"M{left} {bottom}H{right}V{top}H{left}Z").transformed(self.frame)
        bounds = self.font.getBounds([self.glyph])[0]
        return PathData(f"M{bounds.left()} {bounds.top()}H{bounds.right()}V{bounds.bottom()}H{bounds.left()}Z")

    def paint(self, paint: Any, space: Matrix, clip: PathData | None) -> ColorShapes:
        """The shapes *paint* draws under the font-space transform *space*, cut to *clip*."""
        from fontTools.ttLib.tables.otTables import PaintFormat

        from ...model.transform.matrix import Matrix

        kind = PaintFormat(paint.Format)
        if kind.is_variable():
            paint = copy.copy(paint)
            paint.Format = kind - 1
            kind = PaintFormat(paint.Format)
        name = kind.name
        if name == "PaintColrLayers":
            shapes = ColorShapes()
            for layer in paint.getChildren(self.tables.colr.table):
                shapes = shapes + self.paint(layer, space, clip)
            return shapes
        if name == "PaintGlyph":
            outline = self.outline(self.tables.glyph_id(paint.Glyph), space)
            return self.paint(paint.Paint, space, outline if clip is None else boolean(clip, outline, "kIntersect"))
        if name == "PaintColrGlyph":
            inner = self.tables.v1.get(self.tables.glyph_id(paint.Glyph))
            return ColorShapes() if inner is None else self.paint(inner, space, clip)
        if name == "PaintComposite":
            return self.composite(paint, space, clip)
        if name in ("PaintSolid", "PaintLinearGradient", "PaintRadialGradient", "PaintSweepGradient"):
            region = self.area() if clip is None else clip
            return ColorShapes([self.fill(paint, name, space, region)], [region]) if len(region) else ColorShapes()
        transform = paint.getTransform()
        local = Matrix(transform.xx, transform.xy, transform.yx, transform.yy, transform.dx, transform.dy)
        return self.paint(paint.Paint, space @ local, clip)

    def composite(self, paint: Any, space: Matrix, clip: PathData | None) -> ColorShapes:
        """A ``PaintComposite`` drawn with outline operations (see :func:`colr_shapes` for the modes)."""
        mode = paint.CompositeMode.name
        source = self.paint(paint.SourcePaint, space, clip)
        backdrop = self.paint(paint.BackdropPaint, space, clip)
        if mode == "CLEAR":
            return ColorShapes()
        if mode == "SRC":
            return source
        if mode == "DEST":
            return backdrop
        if mode == "DEST_OVER":
            return source + backdrop
        cuts = {"SRC_IN": (source, backdrop, "kIntersect", None), "DEST_IN": (backdrop, source, "kIntersect", None),
                "SRC_OUT": (source, backdrop, "kDifference", None), "DEST_OUT": (backdrop, source, "kDifference", None),
                "SRC_ATOP": (source, backdrop, "kIntersect", backdrop),
                "DEST_ATOP": (backdrop, source, "kIntersect", source)}
        if mode in cuts:
            kept, other, operation, under = cuts[mode]
            cut = _cut(kept, _union(other.regions), operation)
            return cut if under is None else under + cut
        if mode == "XOR":
            return (_cut(source, _union(backdrop.regions), "kDifference")
                    + _cut(backdrop, _union(source.regions), "kDifference"))
        return backdrop + source

    def stops(self, line: Any) -> list[tuple[float, str, float]]:
        """A color line's stops as ``(offset, paint, opacity)``, by offset."""
        stops = sorted(line.ColorStop, key=lambda stop: stop.StopOffset)
        return [(stop.StopOffset, *self.color(stop.PaletteIndex, stop.Alpha)) for stop in stops]

    def fill(self, paint: Any, name: str, space: Matrix, region: PathData) -> Element:
        """A path of *region* filled with a solid or gradient paint."""
        from ...model.elements import Path

        if name == "PaintSolid":
            color, alpha = self.color(paint.PaletteIndex, paint.Alpha)
            return Path(region, fill=color, fill_opacity=None if alpha == 1 else round(alpha, 4))
        if name == "PaintSweepGradient":
            return self.sweep(paint, space, region)
        return Path(region, fill=self.gradient(paint, name, space))

    def gradient(self, paint: Any, name: str, space: Matrix) -> Element:
        """A linear or radial gradient in font space, placed by *space* and the glyph frame."""
        from ...model.elements import LinearGradient, RadialGradient, Stop

        stops = self.stops(paint.ColorLine)
        first, last = stops[0][0], stops[-1][0]
        span = last - first or 1.0
        offsets = [(offset - first) / span for offset, _, _ in stops]
        spread = SPREADS.get(int(paint.ColorLine.Extend), "pad")
        place = {"gradient_units": "userSpaceOnUse", "transform": self.frame @ space,
                 "spread_method": None if spread == "pad" else spread}
        if name == "PaintLinearGradient":
            (x0, y0), (x1, y1) = _linear_ends(paint)
            start = (x0 + first * (x1 - x0), y0 + first * (y1 - y0))
            end = (x0 + last * (x1 - x0), y0 + last * (y1 - y0))
            made = [Stop(round(at, 6), color, None if alpha == 1 else round(alpha, 4))
                    for at, (_, color, alpha) in zip(offsets, stops, strict=True)]
            return LinearGradient(*made, x1=start[0], y1=start[1], x2=end[0], y2=end[1], **place)
        circles = [((paint.x0 + t * (paint.x1 - paint.x0), paint.y0 + t * (paint.y1 - paint.y0)),
                    paint.r0 + t * (paint.r1 - paint.r0)) for t in (first, last)]
        focus, center, radius, mapped = _focal_form(circles, offsets)
        made = sorted((Stop(round(at, 6), color, None if alpha == 1 else round(alpha, 4))
                       for at, (_, color, alpha) in zip(mapped, stops, strict=True)), key=lambda stop: float(stop.offset))
        return RadialGradient(*made, cx=center[0], cy=center[1], r=radius, fx=focus[0], fy=focus[1], **place)

    def sweep(self, paint: Any, space: Matrix, region: PathData) -> Element:
        """A sweep gradient as wedges of solid color around its center, cut to *region*."""
        from ...model.elements import Group, Path
        from ...model.pathdata import PathData

        stops = self.stops(paint.ColorLine)
        spread = SPREADS.get(int(paint.ColorLine.Extend), "pad")
        place = self.frame @ space
        inverse = place.inverse()
        box = measured_box(region.bbox)
        corners = [] if box is None else [inverse.map(x, y) for x in (box.x, box.x + box.width)
                                          for y in (box.y, box.y + box.height)]
        reach = 2 * max((math.hypot(p.x - paint.centerX, p.y - paint.centerY) for p in corners), default=1.0) + 1
        start, end = paint.startAngle, paint.endAngle
        group = Group()
        step = FULL_TURN / SWEEP_WEDGES_PER_TURN
        for index in range(SWEEP_WEDGES_PER_TURN):
            low, high = start + index * step, start + (index + 1) * step + step / 4
            middle = start + (index + 0.5) * step
            t = (middle - start) / (end - start) if end != start else 0.0
            color, alpha = _sampled(stops, _spread_t(t, spread))
            points = [(paint.centerX, paint.centerY)] + [
                (paint.centerX + reach * math.cos(math.radians(a)), paint.centerY + reach * math.sin(math.radians(a)))
                for a in (low, high)]
            wedge = PathData("M" + " L".join(f"{x} {y}" for x, y in points) + "Z").transformed(place)
            piece = boolean(wedge, region, "kIntersect")
            if len(piece):
                group.add(Path(piece, fill=color, fill_opacity=None if alpha == 1 else round(alpha, 4)))
        return group


def _cut(shapes: ColorShapes, region: PathData, operation: str) -> ColorShapes:
    """Every path of *shapes* combined with *region*; empty paths are left out."""
    from ...model.elements import Group, Path

    elements: list[Element] = []
    for element in shapes.elements:
        if isinstance(element, Group):
            inner = _cut(ColorShapes(list(element), []), region, operation)
            if inner.elements:
                element.clear()
                element.add(*inner.elements)
                elements.append(element)
        elif isinstance(element, Path):
            data = boolean(element.d, region, operation)
            if len(data):
                element.d = data
                elements.append(element)
    return ColorShapes(elements, [boolean(part, region, operation) for part in shapes.regions])


def _linear_ends(paint: Any) -> tuple[tuple[float, float], tuple[float, float]]:
    """The start and end of a COLRv1 linear gradient: p1 projected onto the normal of p0-p2."""
    x0, y0 = paint.x0, paint.y0
    nx, ny = -(paint.y2 - y0), paint.x2 - x0
    length = nx * nx + ny * ny
    if not length:
        return (x0, y0), (paint.x1, paint.y1)
    along = ((paint.x1 - x0) * nx + (paint.y1 - y0) * ny) / length
    return (x0, y0), (x0 + along * nx, y0 + along * ny)


def _focal_form(circles: list[tuple[tuple[float, float], float]],
                offsets: list[float]) -> tuple[tuple[float, float], tuple[float, float], float, list[float]]:
    """A two-circle gradient as an SVG focal point, outer circle and remapped stop offsets.

    The circles grow linearly, so they meet in one point (the focal point); stops are measured from it to
    the larger circle. Circles of equal radius have no such point and keep the first center as focus.
    """
    ((x0, y0), r0), ((x1, y1), r1) = circles
    if r0 == r1:
        return (x0, y0), (x1, y1), r1, offsets
    zero = -r0 / (r1 - r0)
    outer = 1.0 if r1 > r0 else 0.0
    focus = (x0 + zero * (x1 - x0), y0 + zero * (y1 - y0))
    center, radius = ((x1, y1), r1) if outer else ((x0, y0), r0)
    return focus, center, radius, [(t - zero) / (outer - zero) for t in offsets]


def _spread_t(t: float, spread: str) -> float:
    if spread == "repeat":
        return t % 1.0
    if spread == "reflect":
        cycle = t % 2.0
        return 2.0 - cycle if cycle > 1 else cycle
    return min(max(t, 0.0), 1.0)


def _sampled(stops: list[tuple[float, str, float]], t: float) -> tuple[str, float]:
    """The color line's paint and opacity at *t*, interpolated between its stops."""
    from ...model.color.color import Color

    if t <= stops[0][0]:
        return stops[0][1], stops[0][2]
    for (low, color, alpha), (high, other, beta) in zip(stops, stops[1:], strict=False):
        if t <= high:
            share = (t - low) / (high - low) if high > low else 0.0
            if color.startswith("#") and other.startswith("#"):
                mixed = Color.from_string(color).mix(other, share)
                return mixed.hex, alpha + share * (beta - alpha)
            return (color if share < 0.5 else other), alpha + share * (beta - alpha)
    return stops[-1][1], stops[-1][2]


def colr_shapes(font: Any, tables: ColorTables, glyph: int, foreground: str) -> ColorShapes:
    """The shapes of one COLR glyph (version 1 paint graph, else version 0 layers).

    Parameters
    ----------
    font : skia.Font
        The face at the drawing's size.
    tables : ColorTables
        The face's color tables.
    glyph : int
        The base glyph id.
    foreground : str
        The paint of palette index 0xFFFF (the text color), such as ``"currentColor"``.

    Returns
    -------
    ColorShapes
        Paths in paint order, origin on the baseline, with the regions they fill.

    Notes
    -----
    Solid layers become paths with their palette color (CPAL palette 0) and opacity. Linear and radial
    gradients become ``<linearGradient>``/``<radialGradient>`` in font units, placed by their
    ``gradientTransform``; a two-circle radial gradient is written with its focal point, which is exact
    while the start circle lies inside the end circle. Sweep gradients have no SVG counterpart: they become
    wedges of solid color (90 per turn) cut to the glyph. Transforms (translate, scale, rotate, skew, affine,
    around a center) and nested glyphs are applied exactly. Composite modes are drawn with outline
    operations: ``SRC_IN``/``DEST_IN``/``SRC_OUT``/``DEST_OUT``/``SRC_ATOP``/``DEST_ATOP``/``XOR`` cut one
    side to the other's outline, the separable blend modes (multiply, screen, ...) draw the source over the
    backdrop. Variable paints use their default values; variable outlines follow the face's position.

    Examples
    --------
    >>> from svgwriter._internal._typography._color_tables import color_tables
    >>> from svgwriter.ops._text._colr import colr_shapes
    >>> from svgwriter._internal._typography._fonts import font_for
    >>> font = font_for("a", "DejaVu Sans", 16)
    >>> colr_shapes(font, color_tables(font.getTypeface()), 1, "black").elements
    []
    """
    from ...model.elements import Path
    from ...model.transform.matrix import Matrix

    painter = _Painter(font, tables, glyph, foreground)
    if glyph in tables.v1:
        return painter.paint(tables.v1[glyph], Matrix(), None)
    shapes = ColorShapes()
    for layer, index in tables.v0.get(glyph, []):
        outline = glyph_outline(font, layer)
        if outline is None or not len(outline):
            continue
        color, alpha = painter.color(index, 1.0)
        shapes.elements.append(Path(outline, fill=color, fill_opacity=None if alpha == 1 else round(alpha, 4)))
        shapes.regions.append(outline)
    return shapes
