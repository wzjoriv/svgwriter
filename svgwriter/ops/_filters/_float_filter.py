"""
Filter graphs run on half-float pixels, with Gaussian blurs computed directly on the pixels.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import numpy as np

from ..._internal._backend import lazy_backend
from .._constants import BOX_BLUR_SIGMA, GAUSSIAN_REACH, PICTURE_BOUNDS

if TYPE_CHECKING:
    import skia
    import skia as sk
else:
    sk = lazy_backend(globals(), "rendering filters")

__all__ = ["filter_in_float", "gaussian"]


def _span(pixels: np.ndarray, axis: int, start: int, stop: int) -> np.ndarray:
    """The slice ``start:stop`` of *pixels* along *axis*."""
    return pixels[(slice(None),) * axis + (slice(start, stop),)]


def _box(pixels: np.ndarray, axis: int, before: int, after: int) -> np.ndarray:
    """Sum of each pixel's window from *before* pixels back to *after* ahead along *axis*, zero outside."""
    size = before + after + 1
    pad = [(0, 0)] * pixels.ndim
    pad[axis] = (before + 1, after)
    sums = np.cumsum(np.pad(pixels, pad), axis=axis)
    length = pixels.shape[axis]
    return np.subtract(_span(sums, axis, size, size + length), _span(sums, axis, 0, length))


def gaussian(pixels: np.ndarray, axis: int, sigma: float) -> np.ndarray:
    """*pixels* blurred along *axis*: the exact kernel below ``BOX_BLUR_SIGMA``, three box passes above, as SVG allows."""
    if sigma <= 0:
        return pixels
    if sigma >= BOX_BLUR_SIGMA:
        d = math.floor(sigma * 3 * math.sqrt(2 * math.pi) / 4 + 0.5)
        half = d // 2
        windows = [(half, half)] * 3 if d % 2 else [(half, half - 1), (half - 1, half), (half, half)]
        margin = 3 * half
        pad = [(0, 0)] * pixels.ndim
        pad[axis] = (margin, margin)
        spread = np.pad(pixels, pad)
        for before, after in windows:
            spread = _box(spread, axis, before, after)
        return _span(spread, axis, margin, margin + pixels.shape[axis]) / math.prod(
            before + after + 1 for before, after in windows)
    reach = math.ceil(GAUSSIAN_REACH * sigma)
    offsets = np.arange(-reach, reach + 1)
    weights = np.exp(-offsets ** 2 / (2 * sigma * sigma))
    weights = (weights / weights.sum()).astype(pixels.dtype)
    pad = [(0, 0)] * pixels.ndim
    pad[axis] = (reach, reach)
    padded = np.pad(pixels, pad)
    length = pixels.shape[axis]
    result = np.zeros_like(pixels)
    for index, weight in enumerate(weights):
        result += weight * _span(padded, axis, index, index + length)
    return result


def _run(image: skia.Image, graph: Any, local: skia.Matrix, size: tuple[int, int]) -> skia.Image | None:
    """*graph* (placed by *local*) applied to *image*, kept to the top-left *size*; None when nothing is left."""
    width, height = size
    whole, subset, offset = sk.IRect.MakeWH(image.width(), image.height()), sk.IRect(), sk.IPoint(0, 0)
    made = image.makeWithFilter(None, graph.makeWithLocalMatrix(local), whole, sk.IRect.MakeWH(width, height),
                                subset, offset)
    if made is None:
        return None
    made = made.makeSubset(subset)
    if made is None:
        return None
    if offset.x() == 0 and offset.y() == 0 and made.width() == width and made.height() == height:
        return made
    info = sk.ImageInfo.Make(width, height, sk.kRGBA_F16_ColorType, sk.kPremul_AlphaType)
    surface = sk.Surface.MakeRaster(info)
    surface.getCanvas().drawImage(made, offset.x(), offset.y())
    return surface.makeImageSnapshot()


def _pixels(image: skia.Image | None, size: tuple[int, int]) -> np.ndarray:
    """*image* as premultiplied half floats, transparent when None."""
    if image is None:
        return np.zeros((size[1], size[0], 4), np.float16)
    return image.toarray(colorType=sk.kRGBA_F16_ColorType, alphaType=sk.kPremul_AlphaType)


class _Atlas:
    """The source pixels with each blur result stacked below them (a clear row apart), all read by the graph as
    offsets of its source.

    Skia keeps half floats only along the source's path: an image node feeding another
    primitive is drawn in 8 bits. Stacking the blurred pixels under the source and reading them
    back with an offset keeps every step on that path.
    """

    def __init__(self, image: skia.Image, local: skia.Matrix, inverse: skia.Matrix) -> None:
        self.size = image.width(), image.height()
        self.local = local
        self.rows: list[np.ndarray] = [_pixels(image, self.size)]
        self._crop = inverse.mapRect(sk.Rect(-PICTURE_BOUNDS, -1, PICTURE_BOUNDS, self.size[1] + 1))
        self._step = (self.size[1] + 1) / local.getScaleY()
        self._scales = abs(local.getScaleX()), abs(local.getScaleY())
        self.source = self.node(0)

    def node(self, index: int) -> Any:
        """Rows *index* of the atlas as a graph input, placed over the source."""
        return sk.ImageFilters.Tile(self._crop, self._crop, sk.ImageFilters.Offset(0, -index * self._step, None))

    def image(self) -> skia.Image:
        """The atlas as one image."""
        gap = np.zeros((1, self.size[0], 4), np.float16)
        stacked = np.ascontiguousarray(np.concatenate([part for rows in self.rows for part in (rows, gap)]))
        return sk.Image.fromarray(stacked, colorType=sk.kRGBA_F16_ColorType, alphaType=sk.kPremul_AlphaType)

    def run(self, graph: Any) -> skia.Image | None:
        """*graph* applied to the atlas, as an image the size of the source."""
        return _run(self.image(), graph, self.local, self.size)

    def blur(self, sigma_x: float, sigma_y: float, first: Any) -> Any:
        """An ``feGaussianBlur`` of *first* with user-space deviations, blurred here and read from the atlas."""
        pixels = self.rows[0] if first is self.source else _pixels(self.run(first), self.size)
        pixels = pixels.astype(np.float32)
        pixels = gaussian(gaussian(pixels, 1, sigma_x * self._scales[0]), 0, sigma_y * self._scales[1])
        self.rows.append(np.clip(pixels, 0.0, None).astype(np.float16))
        return self.node(len(self.rows) - 1)


