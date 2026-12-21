"""
``skia.PathMeasure`` over CanvasKit's contour measures, and stroking: ``skia.StrokeRec`` and a stroke-only Paint.
"""

from __future__ import annotations

import enum
from typing import Any, Final

from ._adapter import Contour
from ._path import Path
from ._support import Partial, adapter, unsupported
from ._values import Matrix, Point

__all__ = ["Paint", "PathMeasure", "StrokeRec"]

DEFAULT_MITER: Final = 4.0


class PathMeasure(Partial):
    """Lengths, points and pieces along each contour of a path, as ``skia.PathMeasure``."""

    __slots__ = ("_contours", "_index")

    def __init__(self, path: Path | None = None, forceClosed: bool = False, resScale: float = 1.0) -> None:
        self._contours: list[Contour] = []
        self._index = 0
        if path is not None:
            self.setPath(path, forceClosed, resScale)

    def setPath(self, path: Path, forceClosed: bool, resScale: float = 1.0) -> None:
        """Measure *path* from its first contour with a length."""
        self._contours = adapter().contours(path._shape(), bool(forceClosed), float(resScale)) if path._verbs else []
        self._index = 0

    def _contour(self) -> Contour | None:
        return self._contours[self._index] if self._index < len(self._contours) else None

    def getLength(self) -> float:
        """The length of the current contour, 0 when there is none."""
        contour = self._contour()
        return contour.length() if contour is not None else 0.0

    def isClosed(self) -> bool:
        """Whether the current contour is closed."""
        contour = self._contour()
        return contour is not None and contour.is_closed()

    def nextContour(self) -> bool:
        """Move to the next contour with a length; False when there is none."""
        self._index += 1
        return self._index < len(self._contours)

    def getPosTan(self, distance: float) -> tuple[Point, Point] | None:
        """The point and unit tangent *distance* along the contour, clamped to it; None without a contour."""
        contour = self._contour()
        if contour is None:
            return None
        x, y, tx, ty = contour.pos_tan(float(distance))
        return Point(x, y), Point(tx, ty)

    def getMatrix(self, distance: float) -> Matrix | None:
        """The matrix turning the x axis along the tangent at *distance* and moving the origin onto the point."""
        found = self.getPosTan(distance)
        if found is None:
            return None
        (x, y), (cos, sin) = found
        return Matrix((cos, -sin, x, sin, cos, y, 0, 0, 1))

    def getSegment(self, startD: float, stopD: float, dst: Path, startWithMoveTo: bool) -> bool:
        """Replace *dst* with the piece from *startD* to *stopD*; False, leaving *dst*, when there is none.

        Without *startWithMoveTo* the piece starts at the origin, as with skia-python.
        """
        start, stop = max(float(startD), 0.0), min(float(stopD), self.getLength())
        if self._contour() is None or not start <= stop:
            return False
        dst.reset()
        return self.append_segment(start, stop, dst, startWithMoveTo)

    def append_segment(self, start: float, stop: float, dst: Path, move: bool) -> bool:
        """Add the piece from *start* to *stop* to the end of *dst*, joined to it unless *move*, as skia's effects."""
        contour = self._contour()
        if contour is None:
            return False
        start, stop = max(start, 0.0), min(stop, contour.length())
        if not start <= stop:
            return False
        dst._append_commands(contour.segment(start, stop), skip_move=not move)
        return True


class _InitStyle(enum.IntEnum):
    kHairline_InitStyle = 0
    kFill_InitStyle = 1


class _Style(enum.IntEnum):
    kHairline_Style = 0
    kFill_Style = 1
    kStroke_Style = 2
    kStrokeAndFill_Style = 3


class _Cap(enum.IntEnum):
    kButt_Cap = 0
    kRound_Cap = 1
    kSquare_Cap = 2


class _Join(enum.IntEnum):
    kMiter_Join = 0
    kRound_Join = 1
    kBevel_Join = 2


class _PaintStyle(enum.IntEnum):
    kFill_Style = 0
    kStroke_Style = 1
    kStrokeAndFill_Style = 2


