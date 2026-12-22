"""
``skia.Surface``, ``skia.Canvas``, ``skia.PictureRecorder`` and ``skia.Picture`` over CanvasKit's: each call draws
through the adapter right away, and the canvas tracks its matrix and clips in Python. A picture keeps the canvas
calls made while recording and makes them again on the canvas it is drawn onto.

A layer saved with an image filter draws onto a surface of its own, which is filtered in numpy and drawn back on
restore.
"""

from __future__ import annotations

import enum
import functools
import weakref
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, NamedTuple

import numpy as np

from ._blob import TextBlob
from ._measure import StrokeRec
from ._paint import Color4f, Paint, SamplingOptions, _rgba
from ._path import Path
from ._pixels import AlphaType, ColorType, Image, ImageInfo
from ._support import Partial, adapter, unsupported
from ._text import Font
from ._values import IRect, Matrix, Rect

if TYPE_CHECKING:
    from ._image_filters import ImageFilter

__all__ = ["Canvas", "ClipOp", "Picture", "PictureRecorder", "Surface"]


class ClipOp(enum.IntEnum):
    """Whether a clip keeps the inside or the outside of a shape."""

    kDifference = 0
    kIntersect = 1


def _edges(rect: Rect | Iterable[float]) -> tuple[float, float, float, float]:
    left, top, right, bottom = (float(value) for value in rect)
    return left, top, right, bottom


def _clip_arguments(op: Any, antialias: bool) -> tuple[bool, bool]:
    """``(intersect, antialias)`` from skia's ``(op, doAntiAlias)`` or ``(doAntiAlias,)`` overloads."""
    if isinstance(op, bool):
        return True, op
    return int(op) == ClipOp.kIntersect, bool(antialias)


class _Clip(NamedTuple):
    """One clip as made, to make again on a filtered layer's own surface."""

    shape: Path | tuple[float, float, float, float]
    intersect: bool
    antialias: bool
    matrix: Matrix


class _FilterLayer(NamedTuple):
    """A layer saved with an image filter: where it is drawn back, its own surface, filter, paint and matrix."""

    handle: Any
    surface: Surface
    filter: ImageFilter
    paint: Paint
    matrix: Matrix


