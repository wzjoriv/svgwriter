"""
The adapter over CanvasKit itself, reached through ``pyodide.ffi``; every JavaScript object made is deleted.
"""

from __future__ import annotations

import importlib
import weakref
from typing import Any, Final

from ._adapter import Commands, Shape
from ._js_draw import JsDrawing
from ._js_text import JsText
from ._support import FFI_MODULE, JS_MODULE

__all__ = ["JsAdapter"]

FILL_TYPES: Final = ("Winding", "EvenOdd")
PATH_OPS: Final = ("Difference", "Intersect", "Union", "XOR", "ReverseDifference")
CAPS: Final = ("Butt", "Round", "Square")
JOINS: Final = ("Miter", "Round", "Bevel")
MOVE_SIZE: Final = 3


def _absent(value: Any) -> bool:
    """Whether a CanvasKit result is JavaScript ``null`` or ``undefined``."""
    return value is None or value is importlib.import_module(FFI_MODULE).jsnull


def _commands(path: Any) -> Commands:
    return path.toCmds().to_py().tolist()


class _JsContour:
    """One ``ContourMeasure``, deleted with its wrapper."""

    def __init__(self, measure: Any) -> None:
        self._measure = measure
        self._length = float(measure.length())
        self._closed = bool(measure.isClosed())
        weakref.finalize(self, measure.delete)

    def length(self) -> float:
        return self._length

    def is_closed(self) -> bool:
        return self._closed

    def pos_tan(self, distance: float) -> tuple[float, float, float, float]:
        x, y, tx, ty = self._measure.getPosTan(distance).to_py().tolist()
        return x, y, tx, ty

    def segment(self, start: float, stop: float) -> Commands:
        piece = self._measure.getSegment(start, stop, True)
        try:
            return _commands(piece)
        finally:
            piece.delete()


class JsAdapter(JsDrawing, JsText):
    """CanvasKit's paths, contour measures, surfaces, paints, images and fonts behind the adapter calls."""

    def __init__(self, canvaskit: Any) -> None:
        self._ck = canvaskit
        self._to_js = importlib.import_module(FFI_MODULE).to_js
        self._fills = [getattr(canvaskit.FillType, name) for name in FILL_TYPES]
        self._ops = [getattr(canvaskit.PathOp, name) for name in PATH_OPS]
        self._caps = [getattr(canvaskit.StrokeCap, name) for name in CAPS]
        self._joins = [getattr(canvaskit.StrokeJoin, name) for name in JOINS]
        self._start_drawing()
        self._start_text()

    def _path(self, shape: Shape) -> Any:
        path = self._ck.Path.MakeFromCmds(self._to_js(shape[0]))
        path.setFillType(self._fills[shape[1]])
        return path

    @staticmethod
    def _taken(path: Any) -> Shape | None:
        """The shape of a CanvasKit result, deleting it; None for no result."""
        if _absent(path):
            return None
        try:
            return _commands(path), int(path.getFillType().value)
        finally:
            path.delete()

    def arc(self, start: tuple[float, float], rx: float, ry: float, rotation: float, large: bool, sweep: bool,
            end: tuple[float, float]) -> Commands:
        builder = self._ck.PathBuilder.new()
        builder.moveTo(*start)
        builder.arcToRotated(rx, ry, rotation, not large, not sweep, *end)
        path = builder.detachAndDelete()
        try:
            return _commands(path)[MOVE_SIZE:]
        finally:
            path.delete()

    def combine(self, first: Shape, second: Shape, operation: int) -> Shape | None:
        a, b = self._path(first), self._path(second)
        try:
            return self._taken(self._ck.Path.MakeFromOp(a, b, self._ops[operation]))
        finally:
            a.delete()
            b.delete()

    def _made(self, shape: Shape, method: str) -> Shape | None:
        """The result of the path method *method*, or of its binding ``_method`` when the wrapper is missing."""
        path = self._path(shape)
        try:
            return self._taken(getattr(path, method if hasattr(path, method) else f"_{method}")())
        finally:
            path.delete()

    def simplify(self, shape: Shape) -> Shape | None:
        return self._made(shape, "makeSimplified")

    def as_winding(self, shape: Shape) -> Shape | None:
        return self._made(shape, "makeAsWinding")

    def tight_bounds(self, shape: Shape) -> tuple[float, float, float, float]:
        path = self._path(shape)
        try:
            left, top, right, bottom = path.computeTightBounds().to_py().tolist()
            return left, top, right, bottom
        finally:
            path.delete()

    def contains(self, shape: Shape, x: float, y: float) -> bool:
        path = self._path(shape)
        try:
            return bool(path.contains(x, y))
        finally:
            path.delete()

    def stroke(self, shape: Shape, width: float, cap: int, join: int, miter: float,
               precision: float) -> Commands | None:
        options = self._to_js({"width": width, "cap": self._caps[cap], "join": self._joins[join],
                               "miter_limit": miter, "precision": precision},
                              dict_converter=importlib.import_module(JS_MODULE).Object.fromEntries)
        path = self._path(shape)
        try:
            result = self._taken(path.makeStroked(options))
        finally:
            path.delete()
        return None if result is None else result[0]

    def contours(self, shape: Shape, force_closed: bool, precision: float) -> list[Any]:
        path = self._path(shape)
        walker = self._ck.ContourMeasureIter.new(path, force_closed, precision)
        found = []
        try:
            while not _absent(measure := walker.next()):
                found.append(_JsContour(measure))
        finally:
            walker.delete()
            path.delete()
        return found
