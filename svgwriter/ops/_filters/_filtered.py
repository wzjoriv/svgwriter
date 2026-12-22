"""
Filtered elements drawn around skia's SVG renderer, for filters it cannot run, and every filtered element on a
backend without that renderer (CanvasKit), where the shape painter draws the content.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..._internal._backend import lazy_backend, supports
from ..._internal._constants import LINEAR_RGB, NONE, OBJECT_BOUNDING_BOX, USER_SPACE
from ..._internal._render._layers import ancestry, drawable_order, viewport_extent
from .._constants import (
    ENGINE_PRIMITIVES,
    NATIVE_BLEND_MODES,
    OPACITY,
    PICTURE_BOUNDS,
    SRGB_ONLY_PRIMITIVES,
    STANDARD_INPUTS,
    SVGDOM_FEATURE,
)
from .._raster import draw_image, hidden, layer_markup, lifted, local_box, paint_svg, referenced, skia_matrix
from ._filter_inputs import background_layer, standard_inputs
from ._image_effects import paint_mask

if TYPE_CHECKING:
    import skia
    import skia as sk

    from ...model.elements.core import Element
    from ...model.transform.matrix import Matrix
else:
    sk = lazy_backend(globals(), "rendering filters")

__all__ = ["draw_filtered", "needs_engine"]


def needs_engine(element: Element) -> bool:
    """Whether *element*'s filter must run outside skia's SVG renderer.

    Parameters
    ----------
    element : Element
        Any element.

    Returns
    -------
    bool
        True for a filtered embedded image or group holding one, which that renderer cannot draw, for a filter in
        bounding-box ``primitiveUnits``, for one holding a primitive (or blend mode) it cannot run or mixes in
        the wrong color space (a flood or a displacement map in linear light), and for an element masked by a
        mask holding an embedded image. On a backend without that renderer every filtered
        element is True.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._filters._filtered import needs_engine
    >>> needs_engine(svg.Rect(0, 0, 1, 1))
    False
    """
    if _image_masked(element):
        return True
    effects = referenced(element, "filter") if element.get("filter") not in (None, NONE) else None
    if effects is None:
        return False
    return not supports(SVGDOM_FEATURE, "rendering filters") or _embeds_image(element) or str(
        effects.get("primitiveUnits", USER_SPACE)) == OBJECT_BOUNDING_BOX or any(
        getattr(child, "tag", None) in ENGINE_PRIMITIVES or _css_blend(child) or _mixed_in_srgb(child) or any(
            str(child.get(name)) in STANDARD_INPUTS for name in ("in", "in2")) for child in effects.iter())


def _mixed_in_srgb(child: Element) -> bool:
    """Whether *child* is a primitive skia's SVG renderer mixes in sRGB though it computes in linear light."""
    from ...model.attributes.cascade import computed

    return getattr(child, "tag", None) in SRGB_ONLY_PRIMITIVES and str(
        computed(child, "color-interpolation-filters", LINEAR_RGB, [])) == LINEAR_RGB


def _embeds_image(element: Element) -> bool:
    """Whether *element* is or holds an embedded image, which skia's SVG renderer cannot draw."""
    from ...model.elements.structure import Image

    return any(isinstance(node, Image) and node.pixels is not None for node in element.iter())


def _image_masked(element: Element) -> bool:
    """Whether *element* (not an image, which masks its own pixels) has a mask holding an embedded image."""
    from ...model.elements.structure import Image

    if isinstance(element, Image) or element.get("mask") is None:
        return False
    mask = referenced(element, "mask")
    return mask is not None and _embeds_image(mask)


def _draw_masked(canvas: skia.Canvas, element: Element, root: Element, wrap: Callable[[str], str],
                 size: tuple[float, float], view: Matrix) -> None:
    """Paint *element* alone, then mask it with its mask's content drawn in the element's user space."""
    mask = referenced(element, "mask")
    if mask is None:
        return
    matrix = view @ ancestry(element, root)[0]
    others = hidden(root, [element], atomic=needs_engine)
    saved = element.attributes.pop("mask")
    try:
        with lifted(root, [element]):
            canvas.saveLayer(None, sk.Paint())
            _paint_content(canvas, element, root, wrap, size, view, others)
            canvas.save()
            canvas.concat(skia_matrix(matrix))
            paint_mask(canvas, mask, local_box(element), viewport_extent(element))
            canvas.restore()
            canvas.restore()
    finally:
        element.attributes["mask"] = saved


