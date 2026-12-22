"""
``skia.ImageFilters``, ``skia.TableColorFilter``, ``skia.RuntimeEffect`` and ``skia.PerlinNoiseShader`` for
CanvasKit, with each image filter graph run on float pixels in numpy.

CanvasKit's own image filters take no crop rectangles and keep each step in 8 bits, and it has no picture, tile,
merge, arithmetic, convolution or lighting filters, so every node runs here, on premultiplied ``float32`` pixels.
Pictures, images and noise are drawn by CanvasKit first; Gaussian blurs use the same passes as skia's own float
filter path in svgwriter.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any, Final

import numpy as np

from ._color_math import apply_color_filter, blend, transfer_functions, unpremultiply
from ._paint import BlendMode, ColorChannel, ColorFilter, Paint, SamplingOptions, Shader, TileMode
from ._support import Partial, PartialType
from ._values import IPoint, IRect, ISize, Matrix, Point3, Rect

__all__ = ["ImageFilter", "ImageFilters", "PerlinNoiseShader", "RuntimeEffect", "TableColorFilter", "run_filter"]

CHANNEL_MAX: Final = 255
CENTER: Final = 0.5
SURFACE_SCALE_INDEX: Final = {"distant": 2, "point": 2, "spot": 5}
"""Where the surface scale sits among each light's arguments."""
Bounds = tuple[int, int, int, int]


class ImageFilter(Partial):
    """One node of an image filter graph, as ``skia.ImageFilter``; it runs in numpy when an image is filtered."""

    __slots__ = ("_args", "_inputs", "_kind")

    def __init__(self, kind: str, inputs: Sequence[ImageFilter | None], args: tuple[Any, ...] = ()) -> None:
        self._kind, self._inputs, self._args = kind, tuple(inputs), args

    def makeWithLocalMatrix(self, matrix: Matrix) -> ImageFilter:
        """This graph with its lengths and positions mapped by *matrix* first."""
        return ImageFilter("local", (self,), (Matrix(matrix._values),))


def _point(point: Point3) -> tuple[float, float, float]:
    x, y, z = point
    return float(x), float(y), float(z)