class Canvas(Partial):
    """Draws onto a surface or into a picture, as ``skia.Canvas``."""

    __slots__ = ("_bounds", "_clips", "_color", "_handle", "_height", "_layers", "_matrices", "_owner", "_width")

    def __init__(self, handle: Any, owner: Any, width: int, height: int,
                 color: ColorType = ColorType.kRGBA_8888_ColorType) -> None:
        self._handle, self._owner = handle, owner
        self._width, self._height, self._color = width, height, color
        self._matrices: list[Matrix] = [Matrix()]
        self._bounds: list[Rect] = [Rect(0, 0, width, height)]
        self._clips: list[list[_Clip]] = [[]]
        self._layers: dict[int, _FilterLayer] = {}

    def _drawer(self) -> Any:
        """What the drawing calls go to."""
        return adapter()

    def imageInfo(self) -> ImageInfo:
        """The size and storage of what is drawn onto."""
        return ImageInfo(self._width, self._height, self._color, AlphaType.kPremul_AlphaType)

    def getDeviceClipBounds(self) -> IRect:
        """The pixels the clip may leave drawable, rounded out; empty when none."""
        found = Rect(*self._bounds[-1])
        if not found.intersect(Rect(0, 0, self._width, self._height)):
            return IRect()
        return found.roundOut()

    def _push(self) -> int:
        self._matrices.append(Matrix(self._matrices[-1]._values))
        self._bounds.append(Rect(*self._bounds[-1]))
        self._clips.append(list(self._clips[-1]))
        return len(self._matrices) - 1

    def _clipped(self, shape: Path | tuple[float, float, float, float], intersect: bool, antialias: bool) -> None:
        """Keep the clip to replay it, and narrow the clip bounds for one that keeps the inside."""
        matrix = Matrix(self._matrices[-1]._values)
        self._clips[-1].append(_Clip(shape, intersect, antialias, matrix))
        if intersect:
            edges = Rect(*shape) if isinstance(shape, tuple) else shape.getBounds()
            if not self._bounds[-1].intersect(matrix.mapRect(edges)):
                self._bounds[-1] = Rect()

    def getSaveCount(self) -> int:
        """How many states are saved, plus one."""
        return len(self._matrices)

    def save(self) -> int:
        """Push the matrix and clip; returns the count before."""
        self._drawer().save(self._handle)
        return self._push()

    def saveLayer(self, bounds: Rect | None = None, paint: Paint | None = None) -> int:
        """Draw into a layer composited with *paint* on restore; returns the count before.

        A paint with an image filter draws the layer onto its own surface, filtered on restore.
        """
        if paint is not None and (filter := paint.getImageFilter()) is not None:
            return self._save_filtered(filter, paint)
        self._drawer().save_layer(self._handle, None if paint is None else paint.spec(),
                             None if bounds is None else _edges(bounds))
        return self._push()

    def _save_filtered(self, filter: ImageFilter, paint: Paint) -> int:
        made = adapter()
        made.save(self._handle)
        matrix = Matrix(self._matrices[-1]._values)
        surface = Surface(self._width, self._height)
        layer = _FilterLayer(self._handle, surface, filter, Paint(paint), matrix)
        self._handle = surface.getCanvas()._handle
        placed = Matrix()
        for clip in self._clips[-1]:
            self._move(placed, clip.matrix)
            placed = clip.matrix
            if isinstance(clip.shape, tuple):
                made.clip_rect(self._handle, clip.shape, clip.intersect, clip.antialias)
            else:
                made.clip_path(self._handle, clip.shape, clip.intersect, clip.antialias)
        self._move(placed, matrix)
        count = self._push()
        self._layers[count] = layer
        return count

    def _move(self, current: Matrix, wanted: Matrix) -> None:
        """Change the handle's matrix from *current* to *wanted*."""
        inverse = Matrix()
        if not current.invert(inverse):
            raise unsupported("Canvas.saveLayer with an image filter after a matrix without an inverse")
        self._drawer().concat(self._handle, tuple(inverse.preConcat(wanted)._values))

    def restore(self) -> None:
        """Pop the last save or layer; nothing when there is none."""
        if len(self._matrices) <= 1:
            return
        layer = self._layers.pop(len(self._matrices) - 1, None)
        if layer is not None:
            self._restore_filtered(layer)
        self._drawer().restore(self._handle)
        self._matrices.pop()
        self._bounds.pop()
        self._clips.pop()

    def _restore_filtered(self, layer: _FilterLayer) -> None:
        """Filter the layer's surface in the layer's matrix and draw it back where the layer was saved."""
        from ._image_filters import run_filter

        filtered = run_filter(layer.filter.makeWithLocalMatrix(layer.matrix),
                              layer.surface.makeImageSnapshot().floats(), (self._width, self._height))
        self._handle = layer.handle
        self._move(layer.matrix, Matrix())
        image = Image(np.ascontiguousarray(filtered), AlphaType.kPremul_AlphaType)
        composite = Paint(layer.paint)
        composite.setImageFilter(None)
        self._drawer().draw_image(self._handle, image, 0.0, 0.0, True, composite.spec())

    def restoreToCount(self, count: int) -> None:
        """Restore until *count* states are saved."""
        while len(self._matrices) > max(int(count), 1):
            self.restore()

    def getTotalMatrix(self) -> Matrix:
        """The current matrix."""
        return Matrix(self._matrices[-1]._values)

    def concat(self, matrix: Matrix) -> None:
        """Apply *matrix* before the current matrix."""
        self._drawer().concat(self._handle, tuple(matrix._values))
        self._matrices[-1].preConcat(matrix)

    def setMatrix(self, matrix: Matrix) -> None:
        """Make *matrix* the current matrix."""
        inverse = Matrix()
        if not self._matrices[-1].invert(inverse):
            raise unsupported("Canvas.setMatrix after a matrix without an inverse")
        self.concat(inverse.preConcat(matrix))
        self._matrices[-1] = Matrix(matrix._values)

    def resetMatrix(self) -> None:
        """Make the identity the current matrix."""
        self.setMatrix(Matrix())

    def translate(self, dx: float, dy: float) -> None:
        """Move what is drawn by ``(dx, dy)``."""
        self.concat(Matrix.Translate(dx, dy))

    def scale(self, sx: float, sy: float | None = None) -> None:
        """Scale what is drawn."""
        self.concat(Matrix.Scale(sx, sx if sy is None else sy))

    def rotate(self, degrees: float) -> None:
        """Turn what is drawn by *degrees* about the origin."""
        self.concat(Matrix.RotateDeg(degrees))

    def clipPath(self, path: Path, op: Any = ClipOp.kIntersect, doAntiAlias: bool = False) -> None:
        """Clip to the area of *path*."""
        intersect, antialias = _clip_arguments(op, doAntiAlias)
        self._drawer().clip_path(self._handle, path, intersect, antialias)
        self._clipped(Path(path), intersect, antialias)

    def clipRect(self, rect: Rect, op: Any = ClipOp.kIntersect, doAntiAlias: bool = False) -> None:
        """Clip to *rect*."""
        intersect, antialias = _clip_arguments(op, doAntiAlias)
        self._drawer().clip_rect(self._handle, _edges(rect), intersect, antialias)
        self._clipped(_edges(rect), intersect, antialias)

    def clear(self, color: int | Color4f = 0) -> None:
        """Replace every pixel in the clip with *color*."""
        self._drawer().clear(self._handle, _rgba(color))

    def drawColor(self, color: int | Color4f) -> None:
        """Fill the clip with *color*."""
        self.drawPaint(Paint(Color4f=Color4f(*_rgba(color))))

    def drawPaint(self, paint: Paint) -> None:
        """Fill the clip with *paint*."""
        self._drawer().draw_paint(self._handle, paint.spec())

    def drawPath(self, path: Path, paint: Paint) -> None:
        """Draw *path*, changed by the paint's path effect first."""
        effect = paint.getPathEffect()
        if effect is not None:
            record = StrokeRec(StrokeRec.kFill_InitStyle)
            if paint.getStyle() == Paint.kStroke_Style:
                record.setStrokeStyle(paint.getStrokeWidth())
            changed = Path()
            if effect.filterPath(changed, path, record):
                path = changed
        self._drawer().draw_path(self._handle, path, paint.spec())

    def drawRect(self, rect: Rect, paint: Paint) -> None:
        """Draw *rect*."""
        self._drawer().draw_rect(self._handle, _edges(rect), paint.spec())

    def drawImage(self, image: Image, left: float, top: float, options: SamplingOptions | None = None,
                  paint: Paint | None = None) -> None:
        """Draw *image* with its top left at ``(left, top)``."""
        nearest = options is None or options.nearest
        self._drawer().draw_image(self._handle, image, float(left), float(top), nearest,
                             None if paint is None else paint.spec())

    def drawTextBlob(self, blob: TextBlob | None, x: float, y: float, paint: Paint) -> None:
        """Draw *blob* moved by ``(x, y)``."""
        if blob is None:
            return
        spec = paint.spec()
        for run in blob._runs:
            transforms = list(run.transforms)
            transforms[2::4] = [value + x for value in transforms[2::4]]
            transforms[3::4] = [value + y for value in transforms[3::4]]
            self._drawer().draw_glyphs(self._handle, run.font.spec(), run.glyphs, transforms, spec)

    def drawString(self, text: str, x: float, y: float, font: Font, paint: Paint) -> None:
        """Draw *text* in *font* with its baseline starting at ``(x, y)``."""
        self.drawTextBlob(TextBlob.MakeFromText(text, font), x, y, paint)

    def drawPicture(self, picture: Picture, matrix: Matrix | None = None, paint: Paint | None = None) -> None:
        """Play *picture* back, mapped by *matrix* and composited with *paint*."""
        wrapped = matrix is not None or paint is not None
        if paint is not None:
            self.saveLayer(None, paint)
        elif wrapped:
            self.save()
        if matrix is not None:
            self.concat(matrix)
        picture._play(self)
        if wrapped:
            self.restore()


