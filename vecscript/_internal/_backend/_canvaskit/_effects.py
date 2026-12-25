"""
Dash, discrete and 1D path effects that write their result into a path, as skia's ``filterPath`` does.

CanvasKit only applies path effects while drawing, so these follow skia's own steps over :class:`PathMeasure`.
"""

from __future__ import annotations

import enum
import math
from collections.abc import Sequence
from typing import Any, Final

from ._adapter import CLOSE, CONIC, CUBIC, LINE, MOVE
from ._measure import PathMeasure, StrokeRec
from ._path import Path
from ._support import Partial

__all__ = ["DashPathEffect", "DiscretePathEffect", "Path1DPathEffect"]

MAX_DASHES: Final = 1_000_000
MAX_STEPS: Final = 100_000
NEARLY_ZERO: Final = 1 / 4096
LCG_MULTIPLIER: Final = 1664525
LCG_INCREMENT: Final = 1013904223
UINT32: Final = 0xFFFFFFFF
FIXED_ONE: Final = 65536
FIXED_SHIFT: Final = 15


class _PathEffect(Partial):
    """A path effect that writes its result with ``filterPath(dst, src, rec, cullRect)``."""

    __slots__ = ()

    def filterPath(self, dst: Path, src: Path, rec: StrokeRec, cullRect: Any = None) -> bool:
        """Write the effect applied to *src* into *dst*; False when it does not apply."""
        raise NotImplementedError


class DashPathEffect(_PathEffect):
    """Dashes cut from each contour, as ``skia.DashPathEffect``."""

    __slots__ = ("_first_index", "_first_length", "_intervals", "_total")

    def __init__(self, intervals: Sequence[float], phase: float) -> None:
        self._intervals = [float(value) for value in intervals]
        self._total = total = sum(self._intervals)
        if phase < 0:
            phase = -phase
            if phase > total:
                phase = math.fmod(phase, total)
            phase = total - phase
            if phase == total:
                phase = 0.0
        elif phase >= total:
            phase = math.fmod(phase, total)
        self._first_index, self._first_length = 0, self._intervals[0]
        for index, gap in enumerate(self._intervals):
            if phase > gap or (phase == gap and gap):
                phase -= gap
            else:
                self._first_index, self._first_length = index, gap - phase
                break

    @classmethod
    def Make(cls, intervals: Sequence[float], phase: float = 0.0) -> DashPathEffect | None:
        """The effect, or None unless there is an even count of at least two lengths, none negative, some not 0."""
        values = [float(value) for value in intervals]
        if len(values) < 2 or len(values) % 2 or any(value < 0 for value in values):
            return None
        total = sum(values)
        if not (total > 0 and math.isfinite(total) and math.isfinite(phase)):
            return None
        return cls(values, float(phase))

    def filterPath(self, dst: Path, src: Path, rec: StrokeRec, cullRect: Any = None) -> bool:
        """Write the dashes of *src* into *dst*; False for a filled *rec*, which is not dashed."""
        if rec.isFillStyle():
            return False
        count = len(self._intervals)
        measure = PathMeasure(src, False, rec.getResScale())
        while True:
            length = measure.getLength()
            if length * (count >> 1) / self._total > MAX_DASHES:
                dst.reset()
                return False
            skip_first = measure.isClosed()
            added = False
            index, distance, dash = self._first_index, 0.0, self._first_length
            while distance < length:
                added = False
                if index % 2 == 0 and not skip_first:
                    added = True
                    measure.append_segment(distance, distance + dash, dst, True)
                distance += dash
                skip_first = False
                index = (index + 1) % count
                dash = self._intervals[index]
            if measure.isClosed() and self._first_index % 2 == 0 and self._first_length >= 0:
                measure.append_segment(0, self._first_length, dst, not added)
            if not measure.nextContour():
                return True


class _Random:
    """skia's linear congruential generator for the discrete effect."""

    def __init__(self, seed: int) -> None:
        self._seed = seed & UINT32

    def signed_unit(self) -> float:
        """The next value in ``-1..1``."""
        self._seed = (self._seed * LCG_MULTIPLIER + LCG_INCREMENT) & UINT32
        signed = self._seed - (1 << 32) if self._seed & (1 << 31) else self._seed
        return (signed >> FIXED_SHIFT) / FIXED_ONE


class DiscretePathEffect(_PathEffect):
    """Each contour cut into pieces whose ends move off the path at random, as ``skia.DiscretePathEffect``."""

    __slots__ = ("_deviation", "_seed", "_segment")

    def __init__(self, segment: float, deviation: float, seed: int) -> None:
        self._segment, self._deviation, self._seed = segment, deviation, seed

    @classmethod
    def Make(cls, segLength: float, dev: float, seedAssist: int = 0) -> DiscretePathEffect | None:
        """The effect, or None when the pieces are too short."""
        if not (math.isfinite(segLength) and math.isfinite(dev)) or segLength <= NEARLY_ZERO:
            return None
        return cls(float(segLength), float(dev), int(seedAssist))

    def filterPath(self, dst: Path, src: Path, rec: StrokeRec, cullRect: Any = None) -> bool:
        """Write the roughened *src* into *dst*."""
        filled = rec.isFillStyle()
        measure = PathMeasure(src, filled)
        seed = (self._seed ^ math.floor(measure.getLength() + 0.5)) & UINT32
        random = _Random(seed ^ (((seed << 16) | (seed >> 16)) & UINT32))
        while True:
            length = measure.getLength()
            if self._segment * (2 + filled) > length:
                measure.append_segment(0, length, dst, True)
            else:
                steps = min(math.floor(length / self._segment + 0.5), MAX_STEPS)
                delta, distance = length / steps, 0.0
                if measure.isClosed():
                    steps -= 1
                    distance += delta / 2
                self._place(dst, measure, distance, random, dst.moveTo)
                for _ in range(steps):
                    distance += delta
                    self._place(dst, measure, distance, random, dst.lineTo)
                if measure.isClosed():
                    dst.close()
            if not measure.nextContour():
                return True

    def _place(self, dst: Path, measure: PathMeasure, distance: float, random: _Random, add: Any) -> None:
        found = measure.getPosTan(distance)
        if found is None:
            return
        (x, y), (tx, ty) = found
        shift = random.signed_unit() * self._deviation
        size = math.hypot(tx, ty)
        nx, ny = (ty * shift / size, -tx * shift / size) if size else (0.0, 0.0)
        add(x + nx, y + ny)


