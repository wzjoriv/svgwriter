"""
``skia.Surface``, ``skia.Canvas``, ``skia.PictureRecorder`` and ``skia.Picture`` over CanvasKit's: each call draws
through the adapter right away, and the canvas tracks its matrix in Python.
"""

from __future__ import annotations

import enum
import weakref
from collections.abc import Iterable
from typing import Any

from ._blob import TextBlob
from ._measure import StrokeRec
from ._paint import Color4f, Paint, SamplingOptions, _rgba
from ._path import Path
from ._pixels import AlphaType, ColorType, Image, ImageInfo
from ._support import Partial, adapter, unsupported
from ._text import Font
from ._values import Matrix, Rect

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


class Canvas(Partial):
    """Draws onto a surface or into a picture, as ``skia.Canvas``."""

    __slots__ = ("_handle", "_height", "_matrices", "_owner", "_width")

    def __init__(self, handle: Any, owner: Any, width: int, height: int) -> None:
        self._handle, self._owner = handle, owner
        self._width, self._height = width, height
        self._matrices: list[Matrix] = [Matrix()]

    def imageInfo(self) -> ImageInfo:
        """The size of what is drawn onto."""
        return ImageInfo(self._width, self._height, ColorType.kRGBA_8888_ColorType, AlphaType.kPremul_AlphaType)

    def getSaveCount(self) -> int:
        """How many states are saved, plus one."""
        return len(self._matrices)

    def save(self) -> int:
        """Push the matrix and clip; returns the count before."""
        adapter().save(self._handle)
        self._matrices.append(Matrix(self._matrices[-1]._values))
        return len(self._matrices) - 1

    def saveLayer(self, bounds: Rect | None = None, paint: Paint | None = None) -> int:
        """Draw into a layer composited with *paint* on restore; returns the count before."""
        adapter().save_layer(self._handle, None if paint is None else paint.spec(),
                             None if bounds is None else _edges(bounds))
        self._matrices.append(Matrix(self._matrices[-1]._values))
        return len(self._matrices) - 1

    def restore(self) -> None:
        """Pop the last save or layer; nothing when there is none."""
        if len(self._matrices) > 1:
            adapter().restore(self._handle)
            self._matrices.pop()

    def restoreToCount(self, count: int) -> None:
        """Restore until *count* states are saved."""
        while len(self._matrices) > max(int(count), 1):
            self.restore()

    def getTotalMatrix(self) -> Matrix:
        """The current matrix."""
        return Matrix(self._matrices[-1]._values)

    def concat(self, matrix: Matrix) -> None:
        """Apply *matrix* before the current matrix."""
        adapter().concat(self._handle, tuple(matrix._values))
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
        adapter().clip_path(self._handle, path, intersect, antialias)

    def clipRect(self, rect: Rect, op: Any = ClipOp.kIntersect, doAntiAlias: bool = False) -> None:
        """Clip to *rect*."""
        intersect, antialias = _clip_arguments(op, doAntiAlias)
        adapter().clip_rect(self._handle, _edges(rect), intersect, antialias)

    def clear(self, color: int | Color4f = 0) -> None:
        """Replace every pixel in the clip with *color*."""
        adapter().clear(self._handle, _rgba(color))

    def drawColor(self, color: int | Color4f) -> None:
        """Fill the clip with *color*."""
        self.drawPaint(Paint(Color4f=Color4f(*_rgba(color))))

    def drawPaint(self, paint: Paint) -> None:
        """Fill the clip with *paint*."""
        adapter().draw_paint(self._handle, paint.spec())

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
        adapter().draw_path(self._handle, path, paint.spec())

    def drawRect(self, rect: Rect, paint: Paint) -> None:
        """Draw *rect*."""
        adapter().draw_rect(self._handle, _edges(rect), paint.spec())

    def drawImage(self, image: Image, left: float, top: float, options: SamplingOptions | None = None,
                  paint: Paint | None = None) -> None:
        """Draw *image* with its top left at ``(left, top)``."""
        nearest = options is None or options.nearest
        adapter().draw_image(self._handle, image, float(left), float(top), nearest,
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
            adapter().draw_glyphs(self._handle, run.font.spec(), run.glyphs, transforms, spec)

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
        adapter().draw_picture(self._handle, picture._handle)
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
        """A surface of the size *imageInfo* gives; 8-bit RGBA only."""
        if imageInfo.colorType() != ColorType.kRGBA_8888_ColorType:
            raise unsupported(f"Surface.MakeRaster with {imageInfo.colorType().name}")
        return cls(imageInfo.width(), imageInfo.height())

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


class Picture(Partial):
    """Recorded drawing, as ``skia.Picture``."""

    __slots__ = ("__weakref__", "_bounds", "_handle")

    def __init__(self, handle: Any, bounds: Rect) -> None:
        self._handle, self._bounds = handle, bounds
        weakref.finalize(self, adapter().release, handle)

    def cullRect(self) -> Rect:
        """The bounds it was recorded with."""
        return Rect(*self._bounds)


class PictureRecorder(Partial):
    """Records drawing into a :class:`Picture`, as ``skia.PictureRecorder``."""

    __slots__ = ("_bounds", "_recorder")

    def __init__(self) -> None:
        self._recorder: Any = None
        self._bounds = Rect()

    def beginRecording(self, bounds: Rect | float, height: float | None = None) -> Canvas:
        """Start recording within *bounds* (or a width and height)."""
        self._bounds = Rect(*_edges(bounds)) if isinstance(bounds, Rect) else Rect(0, 0, bounds, height or 0.0)
        self._recorder, canvas = adapter().record(_edges(self._bounds))
        width, tall = round(self._bounds.width()), round(self._bounds.height())
        return Canvas(canvas, self, width, tall)

    def finishRecordingAsPicture(self) -> Picture:
        """The drawing recorded since :meth:`beginRecording`."""
        if self._recorder is None:
            raise ValueError("beginRecording was not called")
        recorder, self._recorder = self._recorder, None
        return Picture(adapter().finish(recorder), self._bounds)
