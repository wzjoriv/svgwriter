"""
Draw ``<image>`` pixels in z-order around skia's SVG renderer, which cannot load images.
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import TYPE_CHECKING

import numpy as np

from ..._internal._backend import lazy_backend
from ..._internal._boxes import measured_box
from ..._internal._constants import CONTAINERS, HIDDEN_VISIBILITY, NEAREST_RENDERING, NONE, VISIBLE_OVERFLOW
from ..._internal._render._layers import (
    ancestry,
    drawable_order,
    image_matrix,
    image_viewport,
    viewport_extent,
)
from ..._internal._tree import resolve
from .._constants import CHANNEL_MAX, CONCEALED, DISPLAY

if TYPE_CHECKING:
    import skia
    import skia as sk

    from ...model.elements.core import Element
    from ...model.elements.structure import Image
    from ...model.pathdata.data import BBox
    from ...model.transform.matrix import Matrix
else:
    sk = lazy_backend(globals(), "raster output")

__all__ = ["clip_region", "concealed", "draw_image", "hidden", "layers", "local_box", "referenced", "skia_matrix"]


def layers(root: Element, atomic: Callable[[Element], bool] | None = None,
           ) -> list[tuple[list[Element], Element | None]]:
    """Split the paint order into runs of vector leaves, each followed by an image, a text or an *atomic* element.

    Skia's SVG renderer cannot load images or draw text, so each run is painted by skia and the
    embedded image or ``<text>`` (left in a render copy only to be drawn as real glyphs) that ends
    it is drawn separately, keeping z-order. Such an element that is not displayed (``display="none"``
    on it or an ancestor, or for an image or text a computed ``visibility`` of ``hidden`` or ``collapse``)
    is left out, since nothing draws it.

    Parameters
    ----------
    root : Element
        The tree to split.
    atomic : callable, optional
        Elements it accepts (containers included) are drawn separately, as a whole, like
        images. Defaults to None.

    Returns
    -------
    list of (list of Element, Element or None)
        Runs of vector leaves, each paired with the image or text that follows it. The last
        pair has ``None`` there.

    See Also
    --------
    svgwriter._internal._render._layers.drawable_order : The flat paint order that is split here.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._raster._layers import layers
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 5, 5)
    >>> [(len(run), image) for run, image in layers(doc.root)]
    [(1, None)]
    """
    from ...model.elements import Image, Text

    result: list[tuple[list[Element], Element | None]] = []
    run: list[Element] = []
    for leaf in drawable_order(root, atomic):
        if isinstance(leaf, Text) or (isinstance(leaf, Image) and leaf.has_pixels) or (
                atomic is not None and atomic(leaf)):
            if not _shown(leaf, root, isinstance(leaf, (Text, Image))):
                continue
            result.append((run, leaf))
            run = []
        else:
            run.append(leaf)
    result.append((run, None))
    return result


def _shown(leaf: Element, root: Element, visible: bool) -> bool:
    """Whether *leaf* is displayed under *root*, and when *visible* also not hidden by its ``visibility``."""
    from ...model.attributes.cascade import computed

    node: Element | None = leaf
    while node is not None:
        if str(computed(node, DISPLAY, "inline")) == NONE:
            return False
        if node is root:
            break
        node = node.parent
    return not visible or str(computed(leaf, "visibility", "visible")) not in HIDDEN_VISIBILITY


def _chain(image: Element, root: Element) -> list[Element]:
    """Elements from just below *root* (or *root* itself unless it is the outer ``<svg>``) down to *image*."""
    chain: list[Element] = []
    node: Element | None = image
    while node is not None:
        if node is root and root.tag == "svg":
            break
        chain.append(node)
        if node is root:
            break
        node = node.parent
    return chain[::-1]


def skia_matrix(m: Matrix) -> skia.Matrix:
    """*m* as a ``skia.Matrix``."""
    return sk.Matrix.MakeAll(m.a, m.c, m.e, m.b, m.d, m.f, 0, 0, 1)


def clip_region(element: Element) -> skia.Path | None:
    """The ``clip-path`` region of *element* in its local coordinates, built the way skia's SVG renderer builds it.

    Every raster path clips with this region, so a clip draws the same whichever renderer paints the element:
    starting from an empty path, each child's outline (its own transform and ``clip-rule`` applied) is joined by
    skia's path union, then the ``<clipPath>``'s transform and, for ``objectBoundingBox`` units, the element's
    box are applied. Path union rounds differently between platforms; going through it on every path keeps
    the renderers equal on each one.

    Parameters
    ----------
    element : Element
        The clipped element.

    Returns
    -------
    skia.Path or None
        The region, or None when *element* is not clipped.

    Raises
    ------
    TypeError
        If ``clip-path`` refers to something other than a ``<clipPath>``, or a child has no outline.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._raster._layers import clip_region
    >>> doc = svg.Document(20, 20)
    >>> clip = doc.define(svg.ClipPath(svg.circle(10, 10, 5)))
    >>> clip_region(doc.rect(0, 0, 20, 20, clip_path=clip)).getBounds().width()
    10.0
    """
    from ...model.attributes.cascade import computed
    from ...model.elements import PathOperand, Transformable
    from ...model.transform.matrix import Matrix
    from .._skia import filled_path

    clip = resolve(element, element.attributes.get("clip-path"))
    if clip is None:
        return None
    if not isinstance(clip, PathOperand):
        raise TypeError(f"clip-path refers to <{clip.tag}>, not a <clipPath>")
    region = sk.Path()
    for child in clip:
        if child.tag == "defs" or not isinstance(child, Transformable):
            continue
        if not isinstance(child, PathOperand):
            raise TypeError(f"<{child.tag}> has no vector outline, so it cannot clip")
        shape = filled_path(child.local_outline(), str(computed(child, "clip-rule", "nonzero", [])) == "evenodd")
        if not child.matrix.is_identity:
            shape.transform(skia_matrix(child.matrix))
        joined = sk.Op(region, shape, sk.PathOp.kUnion_PathOp)
        region = joined if joined is not None else region
    if isinstance(clip, Transformable) and not clip.matrix.is_identity:
        region.transform(skia_matrix(clip.matrix))
    if str(clip.get("clipPathUnits", "userSpaceOnUse")) == "objectBoundingBox":
        box = measured_box(element.local_outline().bbox) if isinstance(element, PathOperand) else None
        if box is None:
            return sk.Path()
        region.transform(skia_matrix(Matrix(box.width, 0, 0, box.height, box.x, box.y)))
    return region


def referenced(element: Element, name: str) -> Element | None:
    """The element the ``url(#id)`` attribute *name* of *element* points at, or None."""
    value = element.get(name)
    target = getattr(value, "element", None)
    if target is None and value is not None and str(value).startswith("url(#"):
        target = element.root.get_element_by_id(str(value)[5:].split(")")[0])
    return target


def hidden(root: Element, keep: list[Element], atomic: Callable[[Element], bool] | None = None) -> list[Element]:
    """Leaves of *root* outside *keep*, to hide while painting one layer.

    Parameters
    ----------
    root : Element
        The tree being painted.
    keep : list of Element
        The leaves that belong to the layer being painted.
    atomic : callable, optional
        Containers it accepts count as one leaf. Defaults to None.

    Returns
    -------
    list of Element
        Every drawable leaf of *root* that is not in *keep*.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter._internal._render._layers import drawable_order
    >>> from svgwriter.ops._raster._layers import hidden
    >>> doc = svg.Document(10, 10)
    >>> _ = doc.rect(0, 0, 5, 5)
    >>> _ = doc.circle(5, 5, 2)
    >>> first, second = drawable_order(doc.root)
    >>> [e.tag for e in hidden(doc.root, [first])]
    ['circle']
    """
    kept = {id(e) for e in keep}
    return [leaf for leaf in drawable_order(root, atomic) if id(leaf) not in kept] + (
        [] if root.tag in CONTAINERS or id(root) in kept else [root]
    )


@contextmanager
def concealed(leaves: list[Element]) -> Generator[None, None, None]:
    """Hide *leaves* (``display="none"``, filter dropped) while the block runs, then restore them.

    The filter goes too: skia's SVG renderer still draws a filter whose result is opaque
    without input, such as lighting or a flood, for an element that is not displayed.

    Parameters
    ----------
    leaves : list of Element
        The elements to hide.

    Yields
    ------
    None
        Control while the leaves are hidden.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops._raster._layers import concealed
    >>> rect = svg.Rect(0, 0, 1, 1, filter="url(#f)")
    >>> with concealed([rect]):
    ...     rect.get("display"), rect.get("filter")
    ('none', None)
    >>> rect.get("filter")
    'url(#f)'
    """
    saved = [{name: leaf.attributes.pop(name) for name in CONCEALED if name in leaf.attributes} for leaf in leaves]
    for leaf in leaves:
        leaf.attributes[CONCEALED[0]] = "none"
    try:
        yield
    finally:
        for leaf, values in zip(leaves, saved, strict=True):
            leaf.attributes.pop(CONCEALED[0], None)
            leaf.attributes.update(values)


def local_box(element: Element) -> BBox | None:
    """*element*'s bounding box in its user space, or None when it has none."""
    try:
        return measured_box(getattr(element, "local_bbox", None))
    except (TypeError, ValueError):
        return None


def draw_image(canvas: skia.Canvas, image: Image, root: Element, view: Matrix) -> None:
    """Paint *image* clipped to its viewport, with transforms, opacity, aspect ratio, clips and masks.

    Clips and masks of its ancestors apply too, each in its ancestor's user space.

    Filters are applied by ``draw_filtered``, which calls this for the unfiltered picture.

    Parameters
    ----------
    canvas : skia.Canvas
        Destination canvas.
    image : Image
        An ``<image>`` element holding embedded pixels.
    root : Element
        The tree being rendered; ancestors up to *root* contribute transforms and opacity.
    view : Matrix
        Maps *root*'s parent coordinates to canvas user units (the ``viewBox`` mapping).

    See Also
    --------
    layers : Decide which images are drawn separately.
    """
    from ...model.attributes.cascade import computed
    from ...model.elements import Transformable
    from .._filters import paint_mask

    _, opacity = ancestry(image, root)
    rgba = image.to_array(mode="rgba")
    premultiplied = np.concatenate([rgba[..., :3] * rgba[..., 3:], rgba[..., 3:]], axis=-1)
    pixels = np.ascontiguousarray(np.clip(np.rint(premultiplied * CHANNEL_MAX), 0, CHANNEL_MAX).astype(np.uint8))
    picture = sk.Image.fromarray(pixels, colorType=sk.kRGBA_8888_ColorType, alphaType=sk.kPremul_AlphaType)
    canvas.save()
    canvas.concat(skia_matrix(view))
    group_masks: list[tuple[Element, Element, skia.Matrix]] = []
    for node in _chain(image, root):
        if isinstance(node, Transformable):
            canvas.concat(skia_matrix(node.matrix))
        clip = clip_region(node)
        if clip is not None:
            canvas.clipPath(clip, doAntiAlias=True)
        group_mask = referenced(node, "mask") if node is not image else None
        if group_mask is not None:  # an ancestor's mask: masks the picture in that ancestor's user space
            group_masks.append((group_mask, node, canvas.getTotalMatrix()))
            canvas.saveLayer(None, sk.Paint())
    mask = referenced(image, "mask")
    canvas.saveLayer(None, sk.Paint())
    m = image_matrix(image)
    canvas.save()
    box = image_viewport(image)
    if box is not None and str(image.get("overflow", "hidden")) not in VISIBLE_OVERFLOW:
        canvas.clipRect(sk.Rect.MakeXYWH(box.x, box.y, box.width, box.height), doAntiAlias=True)
    canvas.concat(sk.Matrix.MakeAll(m.a, m.c, m.e, m.b, m.d, m.f, 0, 0, 1))
    paint = sk.Paint(AntiAlias=True)
    paint.setAlphaf(opacity)
    nearest = str(computed(image, "image-rendering", "auto", [])) in NEAREST_RENDERING
    sampling = sk.SamplingOptions(sk.FilterMode.kNearest if nearest else sk.FilterMode.kLinear)
    canvas.drawImage(picture, 0, 0, sampling, paint)
    canvas.restore()
    if mask is not None:
        paint_mask(canvas, mask, local_box(image), viewport_extent(image))
    canvas.restore()
    for group_mask, node, matrix in reversed(group_masks):
        canvas.save()
        canvas.setMatrix(matrix)
        paint_mask(canvas, group_mask, local_box(node), viewport_extent(node))
        canvas.restore()
        canvas.restore()
    canvas.restore()
