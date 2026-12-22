"""
Color glyphs from colored drawings: layers with solid or gradient paints, written as COLR and CPAL tables.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, SupportsFloat, cast

from ...model.elements import Element, GraphicsContainer, PathOperand
from ...model.pathdata import PathData
from ...model.transform import Matrix
from ...model.units.lengths import Length
from ._constants import (
    COLOR_GRADIENT_SCALE,
    COLR_LAYER_NAME,
    PAINT_COLR_LAYERS,
    PAINT_GLYPH,
    PAINT_LINEAR,
    PAINT_RADIAL,
    PAINT_SOLID,
    PAINT_TRANSFORM,
)

if TYPE_CHECKING:
    from ._compile import GlyphRecord

__all__ = ["ColorLayer", "color_tables", "drawing_layers"]

RGBA = tuple[float, float, float, float]


@dataclass(frozen=True)
class ColorLayer:
    """One layer of a color glyph: an outline and its paint.

    Attributes
    ----------
    outline : PathData
        The painted area (in drawing units, then in font units with y up once placed).
    kind : {"solid", "linear", "radial"}
        The paint.
    color : tuple of float
        RGBA in ``0..1`` of a solid paint.
    stops : tuple of (float, tuple of float)
        Gradient stops: offset and RGBA.
    coords : tuple of float
        ``(x1, y1, x2, y2)`` of a linear gradient, ``(fx, fy, cx, cy, r)`` of a radial one, in gradient space.
    matrix : Matrix
        Gradient space to the outline's space.
    spread : str
        ``"pad"``, ``"repeat"`` or ``"reflect"``.

    Examples
    --------
    >>> from svgwriter.library.fonts._color import ColorLayer
    >>> ColorLayer(PathData("M0 0H1V1Z"), "solid", (1.0, 0.0, 0.0, 1.0)).kind
    'solid'
    """

    outline: PathData
    kind: str
    color: RGBA = (0.0, 0.0, 0.0, 1.0)
    stops: tuple[tuple[float, RGBA], ...] = ()
    coords: tuple[float, ...] = ()
    matrix: Matrix = field(default_factory=Matrix)
    spread: str = "pad"

    def placed(self, place: Matrix) -> ColorLayer:
        """The layer moved by *place* (drawing units to font units).

        Parameters
        ----------
        place : Matrix
            The placement.

        Returns
        -------
        ColorLayer
            The moved layer.

        Examples
        --------
        >>> from svgwriter import Matrix
        >>> from svgwriter.library.fonts._color import ColorLayer
        >>> layer = ColorLayer(PathData("M0 0H1V1Z"), "solid").placed(Matrix.scale(10))
        >>> layer.outline.bbox.width
        10.0
        """
        return ColorLayer(self.outline @ place, self.kind, self.color, self.stops, self.coords, place @ self.matrix,
                          self.spread)


def _rgba(color: Any, alpha: float) -> RGBA:
    return (float(color.r), float(color.g), float(color.b), float(color.alpha) * alpha)


def _number(value: object) -> float:
    return float(cast("SupportsFloat | str", value))


def _opacity(element: Element, name: str) -> float:
    value = 1.0
    node: Element | None = element
    while node is not None:
        value *= _number(node.get("opacity", 1.0))
        node = node.parent
    return value * _number(element.computed(f"{name}-opacity") or 1.0)


def _layers(element: Element, matrix: Matrix) -> list[ColorLayer]:
    from ..._internal._flat._paints import _paint, _shading
    from ..._internal._tree import resolve
    from ...ops import stroked

    if isinstance(element, GraphicsContainer):
        inner = matrix @ element.matrix
        return [layer for child in element if isinstance(child, Element) for layer in _layers(child, inner)]
    if not isinstance(element, PathOperand):
        return []
    layers = []
    outline = element.outline().transformed(matrix)
    for name in ("fill", "stroke"):
        color = _paint(element, name, "black" if name == "fill" else "none", [])
        if color is None:
            continue
        area = outline
        if name == "stroke":
            width = Length.from_string(element.computed("stroke-width") or 1).to_user_units()
            cap = str(element.computed("stroke-linecap") or "butt")
            join = str(element.computed("stroke-linejoin") or "miter")
            area = stroked(outline, width, cap=cap if cap in ("butt", "round", "square") else "butt",
                           join=join if join in ("miter", "round", "bevel") else "miter")
        alpha = _opacity(element, name)
        shading = _shading(element, matrix @ element.matrix, [], name)
        if shading is None:
            layers.append(ColorLayer(area, "solid", _rgba(color, alpha)))
            continue
        server = resolve(element, element.computed(name))
        spread = str(server.get("spreadMethod", "pad")) if server is not None else "pad"
        opacities = shading.opacities or (1.0,) * len(shading.stops)
        stops = tuple((offset, _rgba(stop, alpha * opacity))
                      for (offset, stop), opacity in zip(shading.stops, opacities, strict=False))
        if shading.kind == "axial":
            layers.append(ColorLayer(area, "linear", stops=stops, coords=shading.coords, matrix=shading.matrix,
                                     spread=spread))
        else:
            fx, fy, _, cx, cy, r = shading.coords
            layers.append(ColorLayer(area, "radial", stops=stops, coords=(fx, fy, cx, cy, r), matrix=shading.matrix,
                                     spread=spread))
    return layers


def drawing_layers(shape: Element, color: bool | None) -> list[ColorLayer]:
    """The colored layers of a drawing, or an empty list when it makes a plain (one-color) glyph.

    Parameters
    ----------
    shape : Element
        The drawing.
    color : bool or None
        True always makes layers, False never; None makes them when the drawing uses a gradient or more
        than one color.

    Returns
    -------
    list of ColorLayer
        Layers in paint order, in drawing units.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.library.fonts._color import drawing_layers
    >>> two = svg.group(svg.rect(0, 0, 4, 4, fill="red"), svg.circle(2, 2, 1, fill="blue"))
    >>> [layer.kind for layer in drawing_layers(two, None)], drawing_layers(svg.rect(0, 0, 4, 4), None)
    (['solid', 'solid'], [])
    """
    if color is False:
        return []
    layers = [layer for layer in _layers(shape, Matrix()) if len(layer.outline)]
    paints = {(layer.kind, layer.color, layer.stops) for layer in layers}
    if color is None and len(paints) < 2 and all(layer.kind == "solid" for layer in layers):
        return []
    return layers


def _similarity(matrix: Matrix) -> float | None:
    """The scale of a matrix that maps circles to circles, else None."""
    first, second = math.hypot(matrix.a, matrix.b), math.hypot(matrix.c, matrix.d)
    if math.isclose(first, second, rel_tol=1e-9) and abs(matrix.a * matrix.c + matrix.b * matrix.d) <= 1e-9 * first ** 2:
        return first
    return None


def _color_line(layer: ColorLayer, palette: dict[RGBA, int]) -> dict[str, Any]:
    stops = [{"StopOffset": offset, "PaletteIndex": _index(palette, (*rgba[:3], 1.0)), "Alpha": rgba[3]}
             for offset, rgba in layer.stops]
    return {"Extend": layer.spread, "ColorStop": stops}


def _index(palette: dict[RGBA, int], rgba: RGBA) -> int:
    rounded = tuple(round(channel, 4) for channel in rgba)
    return palette.setdefault(rounded, len(palette))  # type: ignore[arg-type]


def _paint(layer: ColorLayer, palette: dict[RGBA, int]) -> dict[str, Any]:
    """A layer's paint as a fontTools ``colorLib`` dictionary, geometry in font units."""
    if layer.kind == "solid":
        return {"Format": PAINT_SOLID, "PaletteIndex": _index(palette, (*layer.color[:3], 1.0)), "Alpha": layer.color[3]}
    matrix = layer.matrix
    if layer.kind == "linear":
        x1, y1, x2, y2 = layer.coords
        ends = [matrix.map(x, y) for x, y in ((x1, y1), (x2, y2), (x1 - (y2 - y1), y1 + (x2 - x1)))]
        return {"Format": PAINT_LINEAR, "ColorLine": _color_line(layer, palette),
                **{f"{axis}{index}": round(getattr(point, axis)) for index, point in enumerate(ends) for axis in "xy"}}
    fx, fy, cx, cy, r = layer.coords
    scale = _similarity(matrix)
    if scale is not None:
        focus, center = matrix.map(fx, fy), matrix.map(cx, cy)
        return {"Format": PAINT_RADIAL, "ColorLine": _color_line(layer, palette), "x0": round(focus.x),
                "y0": round(focus.y), "r0": 0, "x1": round(center.x), "y1": round(center.y), "r1": round(r * scale)}
    k = COLOR_GRADIENT_SCALE
    inner = {"Format": PAINT_RADIAL, "ColorLine": _color_line(layer, palette), "x0": round(fx * k), "y0": round(fy * k),
             "r0": 0, "x1": round(cx * k), "y1": round(cy * k), "r1": round(r * k)}
    placed = matrix @ Matrix.scale(1 / k)
    return {"Format": PAINT_TRANSFORM, "Paint": inner,
            "Transform": (placed.a, placed.b, placed.c, placed.d, placed.e, placed.f)}