def _paint_content(canvas: skia.Canvas, element: Element, root: Element, wrap: Callable[[str], str],
                   size: tuple[float, float], view: Matrix, others: list[Element]) -> None:
    """Paint *element* alone (its filter lifted, *others* hidden), its embedded images drawn in paint order."""
    from ...model.elements.structure import Image
    from .._raster import layers

    width, height = size
    if not supports(SVGDOM_FEATURE, "rendering filters"):
        _paint_items(canvas, root, drawable_order(element, needs_engine), wrap, size, view)
        return
    if not _embeds_image(element):
        paint_svg(canvas, layer_markup(root, wrap, others), width, height)
        return
    for run, item in layers(element, needs_engine):
        if run:
            paint_svg(canvas, layer_markup(root, wrap, hidden(root, run, atomic=needs_engine)), width, height)
        if isinstance(item, Image) and item.pixels is not None:
            draw_image(canvas, item, root, view)
        elif item is not None and needs_engine(item):
            draw_filtered(canvas, item, root, wrap, size, view)


def _paint_items(canvas: skia.Canvas, root: Element, items: list[Element], wrap: Callable[[str], str],
                 size: tuple[float, float], view: Matrix) -> None:
    """Paint *items* (leaves of *root* in paint order) with the shape painter, drawing images, kept text and
    filtered elements between its runs; for backends without skia's SVG renderer."""
    from ...model.elements.structure import Image
    from ...model.elements.text import Text
    from .._raster import draw_image
    from .._raster._native_text import draw_text
    from .._raster._shapes import paint_shapes

    run: list[Element] = []
    for item in [*items, None]:
        special = item is None or needs_engine(item) or isinstance(item, Text) or (
            isinstance(item, Image) and item.pixels is not None)
        if not special:
            run.append(item)  # type: ignore[arg-type]
            continue
        if run:
            paint_shapes(canvas, root, run, view)
            run = []
        if item is None:
            continue
        if needs_engine(item):
            draw_filtered(canvas, item, root, wrap, size, view)
        elif isinstance(item, Text):
            draw_text(canvas, item, root, view, only_color=True, searchable=False)
        else:
            draw_image(canvas, item, root, view)


def _paint_detached(canvas: skia.Canvas, element: Element, root: Element, wrap: Callable[[str], str],
                    size: tuple[float, float], view: Matrix) -> None:
    """Paint the detached *element* as the last child of *root* with the shape painter, so its references resolve."""
    root.add(element)
    try:
        _paint_items(canvas, root, drawable_order(element, needs_engine), wrap, size, view)
    finally:
        element.remove()


def _css_blend(child: Element) -> bool:
    """Whether *child* is an ``feBlend`` in a CSS mode beyond the five of SVG 1.1, which skia's SVG renderer lacks."""
    return getattr(child, "tag", None) == "feBlend" and str(child.get("mode", "normal")) not in NATIVE_BLEND_MODES


def _lineage(element: Element, root: Element) -> list[Element]:
    """*element* and its ancestors up to *root* (an outer ``<svg>`` root excluded)."""
    lineage: list[Element] = []
    node: Element | None = element
    while node is not None and not (node is root and root.tag == "svg"):
        lineage.append(node)
        if node is root:
            break
        node = node.parent
    return lineage


