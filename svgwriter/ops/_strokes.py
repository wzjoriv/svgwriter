"""
Path effects that redraw an outline in another line style: wiggled, zigzagged, scalloped, sketched or dotted.

Each follows the outline with even steps, fitting a whole number of waves, scallops or dots into a closed outline so
the pattern meets itself. The results are plain path data, registered as presets (``el.path_effect("wiggle")``).
Lengths may be numbers (user units) or lengths such as ``svg.mm(1)``; the defaults are CSS pixels.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING

from .._internal._backend import lazy_backend
from .._internal._page import effect_length
from .._internal._presets import PATH_EFFECTS
from ..model.pathdata.data import PathData
from ._constants import (
    DOT_RADIUS,
    DOT_SPACING,
    SCALLOP_SIZE,
    SKETCH_DEVIATION,
    SKETCH_PASSES,
    SKETCH_SEGMENT,
    WAVE_SAMPLES,
    WIGGLE_AMPLITUDE,
    WIGGLE_WAVELENGTH,
    ZIGZAG_AMPLITUDE,
    ZIGZAG_WAVELENGTH,
)
from ._skia import filled_path, geometry_data

if TYPE_CHECKING:
    import skia as sk

    from ..types import Geometry, LengthLike
else:
    sk = lazy_backend(globals(), "path effects")

__all__ = ["dotted", "scallop", "sketch", "wiggle", "zigzag"]

Probe = Callable[[float], tuple[float, float, float, float]]


def _contours(item: Geometry) -> Iterator[tuple[float, bool, Probe]]:
    """Each piece of *item*'s outline: its length, whether it is closed, and its point and unit tangent at a distance."""
    data, evenodd = geometry_data(item)
    measure = sk.PathMeasure(filled_path(data, evenodd), False)
    while True:
        length = measure.getLength()
        if length > 0:
            def probe(distance: float, measure: sk.PathMeasure = measure) -> tuple[float, float, float, float]:
                found = measure.getPosTan(distance)
                position, tangent = found if found else (sk.Point(0, 0), sk.Point(1, 0))
                return position.x(), position.y(), tangent.x(), tangent.y()

            yield length, measure.isClosed(), probe
        if not measure.nextContour():
            break


def _fit(length: float, step: float, closed: bool) -> tuple[int, float]:
    """How many *step*-long pieces span *length*, and their exact length (whole pieces round a closed outline)."""
    if step <= 0:
        raise ValueError(f"lengths must be positive, got {step:g}")
    count = max(1, round(length / step)) if closed else max(1, math.ceil(length / step - 1e-9))
    return count, length / count


def _number(value: float) -> str:
    return f"{round(value, 4) + 0.0:g}"


def _displaced(item: Geometry, step: float, offset: Callable[[float], float], samples: int) -> PathData:
    """*item*'s outline with each point moved sideways by ``offset(phase)``, *phase* counting steps along it."""
    parts = []
    for length, closed, probe in _contours(item):
        count, size = _fit(length, step, closed)
        points = []
        for index in range(count * samples + (0 if closed else 1)):
            phase = index / samples
            x, y, tx, ty = probe(min(phase * size, length))
            shift = offset(phase)
            points.append(f"{_number(x - ty * shift)} {_number(y + tx * shift)}")
        parts.append("M" + " L".join(points) + (" Z" if closed else ""))
    return PathData(" ".join(parts))