class ImageFilters(metaclass=PartialType):
    """The image filter makers, as ``skia.ImageFilters``; ``None`` inputs read the image being filtered."""

    @staticmethod
    def ColorFilter(cf: ColorFilter, input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """*input* through the color filter *cf*."""
        return _cropped(ImageFilter("color", (input,), (cf._spec,)), cropRect)

    @staticmethod
    def Blur(sigmaX: float, sigmaY: float, tileMode: TileMode = TileMode.kDecal, input: ImageFilter | None = None,
             cropRect: Any = None) -> ImageFilter:
        """*input* blurred with these Gaussian deviations; transparent outside it."""
        return _cropped(ImageFilter("blur", (input,), (float(sigmaX), float(sigmaY))), cropRect)

    @staticmethod
    def Offset(dx: float, dy: float, input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """*input* moved by ``(dx, dy)``."""
        return _cropped(ImageFilter("offset", (input,), (float(dx), float(dy))), cropRect)

    @staticmethod
    def Tile(src: Rect, dst: Rect, input: ImageFilter | None = None) -> ImageFilter:
        """The *src* part of *input* repeated over *dst*; only *dst* is kept."""
        return ImageFilter("tile", (input,), (Rect(*src), Rect(*dst)))

    @staticmethod
    def Picture(pic: Any, targetRect: Rect | None = None) -> ImageFilter:
        """The picture *pic*, kept to *targetRect*."""
        return ImageFilter("picture", (), (pic, None if targetRect is None else Rect(*targetRect)))

    @staticmethod
    def Image(image: Any, srcRect: Rect, dstRect: Rect, sampling: SamplingOptions | None = None) -> ImageFilter:
        """The *srcRect* part of *image* drawn into *dstRect*."""
        return ImageFilter("image", (), (image, Rect(*srcRect), Rect(*dstRect), sampling or SamplingOptions()))

    @staticmethod
    def Merge(filters: Sequence[ImageFilter | None], cropRect: Any = None) -> ImageFilter:
        """Each filter drawn over the ones before it."""
        return _cropped(ImageFilter("merge", list(filters)), cropRect)

    @staticmethod
    def Xfermode(mode: BlendMode, background: ImageFilter | None = None, foreground: ImageFilter | None = None,
                 cropRect: Any = None) -> ImageFilter:
        """*foreground* drawn over *background* with *mode*."""
        return _cropped(ImageFilter("blend", (background, foreground), (int(mode),)), cropRect)

    @staticmethod
    def Arithmetic(k1: float, k2: float, k3: float, k4: float, enforcePMColor: bool, background: ImageFilter | None,
                   foreground: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """``k1 * fg * bg + k2 * fg + k3 * bg + k4`` per premultiplied channel, clamped."""
        args = (float(k1), float(k2), float(k3), float(k4), bool(enforcePMColor))
        return _cropped(ImageFilter("arithmetic", (background, foreground), args), cropRect)

    @staticmethod
    def Dilate(radiusX: float, radiusY: float, input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """Each channel's largest value within the radii."""
        return _cropped(ImageFilter("dilate", (input,), (float(radiusX), float(radiusY))), cropRect)

    @staticmethod
    def Erode(radiusX: float, radiusY: float, input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """Each channel's smallest value within the radii."""
        return _cropped(ImageFilter("erode", (input,), (float(radiusX), float(radiusY))), cropRect)

    @staticmethod
    def DisplacementMap(xChannelSelector: ColorChannel, yChannelSelector: ColorChannel, scale: float,
                        displacement: ImageFilter | None, color: ImageFilter | None = None,
                        cropRect: Any = None) -> ImageFilter:
        """*color* read from places moved by two channels of *displacement*."""
        args = (int(xChannelSelector), int(yChannelSelector), float(scale))
        return _cropped(ImageFilter("displace", (displacement, color), args), cropRect)

    @staticmethod
    def MatrixConvolution(kernelSize: ISize, kernel: Sequence[float], gain: float, bias: float, kernelOffset: IPoint,
                          tileMode: TileMode, convolveAlpha: bool, input: ImageFilter | None = None,
                          cropRect: Any = None) -> ImageFilter:
        """*input* convolved with *kernel*; *bias* in 1/255 steps. Inputs are cropped (transparent past their
        bounds), so *tileMode* changes nothing."""
        columns, rows = (int(value) for value in kernelSize)
        args = ((columns, rows), tuple(float(value) for value in kernel), float(gain), float(bias),
                (int(kernelOffset.fX), int(kernelOffset.fY)), int(tileMode), bool(convolveAlpha))
        return _cropped(ImageFilter("convolve", (input,), args), cropRect)

    @staticmethod
    def DistantLitDiffuse(direction: Point3, lightColor: int, surfaceScale: float, kd: float,
                          input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """Diffuse light from *direction* on *input*'s alpha as a surface."""
        return _lit("distant_diffuse", (_point(direction), int(lightColor), surfaceScale, kd), input, cropRect)

    @staticmethod
    def DistantLitSpecular(direction: Point3, lightColor: int, surfaceScale: float, ks: float, shininess: float,
                           input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """Specular light from *direction*."""
        args = (_point(direction), int(lightColor), surfaceScale, ks, shininess)
        return _lit("distant_specular", args, input, cropRect)

    @staticmethod
    def PointLitDiffuse(location: Point3, lightColor: int, surfaceScale: float, kd: float,
                        input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """Diffuse light from *location*."""
        return _lit("point_diffuse", (_point(location), int(lightColor), surfaceScale, kd), input, cropRect)

    @staticmethod
    def PointLitSpecular(location: Point3, lightColor: int, surfaceScale: float, ks: float, shininess: float,
                         input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """Specular light from *location*."""
        args = (_point(location), int(lightColor), surfaceScale, ks, shininess)
        return _lit("point_specular", args, input, cropRect)

    @staticmethod
    def SpotLitDiffuse(location: Point3, target: Point3, falloffExponent: float, cutoffAngle: float, lightColor: int,
                       surfaceScale: float, kd: float, input: ImageFilter | None = None,
                       cropRect: Any = None) -> ImageFilter:
        """Diffuse light from a spot at *location* aimed at *target*."""
        args = (_point(location), _point(target), falloffExponent, cutoffAngle, int(lightColor), surfaceScale, kd)
        return _lit("spot_diffuse", args, input, cropRect)

    @staticmethod
    def SpotLitSpecular(location: Point3, target: Point3, falloffExponent: float, cutoffAngle: float,
                        lightColor: int, surfaceScale: float, ks: float, shininess: float,
                        input: ImageFilter | None = None, cropRect: Any = None) -> ImageFilter:
        """Specular light from a spot."""
        args = (_point(location), _point(target), falloffExponent, cutoffAngle, int(lightColor), surfaceScale, ks,
                shininess)
        return _lit("spot_specular", args, input, cropRect)


def _lit(kind: str, args: tuple[Any, ...], input: ImageFilter | None, crop: Any) -> ImageFilter:
    return _cropped(ImageFilter("light", (input,), (kind, *args)), crop)


def _cropped(node: ImageFilter, crop: Any) -> ImageFilter:
    """*node* kept to the integer rectangle *crop* in layer pixels, when given."""
    if crop is None:
        return node
    return ImageFilter("crop", (node,), (IRect(*crop),))


class TableColorFilter(metaclass=PartialType):
    """The lookup table color filter, as ``skia.TableColorFilter``."""

    @staticmethod
    def MakeARGB(tableA: Sequence[int] | None, tableR: Sequence[int] | None, tableG: Sequence[int] | None,
                 tableB: Sequence[int] | None) -> ColorFilter:
        """Look each straight channel up in its 256-entry table; None leaves the channel."""
        tables = tuple(None if table is None else tuple(int(value) for value in table)
                       for table in (tableA, tableR, tableG, tableB))
        return ColorFilter(("table", tables))


class RuntimeEffect(Partial):
    """A compiled SkSL color filter, as ``skia.RuntimeEffect``: only ``feComponentTransfer``'s, run in numpy."""

    __slots__ = ("_functions",)

    def __init__(self, functions: tuple[Any, ...]) -> None:
        self._functions = functions

    @classmethod
    def MakeForColorFilter(cls, sksl: str, options: Any = None) -> RuntimeEffect:
        """The effect for *sksl*; RuntimeError for a program other than a component transfer."""
        return cls(transfer_functions(str(sksl)))

    def makeColorFilter(self, uniforms: Any = None) -> ColorFilter:
        """The color filter running the effect."""
        return ColorFilter(("transfer", self._functions))


class PerlinNoiseShader(metaclass=PartialType):
    """The noise shaders of ``feTurbulence``, as ``skia.PerlinNoiseShader``; CanvasKit draws them."""

    @staticmethod
    def MakeTurbulence(baseFrequencyX: float, baseFrequencyY: float, numOctaves: int, seed: float,
                       tileSize: ISize | None = None) -> Shader:
        """Turbulence noise."""
        return _noise("turbulence", baseFrequencyX, baseFrequencyY, numOctaves, seed, tileSize)

    @staticmethod
    def MakeFractalNoise(baseFrequencyX: float, baseFrequencyY: float, numOctaves: int, seed: float,
                         tileSize: ISize | None = None) -> Shader:
        """Fractal noise."""
        return _noise("fractal", baseFrequencyX, baseFrequencyY, numOctaves, seed, tileSize)


def _noise(kind: str, fx: float, fy: float, octaves: int, seed: float, tile: ISize | None) -> Shader:
    width, height = (0, 0) if tile is None else (int(tile.width()), int(tile.height()))
    return Shader(("noise", kind, float(fx), float(fy), int(octaves), float(seed), width, height))


class _Layer:
    """A node's result: premultiplied pixels over the grid and the part of it that may be painted."""

    __slots__ = ("bounds", "pixels")

    def __init__(self, pixels: np.ndarray, bounds: Bounds) -> None:
        self.pixels, self.bounds = pixels, bounds


def _clip(bounds: Bounds, other: Bounds) -> Bounds:
    left, top = max(bounds[0], other[0]), max(bounds[1], other[1])
    return left, top, max(left, min(bounds[2], other[2])), max(top, min(bounds[3], other[3]))


def _rounded(matrix: Matrix, rect: Rect) -> Bounds:
    left, top, right, bottom = matrix.mapRect(rect).roundOut()
    return int(left), int(top), int(right), int(bottom)


def _masked(pixels: np.ndarray, bounds: Bounds) -> np.ndarray:
    left, top, right, bottom = bounds
    kept = np.zeros_like(pixels)
    kept[top:bottom, left:right] = pixels[top:bottom, left:right]
    return kept


def _shift(pixels: np.ndarray, dx: int, dy: int, size: tuple[int, int]) -> np.ndarray:
    """The grid of *size* reading *pixels* moved by whole pixels; transparent where nothing lands."""
    width, height = size
    out = np.zeros((height, width, 4), np.float32)
    rows, columns = pixels.shape[:2]
    top, bottom = max(0, dy), min(height, rows + dy)
    left, right = max(0, dx), min(width, columns + dx)
    if top < bottom and left < right:
        out[top:bottom, left:right] = pixels[top - dy:bottom - dy, left - dx:right - dx]
    return out


def _moved(pixels: np.ndarray, dx: float, dy: float, size: tuple[int, int]) -> np.ndarray:
    """*pixels* moved by ``(dx, dy)`` rounded to whole pixels, as skia moves an offset filter's input."""
    return _shift(pixels, math.floor(dx + CENTER), math.floor(dy + CENTER), size)


def _nearest(pixels: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """*pixels* read at the pixel holding each point (pixel centers at whole numbers plus a half); transparent
    outside."""
    rows, columns = pixels.shape[:2]
    x, y = np.floor(xs).astype(np.intp), np.floor(ys).astype(np.intp)
    inside = (x >= 0) & (x < columns) & (y >= 0) & (y < rows)
    picked = pixels[np.clip(y, 0, rows - 1), np.clip(x, 0, columns - 1)]
    return np.where(inside[..., None], picked, 0.0).astype(np.float32)


class _Run:
    """One graph run over a grid of *size* pixels, *source* (premultiplied floats, maybe larger) at its top left."""

    def __init__(self, source: np.ndarray, size: tuple[int, int]) -> None:
        self.source, self.size = source, size
        rows, columns = source.shape[:2]
        self.grid: Bounds = (0, 0, size[0], size[1])
        self.source_bounds = _clip((0, 0, columns, rows), self.grid)
        self._done: dict[tuple[int, tuple[float, ...]], _Layer] = {}

    def layer(self, node: ImageFilter | None, matrix: Matrix) -> _Layer:
        """The result of *node* (None is the source) with lengths mapped to grid pixels by *matrix*."""
        if node is None:
            return _Layer(_shift(self.source, 0, 0, self.size), self.source_bounds)
        key = (id(node), tuple(matrix._values))
        found = self._done.get(key)
        if found is None:
            found = self._done[key] = getattr(self, "_" + node._kind)(node, matrix)
        return found

    def _input(self, node: ImageFilter, index: int, matrix: Matrix) -> _Layer:
        return self.layer(node._inputs[index], matrix)

    def _local(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        (local,) = node._args
        return self._input(node, 0, Matrix(matrix._values).preConcat(local))

    def _crop(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        (rect,) = node._args
        found = self._input(node, 0, matrix)
        bounds = _clip(found.bounds, (int(rect.fLeft), int(rect.fTop), int(rect.fRight), int(rect.fBottom)))
        return _Layer(_masked(found.pixels, bounds), bounds)

    def _color(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        (spec,) = node._args
        found = self._input(node, 0, matrix)
        pixels = apply_color_filter(spec, found.pixels)
        clear = apply_color_filter(spec, np.zeros((1, 1, 4), np.float32))
        return _Layer(pixels, self.grid if clear.any() else found.bounds)

    def _blur(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        from ....ops._filters._float_filter import gaussian

        sigma_x, sigma_y = (value * scale for value, scale in zip(node._args, _scales(matrix), strict=True))
        found = self._input(node, 0, matrix)
        pixels = np.clip(gaussian(gaussian(found.pixels, 1, sigma_x), 0, sigma_y), 0.0, None)
        reach_x, reach_y = math.ceil(3 * sigma_x), math.ceil(3 * sigma_y)
        left, top, right, bottom = found.bounds
        return _Layer(pixels.astype(np.float32), _clip((left - reach_x, top - reach_y, right + reach_x,
                                                        bottom + reach_y), self.grid))

    def _offset(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        dx, dy = node._args
        mapped_x, mapped_y = matrix[0] * dx + matrix[1] * dy, matrix[3] * dx + matrix[4] * dy
        source = node._inputs[0]
        if source is None:
            pixels, bounds = self.source, (0, 0, self.source.shape[1], self.source.shape[0])
        else:
            found = self._input(node, 0, matrix)
            pixels, bounds = found.pixels, found.bounds
        left, top, right, bottom = bounds
        step_x, step_y = math.floor(mapped_x + CENTER), math.floor(mapped_y + CENTER)
        moved = (left + step_x, top + step_y, right + step_x, bottom + step_y)
        return _Layer(_moved(pixels, mapped_x, mapped_y, self.size), _clip(moved, self.grid))

    def _tile(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        source_rect, target_rect = node._args
        found = self._input(node, 0, matrix)
        source, target = _rounded(matrix, source_rect), _rounded(matrix, target_rect)
        if source == target:
            bounds = _clip(found.bounds, _clip(target, self.grid))
            return _Layer(_masked(found.pixels, bounds), bounds)
        target = _clip(target, self.grid)
        left, top, right, bottom = target
        width, height = source[2] - source[0], source[3] - source[1]
        pixels = np.zeros_like(found.pixels)
        if width > 0 and height > 0 and left < right and top < bottom:
            xs = source[0] + np.mod(np.arange(left, right) - source[0], width)
            ys = source[1] + np.mod(np.arange(top, bottom) - source[1], height)
            inside = ((ys >= 0) & (ys < self.size[1]))[:, None] & ((xs >= 0) & (xs < self.size[0]))[None, :]
            picked = found.pixels[np.clip(ys, 0, self.size[1] - 1)][:, np.clip(xs, 0, self.size[0] - 1)]
            pixels[top:bottom, left:right] = np.where(inside[..., None], picked, 0.0)
        return _Layer(pixels, target)

    def _drawn(self, matrix: Matrix, crop: Rect | None, draw: Any) -> _Layer:
        """What *draw* paints on a canvas mapped by *matrix*, kept to *crop*."""
        from ._canvas import Surface

        bounds = self.grid if crop is None else _clip(_rounded(matrix, crop), self.grid)
        left, top, right, bottom = bounds
        if left >= right or top >= bottom:
            return _Layer(np.zeros((self.size[1], self.size[0], 4), np.float32), bounds)
        surface = Surface(*self.size)
        canvas = surface.getCanvas()
        canvas.clipRect(Rect(left, top, right, bottom))
        canvas.concat(matrix)
        draw(canvas)
        pixels = surface.makeImageSnapshot().premultiplied().astype(np.float32) / CHANNEL_MAX
        return _Layer(pixels, bounds)

    def _picture(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        picture, crop = node._args
        return self._drawn(matrix, crop, lambda canvas: canvas.drawPicture(picture))

    def _image(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        image, source, target, sampling = node._args

        def draw(canvas: Any) -> None:
            fit = Matrix.Translate(target.fLeft, target.fTop).preConcat(Matrix.Scale(
                target.width() / source.width(), target.height() / source.height())).preConcat(
                Matrix.Translate(-source.fLeft, -source.fTop))
            paint = Paint()
            paint.setShader(image.makeShader(TileMode.kClamp, TileMode.kClamp, sampling, fit))
            canvas.drawRect(target, paint)

        if source.isEmpty() or target.isEmpty():
            return _Layer(np.zeros((self.size[1], self.size[0], 4), np.float32), (0, 0, 0, 0))
        return self._drawn(matrix, target, draw)

    def _merge(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        pixels = np.zeros((self.size[1], self.size[0], 4), np.float32)
        for index in range(len(node._inputs)):
            pixels = blend(BlendMode.kSrcOver, self._input(node, index, matrix).pixels, pixels)
        return _Layer(pixels, self.grid)

    def _blend(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        (mode,) = node._args
        background, foreground = self._input(node, 0, matrix), self._input(node, 1, matrix)
        return _Layer(blend(mode, foreground.pixels, background.pixels), self.grid)

    def _arithmetic(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        k1, k2, k3, k4, enforce = node._args
        background, foreground = self._input(node, 0, matrix).pixels, self._input(node, 1, matrix).pixels
        pixels = np.clip(k1 * foreground * background + k2 * foreground + k3 * background + k4, 0.0, 1.0)
        if enforce:
            pixels[..., :3] = np.minimum(pixels[..., :3], pixels[..., 3:])
        return _Layer(pixels.astype(np.float32), self.grid)

    def _morphology(self, node: ImageFilter, matrix: Matrix, pick: Any) -> _Layer:
        found = self._input(node, 0, matrix)
        radii = [math.floor(value * scale + CENTER) for value, scale in zip(node._args, _scales(matrix), strict=True)]
        pixels = found.pixels
        for axis, radius in ((1, radii[0]), (0, radii[1])):
            if radius > 0:
                pad = [(0, 0)] * 3
                pad[axis] = (radius, radius)
                padded = np.pad(pixels, pad)
                length = pixels.shape[axis]
                result = np.take(padded, range(0, length), axis=axis)
                for step in range(1, 2 * radius + 1):
                    result = pick(result, np.take(padded, range(step, step + length), axis=axis))
                pixels = result
        left, top, right, bottom = found.bounds
        grown = (left - radii[0], top - radii[1], right + radii[0], bottom + radii[1])
        return _Layer(pixels, _clip(grown, self.grid) if pick is np.maximum else found.bounds)

    def _dilate(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        return self._morphology(node, matrix, np.maximum)

    def _erode(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        return self._morphology(node, matrix, np.minimum)

    def _displace(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        x_channel, y_channel, scale = node._args
        displacement = unpremultiply(self._input(node, 0, matrix).pixels)
        color = self._input(node, 1, matrix)
        rows, columns = displacement.shape[:2]
        ys, xs = np.mgrid[0:rows, 0:columns].astype(np.float32) + CENTER
        xs = xs + scale * matrix[0] * (displacement[..., x_channel] - CENTER)
        ys = ys + scale * matrix[4] * (displacement[..., y_channel] - CENTER)
        return _Layer(_nearest(color.pixels, xs, ys), self.grid)

    def _convolve(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        (columns, rows), kernel, gain, bias, (offset_x, offset_y), tile, alpha = node._args
        found = self._input(node, 0, matrix)
        source = found.pixels if alpha else unpremultiply(found.pixels)
        left, top, right, bottom = found.bounds
        height, width = self.size[1], self.size[0]
        total = np.zeros_like(source)
        if right > left and bottom > top:
            for j in range(rows):
                ys = _tiled(np.arange(height) + j - offset_y, top, bottom)
                for i in range(columns):
                    weight = kernel[j * columns + i]
                    if weight:
                        xs = _tiled(np.arange(width) + i - offset_x, left, right)
                        picked = source[np.clip(ys, 0, height - 1)][:, np.clip(xs, 0, width - 1)]
                        inside = ((ys >= 0)[:, None] & (xs >= 0)[None, :])[..., None]
                        total += weight * np.where(inside, picked, 0.0)
        total = total * gain + bias / CHANNEL_MAX
        if alpha:
            alphas = np.clip(total[..., 3:], 0.0, 1.0)
            colors = np.clip(total[..., :3], 0.0, alphas)
        else:
            alphas = found.pixels[..., 3:]
            colors = np.clip(total[..., :3], 0.0, 1.0) * alphas
        return _Layer(np.concatenate([colors, alphas], axis=-1).astype(np.float32), self.grid)

    def _light(self, node: ImageFilter, matrix: Matrix) -> _Layer:
        from ._lighting import light

        kind, *args = node._args
        found = self._input(node, 0, matrix)
        left, top, right, bottom = found.bounds
        pixels = np.zeros((self.size[1], self.size[0], 4), np.float32)
        if left < right and top < bottom:
            mapped = _light_arguments(kind, args, matrix)
            alpha = found.pixels[top:bottom, left:right, 3]
            pixels[top:bottom, left:right] = light(kind, tuple(mapped), alpha, (left, top))
        return _Layer(pixels, found.bounds)


def _tiled(indices: np.ndarray, start: int, stop: int) -> np.ndarray:
    """Grid indices inside ``start..stop``, -1 elsewhere: an input is transparent past its bounds, as skia reads a
    cropped input whatever the convolution's tile mode."""
    return np.where((indices >= start) & (indices < stop), indices, -1)


def _scales(matrix: Matrix) -> tuple[float, float]:
    return math.hypot(matrix[0], matrix[3]), math.hypot(matrix[1], matrix[4])


def _light_arguments(kind: str, args: list[Any], matrix: Matrix) -> list[Any]:
    """Light positions mapped to grid pixels, directions turned, and heights (the surface scale too) scaled by
    *matrix*'s mean scale."""
    scale = math.sqrt(abs(matrix[0] * matrix[4] - matrix[1] * matrix[3]))

    def place(point: tuple[float, float, float]) -> tuple[float, float, float]:
        mapped = matrix.mapXY(point[0], point[1])
        return mapped.fX, mapped.fY, point[2] * scale

    surface = SURFACE_SCALE_INDEX[kind.split("_")[0]]
    args = [*args[:surface], args[surface] * scale, *args[surface + 1:]]
    if kind.startswith("distant"):
        x, y, z = args[0]
        return [(matrix[0] * x + matrix[1] * y, matrix[3] * x + matrix[4] * y, z * scale), *args[1:]]
    if kind.startswith("point"):
        return [place(args[0]), *args[1:]]
    return [place(args[0]), place(args[1]), *args[2:]]


def _resampled(pixels: np.ndarray, mapping: Matrix, size: tuple[int, int]) -> np.ndarray:
    """A grid of *size* reading *pixels* where *mapping* takes each pixel's center, blended between pixels."""
    rows, columns = pixels.shape[:2]
    ys, xs = np.mgrid[0:size[1], 0:size[0]].astype(np.float32) + CENTER
    a, b, c, d, e, f = (mapping[index] for index in (0, 1, 2, 3, 4, 5))
    sx, sy = a * xs + b * ys + c - CENTER, d * xs + e * ys + f - CENTER
    x0, y0 = np.floor(sx).astype(np.intp), np.floor(sy).astype(np.intp)
    fx, fy = (sx - x0)[..., None], (sy - y0)[..., None]
    out = np.zeros((size[1], size[0], 4), np.float32)
    for step_x, weight_x in ((0, 1 - fx), (1, fx)):
        for step_y, weight_y in ((0, 1 - fy), (1, fy)):
            x, y = x0 + step_x, y0 + step_y
            inside = (x >= 0) & (x < columns) & (y >= 0) & (y < rows)
            picked = pixels[np.clip(y, 0, rows - 1), np.clip(x, 0, columns - 1)]
            out += np.where(inside[..., None], picked, 0.0) * weight_x * weight_y
    return out


def _turned(node: ImageFilter, local: Matrix, source: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """The graph under a turned or skewed *local* matrix, run upright at the matrix's mean scale and turned after."""
    scale = math.sqrt(abs(local[0] * local[4] - local[1] * local[3])) or 1.0
    inverse = Matrix()
    if not local.invert(inverse):
        return np.zeros((size[1], size[0], 4), np.float32)
    area = inverse.mapRect(Rect(0, 0, size[0], size[1]))
    upright = Matrix.Scale(scale, scale).postConcat(Matrix.Translate(
        -math.floor(area.fLeft * scale), -math.floor(area.fTop * scale)))
    grid = upright.mapRect(area).roundOut()
    columns, rows = int(grid.fRight), int(grid.fBottom)
    to_device = Matrix(local._values).preConcat(_inverse(upright))
    upright_source = _resampled(source, to_device, (columns, rows))
    filtered = _Run(upright_source, (columns, rows)).layer(node, upright).pixels
    return _resampled(filtered, Matrix(upright._values).preConcat(inverse), size)


def _inverse(matrix: Matrix) -> Matrix:
    inverse = Matrix()
    matrix.invert(inverse)
    return inverse


def run_filter(node: ImageFilter, source: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """The graph *node* applied to *source* (premultiplied floats), over the top-left *size* of it.

    A graph placed by a turned or skewed matrix runs upright at that matrix's scale and is turned after, as skia
    runs filters it cannot run in a turned space.

    Parameters
    ----------
    node : ImageFilter
        The graph; ``None`` inputs read *source*.
    source : numpy.ndarray
        Premultiplied ``float32`` RGBA, maybe larger than *size*: offsets of the source read all of it.
    size : tuple of (int, int)
        The columns and rows of the result.

    Returns
    -------
    numpy.ndarray
        The premultiplied result.
    """
    if node._kind == "local" and (node._args[0][1] or node._args[0][3]):
        return _turned(node._inputs[0], node._args[0], source, size)  # type: ignore[arg-type]
    return _Run(source, size).layer(node, Matrix()).pixels