class Surface(Partial):
    """A raster surface, as ``skia.Surface``: CanvasKit's CPU surface."""

    __slots__ = ("__weakref__", "_canvas", "_handle", "_height", "_width")

    def __init__(self, width: int, height: int) -> None:
        self._width, self._height = int(width), int(height)
        made = adapter()
        self._handle = made.make_surface(self._width, self._height)
        weakref.finalize(self, made.release, self._handle)
        self._canvas = Canvas(made.surface_canvas(self._handle), self, self._width, self._height)

    @classmethod
    def MakeRaster(cls, imageInfo: ImageInfo) -> Surface:
        """A surface of the size *imageInfo* gives; a half-float one is drawn in 8 bits, as CanvasKit's surfaces are,
        and reports half floats."""
        kind = imageInfo.colorType()
        if kind not in (ColorType.kRGBA_8888_ColorType, ColorType.kRGBA_F16_ColorType):
            raise unsupported(f"Surface.MakeRaster with {kind.name}")
        surface = cls(imageInfo.width(), imageInfo.height())
        surface._canvas._color = kind
        return surface

    def width(self) -> int:
        """Columns."""
        return self._width

    def height(self) -> int:
        """Rows."""
        return self._height

    def imageInfo(self) -> ImageInfo:
        """The size and storage."""
        return self._canvas.imageInfo()

    def getCanvas(self) -> Canvas:
        """The canvas drawing onto this surface."""
        return self._canvas

    def makeImageSnapshot(self) -> Image:
        """What is drawn so far, as an image."""
        return Image(adapter().snapshot(self._handle, self._width, self._height), AlphaType.kPremul_AlphaType)


