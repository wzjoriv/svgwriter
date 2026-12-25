"""
Filter primitives as skia image filters, and masks, for content drawn outside skia's SVG pass.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ..._internal._backend import lazy_backend
from ..._internal._constants import OBJECT_BOUNDING_BOX, USER_SPACE
from ..._internal._numbers import clamp01, number_values
from ...model.transform.matrix import Matrix
from .._constants import (
    BLEND,
    CHANNEL_MAX,
    COMPOSITE,
    CONVOLVE_ORDER,
    COVERAGE_WHITE,
    EDGE_MODES,
    LUMINANCE_TO_ALPHA,
    MASK_CANVAS,
)

if TYPE_CHECKING:
    import skia
    import skia as sk

    from ...model.elements.core import Element
    from ...model.pathdata.data import BBox
else:
    sk = lazy_backend(globals(), "rendering filters")

__all__ = ["deviations", "paint_mask", "primitive_filter"]


def _saturate(s: float) -> list[float]:
    r, g, b = LUMINANCE_TO_ALPHA
    return [r + (1 - r) * s, g - g * s, b - b * s, 0, 0,
            r - r * s, g + (1 - g) * s, b - b * s, 0, 0,
            r - r * s, g - g * s, b + (1 - b) * s, 0, 0,
            0, 0, 0, 1, 0]


def _hue_rotate(degrees: float) -> list[float]:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [0.213 + c * 0.787 - s * 0.213, 0.715 - c * 0.715 - s * 0.715, 0.072 - c * 0.072 + s * 0.928, 0, 0,
            0.213 - c * 0.213 + s * 0.143, 0.715 + c * 0.285 + s * 0.140, 0.072 - c * 0.072 - s * 0.283, 0, 0,
            0.213 - c * 0.213 - s * 0.787, 0.715 - c * 0.715 + s * 0.715, 0.072 + c * 0.928 + s * 0.072, 0, 0,
            0, 0, 0, 1, 0]


def _color_matrix(primitive: Element) -> list[float] | None:
    kind, values = str(primitive.get("type", "matrix")), number_values(primitive.get("values"))
    if kind == "saturate":
        return _saturate(values[0] if values else 1.0)
    if kind == "hueRotate":
        return _hue_rotate(values[0] if values else 0.0)
    if kind == "luminanceToAlpha":
        return [0.0] * 15 + [*LUMINANCE_TO_ALPHA, 0.0, 0.0]
    return values if len(values) == 20 else None


def _linear_transfer(primitive: Element) -> list[float] | None:
    """``feComponentTransfer`` with only linear or identity functions as a color matrix."""
    rows = {"feFuncR": 0, "feFuncG": 1, "feFuncB": 2, "feFuncA": 3}
    matrix = [1.0 if i in (0, 6, 12, 18) else 0.0 for i in range(20)]
    for func in primitive:
        row = rows.get(func.tag)
        kind = str(func.get("type", "identity"))
        if row is None or kind == "identity":
            continue
        if kind != "linear":
            return None
        matrix[row * 5 + row] = float(func.get("slope", 1))
        matrix[row * 5 + 4] = float(func.get("intercept", 0))
    return matrix


def _table_transfer(primitive: Element) -> Any:
    """``feComponentTransfer`` with table, discrete or gamma functions as a 256-entry lookup per channel."""
    from ...model.elements.filters.transfer import FeFunc

    tables: dict[str, list[int] | None] = dict.fromkeys(("feFuncA", "feFuncR", "feFuncG", "feFuncB"))
    for func in primitive:
        if isinstance(func, FeFunc) and func.tag in tables:
            tables[func.tag] = [round(clamp01(func.evaluate(i / CHANNEL_MAX)) * CHANNEL_MAX)
                                for i in range(int(CHANNEL_MAX) + 1)]
    return sk.TableColorFilter.MakeARGB(*tables.values())


def _flood(primitive: Element) -> Any:
    from ...model.color.color import as_color

    color = as_color(primitive.get("flood-color", "black")).with_alpha(float(primitive.get("flood-opacity", 1)))
    red, green, blue, alpha = color.uint8
    return sk.ImageFilters.ColorFilter(sk.ColorFilters.Blend(sk.Color(red, green, blue, alpha),
                                                                 sk.BlendMode.kSrc), None)


def _convolve(primitive: Element, first: Any) -> Any:
    """``feConvolveMatrix``: the kernel turned 180 degrees (skia correlates), normalized.

    Without ``preserveAlpha`` the bias is scaled by the source alpha, so it lifts only
    what is painted; skia adds a bias uniformly, in 0..255, which serves ``preserveAlpha``.
    """
    order = [int(v) for v in number_values(primitive.get("order"))] or [CONVOLVE_ORDER]
    columns, rows = order[0], order[-1]
    kernel = number_values(primitive.get("kernelMatrix"))
    if len(kernel) != columns * rows:
        return first
    divisor = float(primitive.get("divisor", 0) or 0) or sum(kernel) or 1.0
    target = (int(primitive.get("targetX", columns // 2)), int(primitive.get("targetY", rows // 2)))
    mode = getattr(sk.TileMode, EDGE_MODES.get(str(primitive.get("edgeMode", "duplicate")), "kClamp"))
    keep_alpha = str(primitive.get("preserveAlpha", "false")).lower() == "true"  # True in memory, "true" when read
    bias = float(primitive.get("bias", 0))
    convolved = sk.ImageFilters.MatrixConvolution(
        sk.ISize(columns, rows), kernel[::-1], 1.0 / divisor, bias * CHANNEL_MAX if keep_alpha else 0.0,
        sk.IPoint(columns - 1 - target[0], rows - 1 - target[1]), mode, not keep_alpha, first)
    if keep_alpha or not bias:
        return convolved
    coverage = sk.ImageFilters.ColorFilter(sk.ColorFilters.Matrix(COVERAGE_WHITE), first)
    return sk.ImageFilters.Arithmetic(0.0, 1.0, bias, 0.0, True, coverage, convolved)


def deviations(primitive: Element, scale: tuple[float, float]) -> tuple[float, float]:
    """The ``stdDeviation`` of an ``feGaussianBlur`` along x and y in user units."""
    sx, *rest = number_values(primitive.get("stdDeviation", 0)) or [0.0]
    return sx * scale[0], (rest[0] if rest else sx) * scale[1]


def primitive_filter(primitive: Element, first: Any, second: Any, scale: tuple[float, float] = (1.0, 1.0)) -> Any:
    """One ``fe*`` element as a skia image filter reading *first* (and *second*).

    Parameters
    ----------
    primitive : Element
        The primitive.
    first, second : skia.ImageFilter or None
        Its ``in`` and ``in2`` inputs (None is the layer being filtered).
    scale : tuple of (float, float), optional
        User units per primitive unit along x and y: the bounding box size when
        ``primitiveUnits`` is ``objectBoundingBox``. Defaults to ``(1.0, 1.0)``.

    Returns
    -------
    skia.ImageFilter or tuple
        The filter, ``("merge", names)`` for ``feMerge``, or *first* for primitives it cannot build.
    """
    tag = primitive.tag
    if tag == "feGaussianBlur":
        return sk.ImageFilters.Blur(*deviations(primitive, scale), sk.TileMode.kDecal, first)
    if tag == "feOffset":
        return sk.ImageFilters.Offset(float(primitive.get("dx", 0)) * scale[0], float(primitive.get("dy", 0)) * scale[1],
                                        first)
    if tag == "feComponentTransfer":
        matrix = _linear_transfer(primitive)
        from ._transfer import transfer_filter

        made = sk.ColorFilters.Matrix(matrix) if matrix else transfer_filter(primitive) or _table_transfer(primitive)
        return sk.ImageFilters.ColorFilter(made, first)
    if tag == "feColorMatrix":
        matrix = _color_matrix(primitive)
        return sk.ImageFilters.ColorFilter(sk.ColorFilters.Matrix(matrix), first) if matrix else first
    if tag == "feFlood":
        return _flood(primitive)
    if tag == "feMorphology":
        rx, *rest = number_values(primitive.get("radius", 0)) or [0.0]
        make = sk.ImageFilters.Dilate if str(primitive.get("operator", "erode")) == "dilate" else sk.ImageFilters.Erode
        return make(rx * scale[0], (rest[0] if rest else rx) * scale[1], first)
    if tag == "feBlend":
        mode = BLEND.get(str(primitive.get("mode", "normal")), "kSrcOver")
        return sk.ImageFilters.Xfermode(getattr(sk.BlendMode, mode), second, first)
    if tag == "feComposite":
        operator = str(primitive.get("operator", "over"))
        if operator == "arithmetic":
            k = [float(primitive.get(name, 0)) for name in ("k1", "k2", "k3", "k4")]
            source = sk.ImageFilters.Offset(0.0, 0.0, None)
            return sk.ImageFilters.Arithmetic(*k, True, second or source, first or source)
        return sk.ImageFilters.Xfermode(getattr(sk.BlendMode, COMPOSITE.get(operator, "kSrcOver")), second, first)
    if tag == "feConvolveMatrix":
        return _convolve(primitive, first)
    if tag == "feMerge":
        layers = [node.get("in") for node in primitive if node.tag == "feMergeNode"]
        return ("merge", layers)
    return first


def paint_mask(canvas: skia.Canvas, mask: Element, box: BBox | None, viewport: tuple[float, float]) -> None:
    """Draw *mask*'s content as a luminance layer that keeps only the masked part of what is under it.

    The content goes through :func:`~vecscript.ops._raster._painting.paint_tree`, so embedded images
    and text in it are drawn too.

    Parameters
    ----------
    canvas : skia.Canvas
        Destination canvas, in the masked element's user space.
    mask : Element
        The ``<mask>``.
    box : BBox or None
        The masked element's bounding box in its user space.
    viewport : tuple of (float, float)
        The viewport size percentages in user units resolve against.
    """
    from ...model.elements.structure import Defs, Group, Svg
    from .._raster import paint_tree
    from ._filter_frame import filter_region

    region = filter_region(mask, box, viewport, "maskUnits")
    _keep_inside(canvas, region)
    if region is None:
        return
    canvas.saveLayer(None, sk.Paint(BlendMode=sk.BlendMode.kDstIn, ColorFilter=sk.LumaColorFilter.Make()))
    content = Group(*(child.clone() for child in mask))
    if str(mask.get("maskContentUnits", USER_SPACE)) == OBJECT_BOUNDING_BOX:
        if box is None:
            canvas.restore()
            return
        content.attributes["transform"] = Matrix(box.width, 0, 0, box.height, box.x, box.y)
    source = mask.root
    sheet = Svg(width=MASK_CANVAS, height=MASK_CANVAS)
    sheet.add(Defs(*(child.clone() for child in source)) if source is not mask else Defs())
    sheet.add(content)
    paint_tree(canvas, sheet, lambda text: text, MASK_CANVAS, MASK_CANVAS, viewport=True)
    canvas.restore()


def _keep_inside(canvas: skia.Canvas, region: skia.Rect | None) -> None:
    """Keep only the part of what is under the canvas's layer inside *region*, its edge anti-aliased; None keeps nothing.

    The mask content itself is drawn unclipped, as skia's SVG renderer draws it: an anti-aliased clip that is not
    pixel-aligned (any rotation) changes how every shape under it is rasterized, not just the shapes at its edge.
    """
    canvas.saveLayer(None, sk.Paint(BlendMode=sk.BlendMode.kDstIn))
    if region is not None:
        canvas.clipRect(region, doAntiAlias=True)
        canvas.drawPaint(sk.Paint())
    canvas.restore()
