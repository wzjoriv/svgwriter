"""
Filled symbol presets: heart, callout and cross.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, overload

from ..._internal._pathbuilder import PathBuilder
from ...model.elements.shapes import Path, Polygon
from ...model.pathdata.data import BBox
from ..registry import shape
from ._callouts import Outline, outline_data
from ._constants import (
    CALLOUT_RADIUS,
    CALLOUT_SHAPE,
    CROSS_THICKNESS_RATIO,
    HEART_CURVES,
    HEART_MIDLINE,
    HEART_NOTCH,
)

if TYPE_CHECKING:
    from ...types import NumbersLike, PointLike

__all__ = ["callout", "cross", "heart"]


@overload
def heart(cx: float, cy: float, size: float, **kwargs: Any) -> Path: ...
@overload
def heart(center: PointLike, size: float, **kwargs: Any) -> Path: ...
@overload
def heart(size: float, **kwargs: Any) -> Path: ...
@overload
def heart(cx: NumbersLike, cy: NumbersLike, size: NumbersLike, **kwargs: Any) -> Path: ...
@overload
def heart(size: NumbersLike, **kwargs: Any) -> Path: ...
@shape(centered=("size",))
def heart(cx: float, cy: float, size: float, **kwargs: Any) -> Path:
    """Build a heart made of cubic curves, point down.

    Parameters
    ----------
    cx, cy : float or point, optional
        Center of the bounding box; leave it out for the origin.
    size : float
        Width of the heart; its height is 95% of that.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Path`.

    Returns
    -------
    Path
        The closed heart.

    See Also
    --------
    star : A star polygon.

    Notes
    -----
    The number of positional numbers decides their meaning.
    ``heart(size)`` leaves the center out: the heart sits at the origin.
    A point may replace ``cx, cy`` (``heart((5, 5), 10)``), and a keyword size keeps the positionals as ``cx, cy``.

    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~svgwriter.model.elements.Path`, e.g. ``svg.paths.heart([0, 40], 0, 30)``.

    Examples
    --------
    >>> from svgwriter.library.paths import heart
    >>> box = heart(50, 50, 40).bbox
    >>> round(box.width, 1), round(box.height, 1)
    (40.0, 38.0)
    >>> heart(10).bbox.center.x == 0
    True
    """

    def place(point: tuple[float, float], side: int) -> tuple[float, float]:
        return cx + side * point[0] * size, cy + (point[1] - HEART_MIDLINE) * size

    builder = PathBuilder().move_to(*place(HEART_NOTCH, 1))
    chain = [HEART_NOTCH, *(curve[2] for curve in HEART_CURVES)]
    for first, second, end in HEART_CURVES:
        builder.curve_to(*place(first, 1), *place(second, 1), *place(end, 1))
    for index in range(len(HEART_CURVES) - 1, -1, -1):
        first, second, _ = HEART_CURVES[index]
        builder.curve_to(*place(second, -1), *place(first, -1), *place(chain[index], -1))
    builder.close()
    return Path(builder, **kwargs)


@overload
def callout(
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    tail: tuple[float, float],
    shape: str | Outline = ...,
    corner_radius: float = ...,
    **kwargs: Any,
) -> Path: ...
@overload
def callout(
    x: NumbersLike,
    y: NumbersLike,
    width: NumbersLike,
    height: NumbersLike,
    *,
    tail: tuple[float, float],
    shape: str | Outline = ...,
    corner_radius: NumbersLike = ...,
    **kwargs: Any,
) -> Path: ...
@shape(role="box")
def callout(
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    tail: tuple[float, float],
    shape: str | Outline = CALLOUT_SHAPE,
    corner_radius: float = CALLOUT_RADIUS,
    **kwargs: Any,
) -> Path:
    """Build a speech bubble whose tail points at *tail*.

    Parameters
    ----------
    x, y : float
        Top-left corner of the bubble body.
    width, height : float
        Size of the bubble body.
    tail : (float, float)
        The point the tail touches. The tail leaves the side nearest to it.
    shape : str or callable, optional
        The outline: ``"speech"`` (a rounded box and a pointed tail), ``"rect"`` (square corners),
        ``"round"`` (a pill), ``"thought"`` (a cloud and a trail of circles, one compound path),
        ``"shout"`` (a jagged burst), another name in ``svg.registry.callout``, or a function
        ``outline(box, tail, radius)`` returning a path, an element with an outline or path data.
        Defaults to ``"speech"``.
    corner_radius : float, optional
        Radius of the body's corners, for the outlines that round them. Defaults to 8.0.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Path`.

    Returns
    -------
    Path
        The closed bubble, body and tail in one outline.

    See Also
    --------
    svgwriter.Rect : A plain rectangle.

    Notes
    -----
    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~svgwriter.model.elements.Path`, e.g. ``svg.paths.callout([0, 120], 0, 100, 40, tail=(20, 70))``.

    Examples
    --------
    >>> from svgwriter.library.paths import callout
    >>> bubble = callout(0, 0, 100, 40, tail=(20, 70))
    >>> bubble.bbox.height
    70.0
    >>> str(callout(0, 0, 100, 40, tail=(20, 70), shape="thought").d).count("Z")
    4
    """
    return Path(outline_data(shape, BBox(x, y, width, height), (tail[0], tail[1]), corner_radius), **kwargs)


@overload
def cross(cx: float, cy: float, size: float, *, thickness: float | None = ..., **kwargs: Any) -> Polygon: ...
@overload
def cross(center: PointLike, size: float, *, thickness: float | None = ..., **kwargs: Any) -> Polygon: ...
@overload
def cross(size: float, *, thickness: float | None = ..., **kwargs: Any) -> Polygon: ...
@overload
def cross(
    cx: NumbersLike,
    cy: NumbersLike,
    size: NumbersLike,
    *,
    thickness: NumbersLike | None = ...,
    **kwargs: Any,
) -> Path: ...
@overload
def cross(size: NumbersLike, *, thickness: NumbersLike | None = ..., **kwargs: Any) -> Path: ...
@shape(centered=("size",))
def cross(cx: float, cy: float, size: float, *, thickness: float | None = None, **kwargs: Any) -> Polygon:
    """Build a plus sign.

    Parameters
    ----------
    cx, cy : float or point, optional
        Center; leave it out for the origin.
    size : float
        Full width and height of the sign.
    thickness : float, optional
        Width of each arm. Defaults to a third of `size`.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Polygon`.

    Returns
    -------
    Polygon
        The 12-sided outline.

    Raises
    ------
    ValueError
        If `thickness` is not between 0 and `size`.

    See Also
    --------
    star : Another symbol preset.

    Notes
    -----
    The number of positional numbers decides their meaning.
    ``cross(size)`` leaves the center out: the sign sits at the origin.
    A point may replace ``cx, cy`` (``cross((5, 5), 10)``), and a keyword size keeps the positionals as ``cx, cy``.

    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~svgwriter.model.elements.Path`, e.g. ``svg.paths.cross([0, 20], 0, 10)``.

    Examples
    --------
    >>> from svgwriter.library.paths import cross
    >>> len(cross(0, 0, 30).points)
    12
    >>> cross(0, 0, 30, thickness=6).bbox.width
    30.0
    >>> cross(30).bbox.width
    30.0
    """
    thickness = size * CROSS_THICKNESS_RATIO if thickness is None else thickness
    if not 0 < thickness <= size:
        raise ValueError(f"thickness must be between 0 and size, got {thickness}")
    a, b = thickness / 2, size / 2
    outline = [(a, -b), (a, -a), (b, -a), (b, a), (a, a), (a, b), (-a, b), (-a, a), (-b, a), (-b, -a), (-a, -a), (-a, -b)]
    return Polygon([(cx + dx, cy + dy) for dx, dy in outline], **kwargs)
