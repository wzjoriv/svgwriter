"""
A CanvasKit adapter that computes with skia-python, so the CanvasKit backend runs on desktop CPython.

Every call converts the command lists to a ``skia.Path`` and back, as the real adapter does with CanvasKit, so
what the backend's Python side gets differs from skia only where that side differs.
"""

from __future__ import annotations

import skia

from svgwriter._internal._backend._canvaskit._adapter import (
    CLOSE,
    CONIC,
    CUBIC,
    LINE,
    MOVE,
    QUAD,
    VERB_SIZES,
    Adapter,
    Contour,
)

FILLS = (skia.PathFillType.kWinding, skia.PathFillType.kEvenOdd)
OPS = (skia.PathOp.kDifference_PathOp, skia.PathOp.kIntersect_PathOp, skia.PathOp.kUnion_PathOp,
       skia.PathOp.kXOR_PathOp, skia.PathOp.kReverseDifference_PathOp)
CAPS = (skia.Paint.kButt_Cap, skia.Paint.kRound_Cap, skia.Paint.kSquare_Cap)
JOINS = (skia.Paint.kMiter_Join, skia.Paint.kRound_Join, skia.Paint.kBevel_Join)
ADD = {MOVE: "moveTo", LINE: "lineTo", QUAD: "quadTo", CONIC: "conicTo", CUBIC: "cubicTo", CLOSE: "close"}


def to_path(shape):
    commands, fill = shape
    path, index = skia.Path(), 0
    while index < len(commands):
        verb = int(commands[index])
        size = VERB_SIZES[verb]
        getattr(path, ADD[verb])(*commands[index + 1:index + 1 + size])
        index += 1 + size
    path.setFillType(FILLS[fill])
    return path


def to_commands(path):
    commands, iterator = [], skia.Path.RawIter(path)
    while True:
        verb, points = iterator.next()
        if verb == skia.Path.kDone_Verb:
            return commands
        values = [value for point in points[0 if verb == skia.Path.kMove_Verb else 1:] for value in point]
        if verb == skia.Path.kClose_Verb:
            values = []
        commands += [int(verb), *values]
        if verb == skia.Path.kConic_Verb:
            commands.append(iterator.conicWeight())


def to_shape(path):
    return None if path is None else (to_commands(path), FILLS.index(path.getFillType()))


class SkiaContour(Contour):
    def __init__(self, path, force_closed, precision, index):
        self._measure = skia.PathMeasure(path, force_closed, precision)
        for _ in range(index):
            self._measure.nextContour()

    def length(self):
        return self._measure.getLength()

    def is_closed(self):
        return self._measure.isClosed()

    def pos_tan(self, distance):
        point, tangent = self._measure.getPosTan(distance)
        return point.x(), point.y(), tangent.x(), tangent.y()

    def segment(self, start, stop):
        piece = skia.Path()
        self._measure.getSegment(start, stop, piece, True)
        return to_commands(piece)


class SkiaAdapter(Adapter):
    """Stands in for CanvasKit; counts its calls so tests can see what crossed over."""

    def __init__(self):
        self.calls = []

    def arc(self, start, rx, ry, rotation, large, sweep, end):
        self.calls.append("arc")
        path = skia.Path()
        path.moveTo(*start)
        path.arcTo(rx, ry, rotation, skia.Path.ArcSize.kLarge_ArcSize if large else skia.Path.ArcSize.kSmall_ArcSize,
                   skia.PathDirection.kCW if sweep else skia.PathDirection.kCCW, *end)
        return to_commands(path)[3:]

    def combine(self, first, second, operation):
        self.calls.append("combine")
        return to_shape(skia.Op(to_path(first), to_path(second), OPS[operation]))

    def simplify(self, shape):
        self.calls.append("simplify")
        return to_shape(skia.Simplify(to_path(shape)))

    def as_winding(self, shape):
        self.calls.append("as_winding")
        return to_shape(skia.AsWinding(to_path(shape)))

    def tight_bounds(self, shape):
        self.calls.append("tight_bounds")
        return tuple(to_path(shape).computeTightBounds())

    def contains(self, shape, x, y):
        self.calls.append("contains")
        return to_path(shape).contains(x, y)

    def stroke(self, shape, width, cap, join, miter, precision):
        self.calls.append("stroke")
        paint = skia.Paint(Style=skia.Paint.kStroke_Style, StrokeWidth=width, StrokeCap=CAPS[cap],
                           StrokeJoin=JOINS[join], StrokeMiter=miter)
        result = skia.Path()
        return to_commands(result) if paint.getFillPath(to_path(shape), result, None, precision) else None

    def contours(self, shape, force_closed, precision):
        self.calls.append("contours")
        path = to_path(shape)
        measure, count = skia.PathMeasure(path, force_closed, precision), 0
        if measure.getLength() > 0:
            count = 1
            while measure.nextContour():
                count += 1
        return [SkiaContour(path, force_closed, precision, index) for index in range(count)]