def wiggle(item: Geometry, wavelength: LengthLike | None = None, amplitude: LengthLike | None = None) -> PathData:
    """The outline of *item* as a smooth wave swinging *amplitude* to either side, one swing every *wavelength*.

    Parameters
    ----------
    item : Element or PathData
        The outline.
    wavelength : float, str or Length, optional
        Length of one wave along the outline; a closed outline takes a whole number of waves. Defaults to None,
        12 CSS pixels.
    amplitude : float, str or Length, optional
        How far the wave swings to each side. Defaults to None, 2 CSS pixels.

    Returns
    -------
    PathData
        The wavy outline, ready to stroke.

    Raises
    ------
    ValueError
        If *wavelength* is not positive.

    See Also
    --------
    zigzag : Straight-sided waves.

    Examples
    --------
    >>> import svgwriter as svg
    >>> wave = svg.ops.wiggle(svg.line(0, 0, 60, 0), 20, 3)
    >>> box = wave.bbox
    >>> round(box.width), round(box.height)
    (60, 6)
    """
    step = effect_length(wavelength, item, WIGGLE_WAVELENGTH)
    swing = effect_length(amplitude, item, WIGGLE_AMPLITUDE)
    return _displaced(item, step, lambda phase: swing * math.sin(math.tau * phase), WAVE_SAMPLES)


def zigzag(item: Geometry, wavelength: LengthLike | None = None, amplitude: LengthLike | None = None) -> PathData:
    """The outline of *item* as a zigzag of straight strokes, *amplitude* to either side, one zig and zag a *wavelength*.

    Parameters
    ----------
    item : Element or PathData
        The outline.
    wavelength : float, str or Length, optional
        Length of one zig and zag along the outline. Defaults to None, 8 CSS pixels.
    amplitude : float, str or Length, optional
        How far the points reach to each side. Defaults to None, 3 CSS pixels.

    Returns
    -------
    PathData
        The zigzag outline, ready to stroke.

    Raises
    ------
    ValueError
        If *wavelength* is not positive.

    See Also
    --------
    wiggle : Smooth waves.

    Examples
    --------
    >>> import svgwriter as svg
    >>> points = svg.ops.zigzag(svg.line(0, 0, 40, 0), 10, 2)
    >>> len(points), round(points.bbox.height)
    (10, 4)
    """
    step = effect_length(wavelength, item, ZIGZAG_WAVELENGTH)
    reach = effect_length(amplitude, item, ZIGZAG_AMPLITUDE)

    def triangle(phase: float) -> float:
        return reach * (1 - 4 * abs((phase + 0.25) % 1 - 0.5))

    parts = []
    for length, closed, probe in _contours(item):
        count, size = _fit(length, step, closed)
        corners = [0.0, *(0.25 + 0.5 * k for k in range(2 * count) if 0.25 + 0.5 * k < count)]
        corners = corners if closed else [*corners, float(count)]
        points = []
        for phase in corners:
            x, y, tx, ty = probe(min(phase * size, length))
            shift = triangle(phase) if 0 < phase < count else 0.0
            points.append(f"{_number(x - ty * shift)} {_number(y + tx * shift)}")
        parts.append("M" + " L".join(points) + (" Z" if closed else ""))
    return PathData(" ".join(parts))


def scallop(item: Geometry, size: LengthLike | None = None, *, inward: bool = False) -> PathData:
    """The outline of *item* as a row of half-circle bumps *size* across: a scalloped edge, a cloud, a stamp.

    Parameters
    ----------
    item : Element or PathData
        The outline.
    size : float, str or Length, optional
        Width of one scallop along the outline; a closed outline takes a whole number. Defaults to None, 8 CSS
        pixels.
    inward : bool, optional
        Bite the scallops into the shape instead of bulging out. An open path bulges to the left of its direction,
        or to the right with ``inward=True``. Defaults to False.

    Returns
    -------
    PathData
        The scalloped outline, to fill or stroke.

    Raises
    ------
    ValueError
        If *size* is not positive.

    Examples
    --------
    >>> import svgwriter as svg
    >>> edge = svg.ops.scallop(svg.rect(0, 0, 40, 40), 10)
    >>> sum(type(command).__name__ == "ArcTo" for command in edge), round(edge.bbox.width)
    (16, 50)
    """
    step = effect_length(size, item, SCALLOP_SIZE)
    parts = []
    for length, closed, probe in _contours(item):
        count, piece = _fit(length, step, closed)
        points = [probe(min(index * piece, length))[:2] for index in range(count + 1)]
        turning = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(points, points[1:], strict=False))
        sweep = (turning > 0) if closed else False
        if inward:
            sweep = not sweep
        radius = _number(piece / 2)
        arcs = [f"A{radius} {radius} 0 0 {int(sweep)} {_number(x)} {_number(y)}" for x, y in points[1:]]
        parts.append(f"M{_number(points[0][0])} {_number(points[0][1])} " + " ".join(arcs) + (" Z" if closed else ""))
    return PathData(" ".join(parts))