def filter_in_float(canvas: skia.Canvas, build: Callable[[Any, Callable[[float, float, Any], Any] | None], Any],
                    paint: skia.Paint, content: Callable[[skia.Canvas], None], region: skia.Rect | None = None) -> None:
    """Run the filter graph on half-float pixels of the clipped area, so blends and linearRGB steps keep every shade.

    A raster layer would hold each step's result in 8 bits, which turns smooth dark gradients into
    bands once a filter works in linear light. Skia blurs such pixels slowly, so the graph's
    Gaussian blurs run on the pixels here. A rotated or skewed element is filtered upright, at its
    mean scale, and the result is drawn turned: skia cannot run lighting, convolution or tiles in a
    turned space.

    Parameters
    ----------
    canvas : skia.Canvas
        Destination raster canvas, clipped to the filter region.
    build : callable
        Makes the graph (None for none) from the node standing for the source graphic and a blur
        builder (None and None leave both to skia).
    paint : skia.Paint
        Draws the filtered result (its opacity).
    content : callable
        Paints the source graphic onto the canvas it is given.
    region : skia.Rect, optional
        The filter region in the canvas's current coordinates. The source is drawn over all of it (up to one
        canvas size beyond the visible part), so an offset or a blur can bring in what lies off the canvas.
        Defaults to None, the visible part only.
    """
    visible = canvas.getDeviceClipBounds()
    if visible.isEmpty():
        return
    device = canvas.getTotalMatrix()
    if device.getSkewX() or device.getSkewY():
        _filter_turned(canvas, build, paint, content, region, device)
        return
    bounds = visible
    if region is not None:
        reach = canvas.imageInfo().bounds()
        limit = sk.IRect.MakeLTRB(reach.left() - reach.width(), reach.top() - reach.height(),
                                    reach.right() + reach.width(), reach.bottom() + reach.height())
        whole = device.mapRect(region).roundOut()
        if whole.intersect(limit):
            bounds = whole
    info = sk.ImageInfo.Make(bounds.width(), bounds.height(), sk.kRGBA_F16_ColorType, sk.kPremul_AlphaType)
    surface = sk.Surface.MakeRaster(info)
    offscreen = surface.getCanvas()
    offscreen.translate(-bounds.x(), -bounds.y())
    offscreen.concat(device)
    content(offscreen)
    image: skia.Image | None = surface.makeImageSnapshot()
    local = sk.Matrix.Translate(-bounds.x(), -bounds.y()).preConcat(device)
    inverse = sk.Matrix()
    if not local.invert(inverse):
        graph = build(None, None)
        if graph is not None:
            image = _run(image, graph, local, (bounds.width(), bounds.height()))
    else:
        atlas = _Atlas(image, local, inverse)
        graph = build(atlas.source, atlas.blur)
        if graph is not None:
            image = atlas.run(graph)
    if image is None:
        return
    canvas.save()
    canvas.resetMatrix()
    canvas.drawImage(image, bounds.x(), bounds.y(), sk.SamplingOptions(), paint)
    canvas.restore()


def _filter_turned(canvas: skia.Canvas, build: Callable[[Any, Callable[[float, float, Any], Any] | None], Any],
                   paint: skia.Paint, content: Callable[[skia.Canvas], None], region: skia.Rect | None,
                   device: skia.Matrix) -> None:
    """Filter upright at *device*'s mean scale on a canvas of its own, then draw the result turned by *device*."""
    scale = math.sqrt(abs(device.getScaleX() * device.getScaleY() - device.getSkewX() * device.getSkewY()))
    inverse = sk.Matrix()
    if not scale or not device.invert(inverse):
        return
    reach = canvas.imageInfo().bounds()
    area = inverse.mapRect(sk.Rect.MakeLTRB(reach.left() - reach.width(), reach.top() - reach.height(),
                                            reach.right() + reach.width(), reach.bottom() + reach.height()))
    if region is not None and not area.intersect(region):
        return
    upright = sk.Matrix.Scale(scale, scale).mapRect(area).roundOut()
    if upright.isEmpty():
        return
    info = sk.ImageInfo.Make(upright.width(), upright.height(), sk.kRGBA_F16_ColorType, sk.kPremul_AlphaType)
    surface = sk.Surface.MakeRaster(info)
    target = surface.getCanvas()
    target.translate(-upright.x(), -upright.y())
    target.scale(scale, scale)
    target.clipRect(area, doAntiAlias=True)
    filter_in_float(target, build, sk.Paint(), content, area)
    canvas.save()
    canvas.translate(upright.x() / scale, upright.y() / scale)
    canvas.scale(1 / scale, 1 / scale)
    canvas.drawImage(surface.makeImageSnapshot(), 0, 0, sk.SamplingOptions(sk.FilterMode.kLinear), paint)
    canvas.restore()
