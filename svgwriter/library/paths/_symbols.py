"""
Filled symbol presets: heart, callout, cross and rounded rectangles.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, overload

from ..._internal._constants import CALLOUT_SHAPE
from ..._internal._pathbuilder import PathBuilder
from ...model.elements.shapes import Path, Polygon
from ...model.pathdata.data import BBox
from ...model.units.lengths import Length
from ..registry import shape
from ._callouts import Outline, outline_data
from ._constants import (
    CROSS_THICKNESS_RATIO,
    HEART_CURVES,
    HEART_MIDLINE,
    HEART_NOTCH,
)

if TYPE_CHECKING:
    from ...types import NumbersLike, PointLike, RadiusLike

__all__ = ["callout", "corner_radii", "cross", "heart", "rounded_rect"]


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
    >>> shape = heart(10)
    >>> shape.bbox.center.x == 0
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
@shape(role="box", sample={"x": 10, "y": 15, "width": 80, "height": 40, "tail": (25, 85)})
def callout(
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    tail: tuple[float, float],
    shape: str | Outline = CALLOUT_SHAPE,
    corner_radius: float | None = None,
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
        ``"shout"`` (a jagged burst), ``"oval"`` (an ellipse), ``"pointer"`` (a needle of a tail),
        ``"tag"`` (the side toward the tail narrows to a point), ``"wavy"`` (a wavy edge), another name in
        ``svg.registry.callout``, or a function
        ``outline(box, tail, radius)`` returning a path, an element with an outline or path data.
        Defaults to ``"speech"``.
    corner_radius : float, optional
        Radius of the body's corners, for the outlines that round them. Defaults to None, the theme's
        ``callout.radius`` dimension (8 in ``default``).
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
    if corner_radius is None:
        from ...model.theme.theme import Theme

        corner_radius = float(Theme.current().dimensions["callout.radius"])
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
    >>> shape = cross(30)
    >>> shape.bbox.width
    30.0
    """
    thickness = size * CROSS_THICKNESS_RATIO if thickness is None else thickness
    if not 0 < thickness <= size:
        raise ValueError(f"thickness must be between 0 and size, got {thickness}")
    a, b = thickness / 2, size / 2
    outline = [(a, -b), (a, -a), (b, -a), (b, a), (a, a), (a, b), (-a, b), (-a, a), (-b, a), (-b, -a), (-a, -a), (-a, -b)]
    return Polygon([(cx + dx, cy + dy) for dx, dy in outline], **kwargs)


def corner_radii(width: float, height: float, radius: RadiusLike) -> tuple[float, float, float, float]:
    """The four corner radii (top left, top right, bottom right, bottom left), shrunk together like CSS
    ``border-radius`` when two on one side add up to more than that side.

    Parameters
    ----------
    width, height : float
        The rectangle's size.
    radius : length or sequence of 4 lengths
        One radius for every corner, or one per corner; lengths are user units, strings such as ``"2mm"``
        or :class:`~svgwriter.Length`.

    Returns
    -------
    tuple of 4 floats
        The radii that fit, in user units.

    Raises
    ------
    ValueError
        If a radius is negative or there are not one or four of them.

    Examples
    --------
    >>> from svgwriter.library.paths._symbols import corner_radii
    >>> corner_radii(100, 40, 30)
    (20.0, 20.0, 20.0, 20.0)
    >>> corner_radii(100, 40, (10, 0, 5, 0))
    (10.0, 0.0, 5.0, 0.0)
    >>> corner_radii(100, 40, ("0.25in", 0, 0, "0.125in"))
    (24.0, 0.0, 0.0, 12.0)
    """
    parts = (radius,) * 4 if isinstance(radius, str) or not isinstance(radius, Sequence) else tuple(radius)
    radii = tuple(Length.from_string(part).to_user_units() for part in parts)
    if len(radii) != 4:  # noqa: PLR2004
        raise ValueError(f"give one radius or four (top left, top right, bottom right, bottom left), got {len(radii)}")
    if min(radii) < 0:
        raise ValueError(f"corner radii must not be negative, got {radii}")
    top_left, top_right, bottom_right, bottom_left = radii
    sides = ((width, top_left + top_right), (width, bottom_left + bottom_right),
             (height, top_left + bottom_left), (height, top_right + bottom_right))
    factor = min([1.0, *(side / total for side, total in sides if total > 0)])
    return top_left * factor, top_right * factor, bottom_right * factor, bottom_left * factor


@shape(role="box", sample={"x": 10, "y": 25, "width": 80, "height": 50, "corner_radius": 12})
def rounded_rect(x: float, y: float, width: float, height: float, *,
                 corner_radius: RadiusLike = 0, **kwargs: Any) -> Path:
    """Build a rectangle with round corners, each corner its own radius if you like.

    Parameters
    ----------
    x, y : float
        Top-left corner.
    width, height : float
        Size.
    corner_radius : length or sequence of 4 lengths, optional
        One radius for every corner, or ``(top_left, top_right, bottom_right, bottom_left)`` in CSS order, each
        a number of user units, a length string such as ``"2mm"`` or a :class:`~svgwriter.Length`. Radii that
        do not fit shrink together, as CSS ``border-radius`` does. Defaults to 0, square corners.
    **kwargs
        Presentation attributes forwarded to :class:`~svgwriter.model.elements.Path`.

    Returns
    -------
    Path
        The closed outline.

    Raises
    ------
    ValueError
        If a radius is negative or there are not one or four of them.

    See Also
    --------
    RoundedRect : The same shape, keeping its parameters.
    callout : A rounded box with a tail.

    Examples
    --------
    >>> import svgwriter as svg
    >>> card = svg.paths.rounded_rect(0, 0, 80, 40, corner_radius=8)
    >>> card.bbox
    BBox(x=0.0, y=0.0, width=80.0, height=40.0)
    >>> tab = svg.paths.rounded_rect(0, 0, 80, 40, corner_radius=(8, 8, 0, 0))
    >>> pill = svg.paths.rounded_rect(0, 0, 80, 40, corner_radius=100)
    >>> round(pill.bbox.height, 6)
    40.0
    >>> str(svg.paths.rounded_rect(0, 0, 80, 40, corner_radius=("0.25in", 0, 0, 0)).d)
    'M24 0 L80 0 L80 40 L0 40 L0 24 A24 24 0 0 1 24 0 Z'
    """
    top_left, top_right, bottom_right, bottom_left = corner_radii(width, height, corner_radius)
    right, bottom = x + width, y + height
    start = at = (x + top_left, y)
    builder = PathBuilder().move_to(*at)
    for (line_x, line_y), r, (end_x, end_y) in (
            ((right - top_right, y), top_right, (right, y + top_right)),
            ((right, bottom - bottom_right), bottom_right, (right - bottom_right, bottom)),
            ((x + bottom_left, bottom), bottom_left, (x, bottom - bottom_left)),
            ((x, y + top_left), top_left, (x + top_left, y))):
        if (line_x, line_y) not in (at, start):
            builder.line_to(line_x, line_y)
        if r > 0:
            builder.arc_to(r, r, 0, False, True, end_x, end_y)
        at = (end_x, end_y)
    builder.close()
    return Path(builder, **kwargs)