def sketch(item: Geometry, passes: int | None = None, deviation: LengthLike | None = None, *,
           seed: int = 0) -> PathData:
    """The outline of *item* drawn over *passes* times by an unsteady hand, each stroke wobbling its own way.

    Parameters
    ----------
    item : Element or PathData
        The outline.
    passes : int, optional
        Strokes drawn over each other, at least 1. Defaults to None, 2.
    deviation : float, str or Length, optional
        Largest wobble of a stroke. Defaults to None, 1.5 CSS pixels.
    seed : int, optional
        Random seed; the same seed draws the same strokes. Defaults to 0.

    Returns
    -------
    PathData
        Every stroke as one path, ready to stroke.

    Raises
    ------
    ValueError
        If *passes* is below 1.

    See Also
    --------
    roughen : One wobbly stroke, in shorter pieces.

    Examples
    --------
    >>> import svgwriter as svg
    >>> strokes = svg.ops.sketch(svg.rect(0, 0, 40, 20), 3, seed=1)
    >>> sum(type(command).__name__ == "MoveTo" for command in strokes)
    3
    """
    from ._path_effects import roughen

    passes = SKETCH_PASSES if passes is None else passes
    if passes < 1:
        raise ValueError(f"passes must be at least 1, got {passes}")
    wobble = effect_length(deviation, item, SKETCH_DEVIATION)
    segment = effect_length(None, item, SKETCH_SEGMENT)
    strokes = [roughen(item, segment, wobble, seed=seed + index) for index in range(int(passes))]
    joined = strokes[0]
    for stroke in strokes[1:]:
        joined = joined + stroke
    return joined


def dotted(item: Geometry, spacing: LengthLike | None = None, radius: LengthLike | None = None) -> PathData:
    """Round dots every *spacing* along the outline of *item*, as shapes to fill (they print in every format).

    Parameters
    ----------
    item : Element or PathData
        The path to follow.
    spacing : float, str or Length, optional
        Distance between dot centers; a closed outline takes a whole number. Defaults to None, 6 CSS pixels.
    radius : float, str or Length, optional
        Dot radius. Defaults to None, 1.5 CSS pixels.

    Returns
    -------
    PathData
        The dots, one circle each.

    Raises
    ------
    ValueError
        If *spacing* is not positive.

    See Also
    --------
    dash : Dashes as geometry.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dots = svg.ops.dotted(svg.line(0, 0, 30, 0), 10, 1)
    >>> sum(type(command).__name__ == "MoveTo" for command in dots)
    4
    """
    step = effect_length(spacing, item, DOT_SPACING)
    size = effect_length(radius, item, DOT_RADIUS)
    circles = []
    for length, closed, probe in _contours(item):
        count, piece = _fit(length, step, closed)
        for index in range(count + (0 if closed else 1)):
            x, y, *_ = probe(min(index * piece, length))
            r = _number(size)
            circles.append(f"M{_number(x + size)} {_number(y)} A{r} {r} 0 1 0 {_number(x - size)} {_number(y)} "
                           f"A{r} {r} 0 1 0 {_number(x + size)} {_number(y)} Z")
    return PathData(" ".join(circles))


PATH_EFFECTS(wiggle)
PATH_EFFECTS(zigzag)
PATH_EFFECTS(scallop)
PATH_EFFECTS(sketch)
PATH_EFFECTS(dotted, fills=True)


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