def color_tables(records: list[GlyphRecord]) -> tuple[list[GlyphRecord], dict[str, Any], list[RGBA], bool]:
    """Layer glyphs, COLR paints and the CPAL palette for the records that have color layers.

    COLRv0 (one palette color per layer) is enough when every layer is solid; any gradient needs COLRv1.

    Parameters
    ----------
    records : list of GlyphRecord
        Every glyph; those with ``layers`` become color glyphs.

    Returns
    -------
    (list of GlyphRecord, dict, list of tuple, bool)
        The layer glyphs to add, the ``colorGlyphs`` mapping for ``setupCOLR``, the palette, and whether
        COLRv1 is needed.

    Examples
    --------
    >>> from svgwriter.library.fonts._color import ColorLayer, color_tables
    >>> from svgwriter.library.fonts._compile import GlyphRecord
    >>> square = ColorLayer(PathData("M0 0H10V10H0Z"), "solid", (1.0, 0.0, 0.0, 1.0))
    >>> extra, glyphs, palette, v1 = color_tables([GlyphRecord("a", 97, PathData(), 10, (square,))])
    >>> [record.name for record in extra], glyphs["a"], palette, v1
    (['a.layer0'], [('a.layer0', 0)], [(1.0, 0.0, 0.0, 1.0)], False)
    """
    from ._compile import GlyphRecord

    v1 = any(layer.kind != "solid" for record in records for layer in record.layers)
    palette: dict[RGBA, int] = {}
    extra: list[GlyphRecord] = []
    glyphs: dict[str, Any] = {}
    for record in records:
        if not record.layers:
            continue
        names = []
        for index, layer in enumerate(record.layers):
            names.append(COLR_LAYER_NAME.format(record.name, index))
            extra.append(GlyphRecord(names[-1], None, layer.outline, record.advance))
        if v1:
            glyphs[record.name] = {"Format": PAINT_COLR_LAYERS, "Layers": [
                {"Format": PAINT_GLYPH, "Glyph": name, "Paint": _paint(layer, palette)}
                for name, layer in zip(names, record.layers, strict=True)]}
        else:
            glyphs[record.name] = [(name, _index(palette, layer.color))
                                   for name, layer in zip(names, record.layers, strict=True)]
    return extra, glyphs, [color for color, _ in sorted(palette.items(), key=lambda entry: entry[1])], v1
