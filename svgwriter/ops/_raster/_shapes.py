"""
Painting vector leaves straight onto a canvas, for backends without skia's SVG renderer (CanvasKit in the browser).

The render copy has already turned text, markers, ``<use>`` and nested viewports into shapes and groups, so the
painter needs only groups (transform, clip, mask, opacity) and shapes (fill, stroke, gradients, dashes).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import numpy as np

from ..._internal._backend import lazy_backend, refuse
from ..._internal._constants import DEFAULT_MITER, NONE
from ..._internal._render._layers import viewport_extent
from ..._internal._tree import clip_outline
from ...model.transform.matrix import IDENTITY
from ._layers import _chain, local_box, referenced, skia_matrix

if TYPE_CHECKING:
    import skia
    import skia as sk

    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix
else:
    sk = lazy_backend(globals(), "raster output")

__all__ = ["paint_shapes"]

ACTION: Final = "raster output"
CAPS: Final = {"butt": "kButt_Cap", "round": "kRound_Cap", "square": "kSquare_Cap"}
JOINS: Final = {"miter": "kMiter_Join", "miter-clip": "kMiter_Join", "arcs": "kMiter_Join", "round": "kRound_Join",
                "bevel": "kBevel_Join"}
OPAQUE: Final = 1.0


def paint_shapes(canvas: skia.Canvas, root: Element, leaves: list[Element], view: Matrix) -> None:
    """Paint *leaves* of the render copy *root* in order, each under its ancestors' transforms, clips, masks and
    opacity, with *view* mapping *root*'s parent coordinates to the canvas.

    Parameters
    ----------
    canvas : skia.Canvas
        Destination canvas.
    root : Element
        The render copy being painted.
    leaves : list of Element
        Its drawable leaves to paint, in paint order.
    view : Matrix
        Maps *root*'s parent coordinates to canvas user units.

    Raises
    ------
    ImportError
        For a filter: the backend in use draws filters only through skia's SVG renderer so far.

    Examples
    --------
    >>> import skia
    >>> import svgwriter as svg
    >>> from svgwriter.ops._raster._shapes import paint_shapes
    >>> doc = svg.Document(4, 2)
    >>> rect = doc.rect(0, 0, 4, 2, fill="red")
    >>> surface = skia.Surface(4, 2)
    >>> paint_shapes(surface.getCanvas(), doc.root, [rect], svg.Matrix())
    >>> surface.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[0, 0].tolist()
    [255, 0, 0, 255]
    """
    from ...model.attributes.rules import rules_of

    rules = rules_of(root)
    opened: list[tuple[Element, int, Element | None]] = []
    canvas.save()
    canvas.concat(skia_matrix(view))
    for leaf in leaves:
        if _hidden(leaf, root):
            continue
        chain = _chain(leaf, root)[:-1]
        kept = 0
        while kept < min(len(opened), len(chain)) and opened[kept][0] is chain[kept]:
            kept += 1
        while len(opened) > kept:
            _close(canvas, *opened.pop())
        opened += [_open(canvas, node) for node in chain[kept:]]
        _draw(canvas, leaf, rules)
    while opened:
        _close(canvas, *opened.pop())
    canvas.restore()


def _hidden(leaf: Element, root: Element) -> bool:
    from ..._internal._flat._flatten import _hidden as hidden

    return hidden(leaf, root)


def _open(canvas: skia.Canvas, node: Element, *, opacity: bool = True) -> tuple[Element, int, Element | None]:
    """Enter *node*'s space: its transform, clip, opacity (unless the paints carry it) and mask; returns how to
    leave it with :func:`_close`."""
    from ...model.elements import Transformable

    if node.get("filter") not in (None, NONE):
        refuse("filters", ACTION)
    count = canvas.save()
    if isinstance(node, Transformable) and not node.matrix.is_identity:
        canvas.concat(skia_matrix(node.matrix))
    clip = clip_outline(node)
    if clip is not None:
        from .._skia import to_skia

        canvas.clipPath(to_skia(clip), doAntiAlias=True)
    alpha = float(node.get("opacity", 1.0))
    if opacity and alpha < OPAQUE:
        layer = sk.Paint()
        layer.setAlphaf(alpha)
        canvas.saveLayer(None, layer)
    mask = referenced(node, "mask")
    if mask is not None:
        canvas.saveLayer(None, sk.Paint())
    return node, count, mask


def _close(canvas: skia.Canvas, node: Element, count: int, mask: Element | None) -> None:
    if mask is not None:
        from .._filters import paint_mask

        paint_mask(canvas, mask, local_box(node), viewport_extent(node))
    canvas.restoreToCount(count)


def _draw(canvas: skia.Canvas, leaf: Element, rules: Any) -> None:
    """Fill and stroke one shape; images without pixels are skipped, as skia's SVG renderer does."""
    from ...model.attributes.cascade import computed
    from ...model.elements import PathOperand
    from .._skia import to_skia

    if not isinstance(leaf, PathOperand):
        if leaf.tag != "image":
            refuse(f"drawing <{leaf.tag}>", ACTION)
        return
    path = to_skia(leaf.local_outline())
    if str(computed(leaf, "fill-rule", "nonzero", rules)) == "evenodd":
        path.setFillType(sk.PathFillType.kEvenOdd)
    paints = [paint for paint in (_fill(leaf, rules), _stroke(leaf, rules)) if paint is not None]
    if str(computed(leaf, "paint-order", "normal", rules)).startswith("stroke"):
        paints.reverse()
    opacity = float(leaf.get("opacity", 1.0))
    layered = len(paints) > 1 and opacity < OPAQUE
    if not layered:
        for paint in paints:
            paint.setAlphaf(paint.getAlphaf() * opacity)
    entered = _open(canvas, leaf, opacity=layered) if layered or _has_space(leaf) else None
    for paint in paints:
        canvas.drawPath(path, paint)
    if entered is not None:
        _close(canvas, *entered)