class StrokeRec(Partial):
    """How a path is stroked, as ``skia.StrokeRec``."""

    __slots__ = ("_cap", "_join", "_miter", "_precision", "_style", "_width")

    InitStyle = _InitStyle
    Style = _Style
    kHairline_InitStyle = _InitStyle.kHairline_InitStyle
    kFill_InitStyle = _InitStyle.kFill_InitStyle

    def __init__(self, style: _InitStyle) -> None:
        self._style = _Style.kHairline_Style if style == _InitStyle.kHairline_InitStyle else _Style.kFill_Style
        self._width = 0.0
        self._cap, self._join, self._miter, self._precision = _Cap.kButt_Cap, _Join.kMiter_Join, DEFAULT_MITER, 1.0

    def getStyle(self) -> _Style:
        """The style."""
        return self._style

    def isFillStyle(self) -> bool:
        """Whether the path is filled rather than stroked."""
        return self._style == _Style.kFill_Style

    def isHairlineStyle(self) -> bool:
        """Whether the path is stroked one pixel wide."""
        return self._style == _Style.kHairline_Style

    def getWidth(self) -> float:
        """The stroke width; 0 for a hairline."""
        return self._width

    def getResScale(self) -> float:
        """The precision curves are stroked at."""
        return self._precision

    def setResScale(self, scale: float) -> None:
        """Stroke curves at *scale* times the precision."""
        self._precision = float(scale)

    def setFillStyle(self) -> None:
        """Fill instead of stroking."""
        self._style, self._width = _Style.kFill_Style, 0.0

    def setHairlineStyle(self) -> None:
        """Stroke one pixel wide."""
        self._style, self._width = _Style.kHairline_Style, 0.0

    def setStrokeStyle(self, width: float, strokeAndFill: bool = False) -> None:
        """Stroke *width* wide; a width of 0 is a hairline."""
        if strokeAndFill:
            raise unsupported("StrokeRec stroke-and-fill")
        self._width = float(width)
        self._style = _Style.kStroke_Style if width > 0 else _Style.kHairline_Style

    def setStrokeParams(self, cap: _Cap, join: _Join, miterLimit: float) -> None:
        """Set the cap, join and miter limit."""
        self._cap, self._join, self._miter = _Cap(int(cap)), _Join(int(join)), float(miterLimit)

    def applyToPath(self, dst: Path, src: Path) -> bool:
        """Write the stroke outline of *src* into *dst*; False, leaving *dst*, when nothing is stroked."""
        if self._style != _Style.kStroke_Style:
            return False
        outline = adapter().stroke(src._shape(), self._width, int(self._cap), int(self._join), self._miter,
                                   self._precision)
        if outline is None:
            return False
        dst.reset()
        dst._append_commands(outline)
        return True


class Paint(Partial):
    """The stroke settings of ``skia.Paint`` and ``getFillPath``; color and drawing come later."""

    __slots__ = ("_cap", "_join", "_miter", "_style", "_width")

    Style = _PaintStyle
    Cap = _Cap
    Join = _Join
    kFill_Style = _PaintStyle.kFill_Style
    kStroke_Style = _PaintStyle.kStroke_Style
    kStrokeAndFill_Style = _PaintStyle.kStrokeAndFill_Style
    kButt_Cap, kRound_Cap, kSquare_Cap = _Cap
    kMiter_Join, kRound_Join, kBevel_Join = _Join

    _SETTINGS: Final = {"Style": "_style", "StrokeWidth": "_width", "StrokeCap": "_cap", "StrokeJoin": "_join",
                        "StrokeMiter": "_miter"}

    def __init__(self, **settings: Any) -> None:
        self._style, self._width, self._cap = _PaintStyle.kFill_Style, 0.0, _Cap.kButt_Cap
        self._join, self._miter = _Join.kMiter_Join, DEFAULT_MITER
        for name, value in settings.items():
            if name not in self._SETTINGS:
                raise unsupported(f"Paint({name}=...)")
            setattr(self, self._SETTINGS[name], value)

    def getFillPath(self, src: Path, dst: Path, cullRect: Any = None, resScale: float = 1.0) -> bool:
        """Write the area this paint covers drawing *src* into *dst*; False for a hairline, which covers none."""
        if self._style == _PaintStyle.kStrokeAndFill_Style:
            raise unsupported("Paint.getFillPath with stroke-and-fill")
        record = StrokeRec(StrokeRec.kFill_InitStyle)
        record.setResScale(resScale)
        if self._style == _PaintStyle.kStroke_Style:
            record.setStrokeStyle(self._width)
            record.setStrokeParams(self._cap, self._join, self._miter)
        if record.applyToPath(dst, src):
            return True
        dst.reset()
        dst.addPath(src)
        dst.setFillType(src.getFillType())
        return not record.isHairlineStyle()