class _Discard:
    """Takes any drawing call and does nothing."""

    def __getattr__(self, name: str) -> Any:
        return _ignore


def _ignore(*args: Any) -> None:
    """Nothing."""


DISCARD = _Discard()
"""Where a recording canvas's own drawing calls go: they are kept as calls instead."""

RECORDED = ("save", "saveLayer", "restore", "concat", "clipPath", "clipRect", "clear", "drawPaint", "drawPath",
            "drawRect", "drawImage", "drawTextBlob", "drawPicture")
"""The canvas calls a picture keeps; the others are made of these."""


def _kept(value: Any) -> Any:
    """*value*, copied when it can change after it is recorded."""
    if isinstance(value, Paint):
        return Paint(value)
    if isinstance(value, Path):
        return Path(value)
    if isinstance(value, Matrix):
        return Matrix(value._values)
    if isinstance(value, Rect):
        return Rect(*value)
    return value


class _Call(NamedTuple):
    """One recorded canvas call."""

    name: str
    args: tuple[Any, ...]
    kwargs: dict[str, Any]


class _Recording(Canvas):
    """A canvas that keeps each call for a :class:`Picture` instead of drawing; it tracks its matrix and clips."""

    __slots__ = ("_calls", "_depth")

    def __init__(self, owner: PictureRecorder, width: int, height: int) -> None:
        super().__init__(None, owner, width, height, ColorType.kUnknown_ColorType)
        self._calls: list[_Call] = []
        self._depth = 0

    def _drawer(self) -> Any:
        return DISCARD

    def _save_filtered(self, filter: ImageFilter, paint: Paint) -> int:
        return self._push()


def _recorded(name: str) -> Any:
    method = getattr(Canvas, name)

    @functools.wraps(method)
    def recorded(self: _Recording, *args: Any, **kwargs: Any) -> Any:
        if self._depth == 0:
            self._calls.append(_Call(name, tuple(_kept(value) for value in args),
                                     {key: _kept(value) for key, value in kwargs.items()}))
        self._depth += 1
        try:
            return method(self, *args, **kwargs)
        finally:
            self._depth -= 1

    return recorded


for _name in RECORDED:
    setattr(_Recording, _name, _recorded(_name))


class Picture(Partial):
    """Recorded drawing, as ``skia.Picture``: the canvas calls, made again on each canvas it is drawn onto."""

    __slots__ = ("_bounds", "_calls")

    def __init__(self, calls: list[_Call], bounds: Rect) -> None:
        self._calls, self._bounds = calls, bounds

    def cullRect(self) -> Rect:
        """The bounds it was recorded with."""
        return Rect(*self._bounds)

    def _play(self, canvas: Canvas) -> None:
        """Make the calls on *canvas*, then undo the saves they leave."""
        count = canvas.getSaveCount()
        for call in self._calls:
            if call.name == "restore" and canvas.getSaveCount() <= count:
                continue
            getattr(canvas, call.name)(*call.args, **call.kwargs)
        canvas.restoreToCount(count)


class PictureRecorder(Partial):
    """Records drawing into a :class:`Picture`, as ``skia.PictureRecorder``."""

    __slots__ = ("_bounds", "_recording")

    def __init__(self) -> None:
        self._recording: _Recording | None = None
        self._bounds = Rect()

    def beginRecording(self, bounds: Rect | float, height: float | None = None) -> Canvas:
        """Start recording within *bounds* (or a width and height)."""
        self._bounds = Rect(*_edges(bounds)) if isinstance(bounds, Rect) else Rect(0, 0, bounds, height or 0.0)
        self._recording = _Recording(self, round(self._bounds.width()), round(self._bounds.height()))
        return self._recording

    def finishRecordingAsPicture(self) -> Picture:
        """The drawing recorded since :meth:`beginRecording`."""
        if self._recording is None:
            raise ValueError("beginRecording was not called")
        recording, self._recording = self._recording, None
        return Picture(recording._calls, self._bounds)