def _has_space(leaf: Element) -> bool:
    """Whether the shape has its own transform, clip, mask or filter, which need a saved canvas state."""
    from ...model.elements import Transformable

    return (isinstance(leaf, Transformable) and not leaf.matrix.is_identity) or any(
        leaf.get(name) not in (None, NONE) for name in ("clip-path", "mask", "filter"))


def _number(leaf: Element, name: str, default: float, rules: Any) -> float:
    from ..._internal._flat._flatten import _number as number

    return number(leaf, name, default, rules)


def _paint(leaf: Element, name: str, default: str, rules: Any) -> skia.Paint | None:
    """The paint for ``fill`` or ``stroke``: a gradient shader or a color, with its opacity; None for no paint."""
    from ..._internal._flat._paints import _paint as color_of
    from ..._internal._flat._paints import _shading

    opacity = _number(leaf, f"{name}-opacity", 1.0, rules)
    paint = sk.Paint(AntiAlias=True)
    shading = _shading(leaf, IDENTITY, rules, name)
    if shading is not None:
        paint.setShader(_shader(shading))
        paint.setAlphaf(opacity)
        return paint
    color = color_of(leaf, name, default, rules)
    if color is None:
        return None
    red, green, blue = color.rgb
    paint.setColor4f(sk.Color4f(red, green, blue, float(getattr(color, "alpha", 1.0)) * opacity))
    return paint


def _fill(leaf: Element, rules: Any) -> skia.Paint | None:
    return _paint(leaf, "fill", "black", rules)


def _stroke(leaf: Element, rules: Any) -> skia.Paint | None:
    from ...model.attributes.cascade import computed

    width = _number(leaf, "stroke-width", 1.0, rules)
    paint = _paint(leaf, "stroke", NONE, rules) if width > 0 else None
    if paint is None:
        return None
    paint.setStyle(sk.Paint.kStroke_Style)
    paint.setStrokeWidth(width)
    paint.setStrokeCap(getattr(sk.Paint, CAPS.get(str(computed(leaf, "stroke-linecap", "butt", rules)), "kButt_Cap")))
    paint.setStrokeJoin(getattr(sk.Paint, JOINS.get(str(computed(leaf, "stroke-linejoin", "miter", rules)),
                                                    "kMiter_Join")))
    paint.setStrokeMiter(_number(leaf, "stroke-miterlimit", DEFAULT_MITER, rules))
    dashes = _dashes(str(computed(leaf, "stroke-dasharray", NONE, rules)))
    if dashes:
        paint.setPathEffect(sk.DashPathEffect.Make(dashes, _number(leaf, "stroke-dashoffset", 0.0, rules)))
    return paint


def _dashes(text: str) -> list[float]:
    """The dash lengths, doubled when odd; empty for a solid stroke."""
    if text == NONE:
        return []
    try:
        lengths = [float(part) for part in text.replace(",", " ").split()]
    except ValueError:
        return []
    if not lengths or any(length < 0 for length in lengths) or not sum(lengths):
        return []
    return lengths * 2 if len(lengths) % 2 else lengths


def _shader(shading: Any) -> Any:
    """A gradient shader from a flattened shading; reflecting and repeating gradients are already unrolled."""
    offsets = np.maximum.accumulate([offset for offset, _ in shading.stops]).tolist()
    opacities = shading.opacities or (1.0,) * len(offsets)
    colors = []
    for (_, color), opacity in zip(shading.stops, opacities, strict=True):
        red, green, blue, alpha = color.uint8
        colors.append(sk.Color(red, green, blue, round(alpha * opacity)))
    if len(colors) == 1:
        colors, offsets = colors * 2, [0.0, 1.0]
    matrix = skia_matrix(shading.matrix)
    if shading.kind == "axial":
        x1, y1, x2, y2 = shading.coords
        return sk.GradientShader.MakeLinear([sk.Point(x1, y1), sk.Point(x2, y2)], colors, offsets,
                                            sk.TileMode.kClamp, 0, matrix)
    fx, fy, _, cx, cy, radius = shading.coords
    if (fx, fy) == (cx, cy):
        return sk.GradientShader.MakeRadial(sk.Point(cx, cy), radius, colors, offsets, sk.TileMode.kClamp, 0, matrix)
    return sk.GradientShader.MakeTwoPointConical(sk.Point(fx, fy), 0.0, sk.Point(cx, cy), radius, colors, offsets,
                                                 sk.TileMode.kClamp, 0, matrix)