def draw_filtered(canvas: skia.Canvas, element: Element, root: Element, wrap: Callable[[str], str],
                  size: tuple[float, float], view: Matrix) -> None:
    """Paint *element* through its filter, run with skia image filters in the element's user space.

    An element masked by a mask holding an embedded image is painted alone and masked instead.

    Parameters
    ----------
    canvas : skia.Canvas
        Destination canvas.
    element : Element
        The filtered element (a leaf or a whole group).
    root : Element
        The render copy being painted.
    wrap : callable
        Turns the serialized *root* into a complete SVG document.
    size : tuple of (float, float)
        Canvas size in user units.
    view : Matrix
        Maps *root*'s parent coordinates to canvas user units.

    See Also
    --------
    svgwriter.ops._filters._filter_graph.image_filter : The filter graph.
    """
    from ._filter_frame import Frame, filter_region
    from ._filter_graph import image_filter
    from ._float_filter import filter_in_float

    if _image_masked(element):
        _draw_masked(canvas, element, root, wrap, size, view)
        return
    effects = referenced(element, "filter")
    if effects is None:
        return
    matrix = view @ ancestry(element, root)[0]
    try:
        box = getattr(element, "local_bbox", None)
    except (TypeError, ValueError):
        box = None
    viewport = viewport_extent(element)
    region = filter_region(effects, box, viewport)
    if region is None:
        return
    width, height = size
    inverse = skia_matrix(view.inverse())
    svgdom = supports(SVGDOM_FEATURE, "rendering filters")

    def element_source(target: Element) -> skia.Picture:
        recorder = sk.PictureRecorder()
        recording = recorder.beginRecording(sk.Rect(-PICTURE_BOUNDS, -PICTURE_BOUNDS, PICTURE_BOUNDS, PICTURE_BOUNDS))
        recording.concat(inverse)
        copy = target.clone()
        copy.attributes.pop("id", None)
        if svgdom:
            paint_svg(recording, layer_markup(root, wrap, hidden(root, [], atomic=needs_engine), copy), width, height)
        else:
            _paint_detached(recording, copy, root, wrap, size, view)
        return recorder.finishRecordingAsPicture()

    def background() -> skia.Picture:
        recorder = sk.PictureRecorder()
        recording = recorder.beginRecording(sk.Rect(-PICTURE_BOUNDS, -PICTURE_BOUNDS, PICTURE_BOUNDS, PICTURE_BOUNDS))
        layer = background_layer(element, drawable_order(root, needs_engine))
        if layer:
            recording.concat(skia_matrix(matrix.inverse()))
            if svgdom:
                paint_svg(recording, layer_markup(root, wrap, hidden(root, layer, atomic=needs_engine)), width, height)
            else:
                _paint_items(recording, root, layer, wrap, size, view)
        return recorder.finishRecordingAsPicture()

    bounding = str(effects.get("primitiveUnits", USER_SPACE)) == OBJECT_BOUNDING_BOX
    inputs = standard_inputs(effects, element, region, element_source, background)

    def build(source: Any, blur: Callable[[float, float, Any], Any] | None) -> Any:
        return image_filter(effects, Frame(box, region, viewport, bounding, element_source, inputs, blur, source))

    others = hidden(root, [element], atomic=needs_engine) if svgdom else []
    lineage = _lineage(element, root)
    opacities = [node.attributes.pop(OPACITY, None) for node in lineage]
    saved = {name: element.attributes.pop(name) for name in ("filter",) if name in element.attributes}
    try:
        with lifted(root, lineage):
            canvas.save()
            canvas.concat(skia_matrix(matrix))
            canvas.clipRect(region, doAntiAlias=True)
            layer = sk.Paint()
            layer.setAlphaf(math.prod(float(value) for value in opacities if value is not None))

            def content(target: skia.Canvas) -> None:
                target.concat(skia_matrix(matrix.inverse()))
                _paint_content(target, element, root, wrap, size, view, others)

            if canvas.imageInfo().colorType() == sk.kUnknown_ColorType:
                layer.setImageFilter(build(None, None))
                canvas.saveLayer(None, layer)
                content(canvas)
                canvas.restore()
            else:
                filter_in_float(canvas, build, layer, content, region)
            canvas.restore()
    finally:
        element.attributes.update(saved)
        for node, value in zip(lineage, opacities, strict=True):
            if value is not None:
                node.attributes[OPACITY] = value
