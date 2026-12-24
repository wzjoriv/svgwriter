"""
Exact measurement, hit testing and stroking of outlines.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .._internal._backend import lazy_backend
from .._internal._constants import DEFAULT_MITER_LIMIT
from ..model.pathdata.data import BBox, PathData
from ..model.transform.matrix import Point
from ._constants import CAPS, DEFAULT_STROKE_WIDTH, JOINS, MEASURE_PRECISION
from ._skia import filled_path, from_skia, geometry_data

if TYPE_CHECKING:
    import skia as sk

    from ..types import Cap, Geometry, Join
else:
    sk = lazy_backend(globals(), "path geometry")

__all__ = [
    "at",
    "at_length",
    "between",
    "contains",
    "exact_bbox",
    "length",
    "normal_at",
    "normal_at_length",
    "stroked",
    "tangent_at",
    "tangent_at_length",
]


def _skia_path(item: Geometry) -> Any:
    data, evenodd = geometry_data(item)
    return filled_path(data, evenodd)


def exact_bbox(item: Geometry) -> BBox:
    """Tight bounding box computed from the curves, not from samples.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to measure.

    Returns
    -------
    BBox
        The smallest axis-aligned box around the outline; :attr:`BBox.empty` at the origin for an empty one.

    Examples
    --------
    >>> from svgwriter.ops import exact_bbox
    >>> box = exact_bbox("M0 0 L10 20")
    >>> (box.width, box.height)
    (10.0, 20.0)
    >>> exact_bbox("").empty
    True
    """
    path = _skia_path(item)
    if path.countPoints() == 0:
        return BBox.empty_at()
    rect = path.computeTightBounds()
    return BBox(rect.left(), rect.top(), rect.width(), rect.height())


def contains(item: Geometry, x: float, y: float) -> bool:
    """Whether ``(x, y)`` is inside the filled outline (honors ``fill-rule``).

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to test.
    x, y : float
        The point, in the outline's user units.

    Returns
    -------
    bool
        True when the point is filled.

    Examples
    --------
    >>> import svgwriter as svg
    >>> from svgwriter.ops import contains
    >>> contains(svg.Circle(50, 50, 40), 50, 50)
    True
    >>> contains(svg.Circle(50, 50, 40), 5, 5)
    False
    """
    path = _skia_path(item)
    return bool(path.contains(x, y))


def _lengths(path: Any) -> list[float]:
    measure = sk.PathMeasure(path, False, MEASURE_PRECISION)
    lengths = []
    while True:
        lengths.append(measure.getLength())
        if not measure.nextContour():
            return lengths


def length(item: Geometry) -> float:
    """Length of every subpath added together, like ``getTotalLength()``.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to measure.

    Returns
    -------
    float
        Length in user units.

    See Also
    --------
    at_length : Find the point at a given distance.

    Examples
    --------
    >>> from svgwriter.ops import length
    >>> length("M0 0 L30 40")
    50.0
    """
    path = _skia_path(item)
    return sum(_lengths(path))


def _position(item: Geometry, distance: float, feature: str) -> tuple[Point, Point]:
    path = _skia_path(item)
    lengths = _lengths(path)
    if not any(lengths):
        raise ValueError("the outline has zero length")
    index, offset = len(lengths) - 1, lengths[-1]
    walked = 0.0
    for position, stretch in enumerate(lengths):
        if distance <= walked + stretch:
            index, offset = position, max(distance - walked, 0.0)
            break
        walked += stretch
    measure = sk.PathMeasure(path, False, MEASURE_PRECISION)
    for _ in range(index):
        measure.nextContour()
    point, tangent = measure.getPosTan(offset)
    return Point(point.x(), point.y()), Point(tangent.x(), tangent.y())


def at_length(item: Geometry, distance: float) -> Point:
    """Point *distance* along the outline, like ``getPointAtLength()``.

    Distances are clamped to ``0..length``.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk along.
    distance : float
        Distance from the start in user units.

    Returns
    -------
    Point
        The position on the outline.

    Raises
    ------
    ValueError
        If the outline has zero length.

    See Also
    --------
    tangent_at_length : The direction at the same position.

    Examples
    --------
    >>> from svgwriter.ops import at_length
    >>> at_length("M0 0 L30 40", 25)
    Point(x=15.0, y=20.0)
    """
    return _position(item, distance, "point at length")[0]


def tangent_at_length(item: Geometry, distance: float) -> Point:
    """Unit tangent direction *distance* along the outline.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk along.
    distance : float
        Distance from the start in user units; clamped to ``0..length``.

    Returns
    -------
    Point
        A unit vector pointing along the outline.

    Raises
    ------
    ValueError
        If the outline has zero length.

    See Also
    --------
    at_length : The position at the same distance.

    Examples
    --------
    >>> from svgwriter.ops import tangent_at_length
    >>> tangent_at_length("M0 0 L30 0", 5)
    Point(x=1.0, y=0.0)
    """
    return _position(item, distance, "tangent at length")[1]


def normal_at_length(item: Geometry, distance: float) -> Point:
    """Unit normal *distance* along the outline: the tangent turned 90 degrees counter-clockwise on screen.

    For outlines drawn clockwise on screen, as rectangles, circles and ellipses are, it points outwards.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk along.
    distance : float
        Distance from the start in user units; clamped to ``0..length``.

    Returns
    -------
    Point
        A unit vector.

    Raises
    ------
    ValueError
        If the outline has zero length.

    See Also
    --------
    tangent_at_length : The direction the normal is turned from.

    Examples
    --------
    >>> from svgwriter.ops import normal_at_length
    >>> normal_at_length("M0 0 L30 0", 5)
    Point(x=0.0, y=-1.0)
    """
    tangent = tangent_at_length(item, distance)
    return Point(tangent.y, -tangent.x)


def at(item: Geometry, t: float) -> Point:
    """Point at fraction *t* (0..1) of the outline's length.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk along.
    t : float
        Fraction of the length; clamped to ``0..1``.

    Returns
    -------
    Point
        The position on the outline.

    Raises
    ------
    ValueError
        If the outline has zero length.

    See Also
    --------
    at_length : The same at a distance in user units.

    Examples
    --------
    >>> from svgwriter.ops import at
    >>> at("M0 0 L30 40", 0.5)
    Point(x=15.0, y=20.0)
    """
    return at_length(item, t * length(item))


def tangent_at(item: Geometry, t: float) -> Point:
    """Unit tangent direction at fraction *t* (0..1) of the outline's length.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk along.
    t : float
        Fraction of the length; clamped to ``0..1``.

    Returns
    -------
    Point
        A unit vector pointing along the outline.

    Raises
    ------
    ValueError
        If the outline has zero length.

    See Also
    --------
    tangent_at_length : The same at a distance in user units.

    Examples
    --------
    >>> from svgwriter.ops import tangent_at
    >>> tangent_at("M0 0 L0 30", 0.5)
    Point(x=0.0, y=1.0)
    """
    return tangent_at_length(item, t * length(item))


def normal_at(item: Geometry, t: float) -> Point:
    """Unit normal at fraction *t* (0..1) of the outline's length.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk along.
    t : float
        Fraction of the length; clamped to ``0..1``.

    Returns
    -------
    Point
        A unit vector, the tangent turned 90 degrees counter-clockwise on screen.

    Raises
    ------
    ValueError
        If the outline has zero length.

    See Also
    --------
    normal_at_length : The same at a distance in user units.

    Examples
    --------
    >>> from svgwriter.ops import normal_at
    >>> normal_at("M0 0 H10 V10 H0 Z", 0.125)
    Point(x=0.0, y=-1.0)
    """
    return normal_at_length(item, t * length(item))


def between(item: Geometry, start: float, end: float) -> PathData:
    """The part of the outline between two distances from its start.

    Subpaths are walked in order, as for :func:`length`; a stretch that
    spans several subpaths keeps them as separate pieces.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to cut.
    start, end : float
        Distances from the start in user units, clamped to ``0..length``.

    Returns
    -------
    PathData
        The piece of the outline (lines, quadratics and cubics).

    Raises
    ------
    ValueError
        If *end* comes before *start*.

    See Also
    --------
    at_length : One point instead of a stretch.

    Examples
    --------
    >>> from svgwriter.ops import between
    >>> str(between("M0 0 L10 0 L10 10", 5, 15))
    'M5 0 L10 0 L10 5'
    """
    if end < start:
        raise ValueError(f"the end ({end:g}) comes before the start ({start:g})")
    path = _skia_path(item)
    measure = sk.PathMeasure(path, False, MEASURE_PRECISION)
    result, walked = sk.Path(), 0.0
    while True:
        stretch = measure.getLength()
        low, high = max(start - walked, 0.0), min(end - walked, stretch)
        if low <= high and stretch:
            piece = sk.Path()
            measure.getSegment(low, high, piece, True)
            if measure.isClosed() and high - low >= stretch:
                piece.close()
            result.addPath(piece)
        walked += stretch
        if walked >= end or not measure.nextContour():
            return from_skia(result)


def stroked(
    item: Geometry,
    width: float = DEFAULT_STROKE_WIDTH,
    *,
    cap: Cap = "butt",
    join: Join = "miter",
    miter_limit: float = DEFAULT_MITER_LIMIT,
) -> PathData:
    """The filled outline a stroke of *width* would paint.

    The result can be filled, combined with other outlines or exported in place of the stroke.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to stroke.
    width : float, optional
        Stroke width in user units. Defaults to 1.0.
    cap : {"butt", "round", "square"}, optional
        ``stroke-linecap`` value. Defaults to "butt".
    join : {"miter", "round", "bevel"}, optional
        ``stroke-linejoin`` value. Defaults to "miter".
    miter_limit : float, optional
        ``stroke-miterlimit``. Defaults to 4.0.

    Returns
    -------
    PathData
        The outline of the stroked area.

    See Also
    --------
    exact_bbox : Measure the resulting outline.

    Examples
    --------
    >>> from svgwriter.ops import stroked
    >>> str(stroked("M0 0 L10 0", 2))
    'M0 -1 L10 -1 L10 1 L0 1 L0 -1 Z'
    """
    path = _skia_path(item)
    paint = sk.Paint(
        Style=sk.Paint.kStroke_Style,
        StrokeWidth=width,
        StrokeCap=getattr(sk.Paint, CAPS[cap]),
        StrokeJoin=getattr(sk.Paint, JOINS[join]),
        StrokeMiter=miter_limit,
    )
    result = sk.Path()
    paint.getFillPath(path, result)
    return from_skia(result)


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