class _Path1DStyle(enum.IntEnum):
    kTranslate_Style = 0
    kRotate_Style = 1
    kMorph_Style = 2


class Path1DPathEffect(_PathEffect):
    """Copies of a path placed along each contour, as ``skia.Path1DPathEffect``."""

    __slots__ = ("_advance", "_offset", "_path", "_style")

    Style = _Path1DStyle
    kTranslate_Style, kRotate_Style, kMorph_Style = _Path1DStyle

    def __init__(self, path: Path, advance: float, phase: float, style: _Path1DStyle) -> None:
        if phase < 0:
            phase = -phase
            if phase > advance:
                phase = math.fmod(phase, advance)
        else:
            if phase > advance:
                phase = math.fmod(phase, advance)
            phase = advance - phase
        self._path, self._advance, self._style = Path(path), advance, _Path1DStyle(int(style))
        self._offset = 0.0 if phase >= advance else phase

    @classmethod
    def Make(cls, path: Path, advance: float, phase: float,
             style: _Path1DStyle) -> Path1DPathEffect | None:
        """The effect, or None for an empty *path* or an *advance* that is not positive."""
        if not advance > 0 or not (math.isfinite(advance) and math.isfinite(phase)) or path.isEmpty():
            return None
        return cls(path, float(advance), float(phase), style)

    def filterPath(self, dst: Path, src: Path, rec: StrokeRec, cullRect: Any = None) -> bool:
        """Write the copies along *src* into *dst*; False when a contour needs too many."""
        measure = PathMeasure(src, False)
        while True:
            length, distance, left = measure.getLength(), self._offset, MAX_STEPS
            while distance < length:
                left -= 1
                if left < 0:
                    return False
                self._stamp(dst, measure, distance)
                distance += self._advance
            if not measure.nextContour():
                return True

    def _stamp(self, dst: Path, measure: PathMeasure, distance: float) -> None:
        if self._style == _Path1DStyle.kTranslate_Style:
            found = measure.getPosTan(distance)
            if found is not None:
                dst.addPath(self._path, found[0].fX, found[0].fY)
        elif self._style == _Path1DStyle.kRotate_Style:
            matrix = measure.getMatrix(distance)
            if matrix is not None:
                dst.addPath(self._path, matrix)
        else:
            _morph(dst, self._path, measure, distance)


def _bent(points: list[tuple[float, float]], measure: PathMeasure,
          distance: float) -> list[tuple[float, float]] | None:
    """*points* bent along the contour: x is the distance past *distance*, y the offset to the left of the path."""
    bent = []
    for x, y in points:
        found = measure.getPosTan(distance + x)
        if found is None:
            return None
        (px, py), (cos, sin) = found
        bent.append((px - sin * y, py + cos * y))
    return bent


def _morph(dst: Path, path: Path, measure: PathMeasure, distance: float) -> None:
    """Add *path* bent along the contour from *distance*, each line becoming a quadratic, as skia's morph."""
    start = previous = (0.0, 0.0)
    for verb, values in _closed_segments(path):
        if verb == MOVE:
            start = previous = (values[0], values[1])
            moved = _bent([start], measure, distance)
            if moved:
                dst.moveTo(*moved[0])
            continue
        if verb == CLOSE:
            dst.close()
            previous = start
            continue
        if verb == LINE:
            end = (values[0], values[1])
            points = [((previous[0] + end[0]) / 2, (previous[1] + end[1]) / 2), end]
        else:
            points = [(values[i], values[i + 1]) for i in range(0, 4 if verb == CONIC else len(values), 2)]
        previous = points[-1]
        bent = _bent(points, measure, distance)
        if bent is None:
            continue
        flat = [value for point in bent for value in point]
        if verb == CUBIC:
            dst.cubicTo(*flat)
        elif verb == CONIC:
            dst.conicTo(flat[0], flat[1], flat[2], flat[3], values[4])
        else:
            dst.quadTo(*flat)


def _closed_segments(path: Path) -> list[tuple[int, tuple[float, ...]]]:
    """The verbs of *path* with a line back to the start before each close that needs one, as skia's ``Iter``."""
    items: list[tuple[int, tuple[float, ...]]] = []
    start = last = (0.0, 0.0)
    for verb, values in zip(path._verbs, path._coords, strict=True):
        if verb == MOVE:
            start = last = (values[0], values[1])
        elif verb == CLOSE:
            if last != start:
                items.append((LINE, start))
            last = start
        else:
            last = (values[2], values[3]) if verb == CONIC else (values[-2], values[-1])
        items.append((verb, values))
    return items

