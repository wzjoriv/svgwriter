"""
Walking along an outline: frames, evenly spaced samples and shapes placed along a path.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, NamedTuple, TypeVar

import numpy as np

from .._internal._backend import lazy_backend
from .._internal._pictured import Pictured
from ..model.transform.matrix import Point
from ..model.units.angles import Angle
from ._constants import MEASURE_PRECISION
from .measure import _lengths, _position, _skia_path, length

if TYPE_CHECKING:
    import skia as sk

    from ..model.elements import Transformable
    from ..types import Geometry
else:
    sk = lazy_backend(globals(), "path geometry")

__all__ = ["PathFrame", "distribute", "frame_at", "frame_at_length", "sample", "sample_frames"]

T = TypeVar("T", bound="Transformable")


class PathFrame(NamedTuple):
    """Where a place along an outline is and which way the outline runs there.

    The tangent and the normal are at right angles; a shape turned by `angle` has its +x axis along
    the tangent and its -y axis (up, for text) along the normal.

    Parameters
    ----------
    point : Point
        The position on the outline.
    tangent : Point
        The unit direction of travel.
    normal : Point
        The unit normal: the tangent turned 90 degrees counter-clockwise on screen, to the left of the
        direction of travel (outwards on rectangles, circles and ellipses).
    angle : Angle
        The tangent's direction as the angle :meth:`~svgwriter.model.elements.Transformable.rotate`
        takes: degrees from +x towards +y (clockwise on screen).

    See Also
    --------
    frame_at, frame_at_length : Read one.

    Examples
    --------
    >>> from svgwriter.ops import frame_at_length
    >>> frame_at_length("M0 0 L0 10", 4)
    PathFrame(point=Point(x=0.0, y=4.0), tangent=Point(x=0.0, y=1.0), normal=Point(x=1.0, y=0.0), angle=Angle(value=90.0, unit='deg'))
    """

    point: Point
    tangent: Point
    normal: Point
    angle: Angle

    def __svgwriter__(self) -> Any:
        """The point with the tangent and normal as arrows (``doc.add(frame)``, notebook display).

        Examples
        --------
        >>> from svgwriter.ops import frame_at_length
        >>> frame_at_length("M0 0 L0 10", 4)._repr_svg_().startswith("<svg")
        True
        """
        from .._internal._previews import path_frame_picture

        return path_frame_picture(self)

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_

    @classmethod
    def _of(cls, point: Point, tangent: Point) -> PathFrame:
        return cls(point, tangent, Point(tangent.y, 0.0 - tangent.x),
                   Angle(math.degrees(math.atan2(tangent.y, tangent.x)), "deg"))


def frame_at_length(item: Geometry, distance: float) -> PathFrame:
    """The position, direction and angle *distance* along the outline.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk along.
    distance : float
        Distance from the start in user units; clamped to ``0..length``.

    Returns
    -------
    PathFrame
        The point with the unit tangent, unit normal and angle there.

    Raises
    ------
    ValueError
        If the outline has zero length.

    See Also
    --------
    frame_at : The same at a fraction of the length.

    Examples
    --------
    >>> from svgwriter.ops import frame_at_length
    >>> frame = frame_at_length("M0 0 L30 40", 25)
    >>> frame.point, frame.angle.degrees.__round__(2)
    (Point(x=15.0, y=20.0), 53.13)
    """
    return PathFrame._of(*_position(item, distance, "frame at length"))


def frame_at(item: Geometry, t: float) -> PathFrame:
    """The position, direction and angle at fraction *t* (0..1) of the outline's length.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk along.
    t : float
        Fraction of the length; clamped to ``0..1``.

    Returns
    -------
    PathFrame
        The point with the unit tangent, unit normal and angle there.

    Raises
    ------
    ValueError
        If the outline has zero length.

    See Also
    --------
    frame_at_length : The same at a distance in user units.

    Examples
    --------
    >>> from svgwriter.ops import frame_at
    >>> frame_at("M0 0 L10 0", 0.5).point
    Point(x=5.0, y=0.0)
    """
    return frame_at_length(item, t * length(item))


def sample_frames(item: Geometry, count: int) -> list[PathFrame]:
    """Frames at *count* evenly spaced distances along the outline.

    An outline whose subpaths are all closed is split into *count* equal
    steps that do not repeat the start; an open one includes both ends.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk.
    count : int
        How many places; at least 1.

    Returns
    -------
    list of PathFrame
        Each position with the direction of travel, the normal and the angle there.

    Raises
    ------
    ValueError
        If *count* is below 1 or the outline has zero length.

    See Also
    --------
    sample : Just the positions.

    Examples
    --------
    >>> from svgwriter.ops import sample_frames
    >>> sample_frames("M0 0 L10 0", 2)[1].point
    Point(x=10.0, y=0.0)
    """
    if count < 1:
        raise ValueError(f"need at least one place, got {count}")
    path = _skia_path(item)
    lengths = _lengths(path)
    total = sum(lengths)
    if not total:
        raise ValueError("the outline has zero length")
    measure = sk.PathMeasure(path, False, MEASURE_PRECISION)
    closed = []
    while True:
        closed.append(measure.isClosed())
        if not measure.nextContour():
            break
    steps = count if all(closed) else max(count - 1, 1)
    result = []
    measure = sk.PathMeasure(path, False, MEASURE_PRECISION)
    contour, walked = 0, 0.0
    for step in range(count):
        distance = total * step / steps
        while contour < len(lengths) - 1 and distance > walked + lengths[contour]:
            walked += lengths[contour]
            contour += 1
            measure.nextContour()
        point, tangent = measure.getPosTan(min(max(distance - walked, 0.0), lengths[contour]))
        result.append(PathFrame._of(Point(point.x(), point.y()), Point(tangent.x(), tangent.y())))
    return result


def sample(item: Geometry, count: int) -> np.ndarray:
    """*count* points evenly spaced by distance along the outline.

    Parameters
    ----------
    item : shape, text, PathData or str
        The outline to walk.
    count : int
        How many points; at least 1.

    Returns
    -------
    numpy.ndarray
        The points in drawing order, shape ``(count, 2)``; see `sample_frames` for how closed outlines are split.

    Raises
    ------
    ValueError
        If *count* is below 1 or the outline has zero length.

    Examples
    --------
    >>> from svgwriter.ops import sample
    >>> sample("M0 0 L10 0", 3).tolist()
    [[0.0, 0.0], [5.0, 0.0], [10.0, 0.0]]
    >>> sample("M0 0 H10 V10 H0 Z", 4).shape
    (4, 2)
    """
    return np.array([frame.point for frame in sample_frames(item, count)], dtype=float).reshape(-1, 2)


def distribute(shapes: Sequence[T], along: Geometry, *, orient: bool = True) -> list[T]:
    """Move shapes to evenly spaced places along a path.

    Each shape's anchor (its center unless set otherwise) lands on its place;
    places are spaced as in `sample`. The shapes are moved in place, each as
    :meth:`~svgwriter.model.elements.Transformable.place_along` places one.

    Parameters
    ----------
    shapes : sequence of elements
        The shapes, in the order they go along the path.
    along : shape, text, PathData or str
        The path to follow.
    orient : bool, optional
        Also turn each shape so its +x axis follows the path. Defaults to True.

    Returns
    -------
    list
        The same shapes.

    Raises
    ------
    ValueError
        If the path has zero length.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dots = svg.ops.distribute([svg.circle(0, 0, 1) for _ in range(3)], along=svg.line(0, 0, 10, 0))
    >>> [dot.position.x for dot in dots]
    [0.0, 5.0, 10.0]
    """
    if not shapes:
        return []
    space = getattr(along, "parent", None)
    for shape, frame in zip(shapes, sample_frames(along, len(shapes)), strict=True):
        shape._put_on(frame, space, None, 0.0, orient)
    return list(shapes)


from .._internal._namespace import public_dir as _public_dir  # noqa: E402

__dir__ = _public_dir(globals())
