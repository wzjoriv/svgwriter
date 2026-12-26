"""
Composite shapes registered by name for the CLI and plugins.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, TypeVar, overload

from ..._internal._constants import FULL_TURN
from ..._internal._pathbuilder import PathBuilder
from ...model.elements.core import Element
from ...model.elements.shapes import Path, Polygon
from ..registry import shape
from ._constants import (
    ARROW_HEAD_ANGLE,
    DEFAULT_HEAD_SIZE,
    DEFAULT_INNER_RATIO,
    DEFAULT_STAR_POINTS,
    DEFAULT_TEETH,
    MIN_SIDES,
    QUARTER_TURN,
    TOOTH_DEPTH_PITCH,
    TOOTH_DEPTH_RATIO,
    TOOTH_ROOT,
    TOOTH_TIP,
)
from ._parametric import Star
from ._rounded import rounded_outline

if TYPE_CHECKING:
    from ...types import NumbersLike, PointLike

__all__ = ["arrow", "gear", "regular_polygon", "star"]

E = TypeVar("E", bound=Element)

def _ring(cx: float, cy: float, radii: list[float], rotation: float) -> list[tuple[float, float]]:
    count = len(radii)
    points = []
    for index, radius in enumerate(radii):
        angle = math.radians(rotation + FULL_TURN * index / count)
        points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def _parametric_star(cx: float, cy: float, outer: float, inner: float, sides: int, angle: float, corner_radius: float,
                     *, flatsided: bool, **kwargs: Any) -> Path:
    if corner_radius > 0:
        raise ValueError("corner_radius= does not apply to parametric stars; set Star.rounded instead")
    return Star(cx, cy, outer, inner, sides, angle=angle, flatsided=flatsided, **kwargs)


@overload
def star(
    cx: float,
    cy: float,
    outer: float,
    inner: float | None = ...,
    *,
    tips: int = ...,
    corner_radius: float = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Polygon | Path: ...
@overload
def star(
    center: PointLike,
    outer: float,
    inner: float | None = ...,
    *,
    tips: int = ...,
    corner_radius: float = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Polygon | Path: ...
@overload
def star(
    outer: float,
    inner: float | None = ...,
    *,
    tips: int = ...,
    corner_radius: float = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Polygon | Path: ...
@overload
def star(
    cx: NumbersLike,
    cy: NumbersLike,
    outer: NumbersLike,
    inner: NumbersLike | None = ...,
    *,
    tips: NumbersLike = ...,
    corner_radius: NumbersLike = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Path: ...
@overload
def star(
    outer: NumbersLike,
    inner: NumbersLike | None = ...,
    *,
    tips: NumbersLike = ...,
    corner_radius: NumbersLike = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Path: ...
@shape(centered=("outer",))
def star(
    cx: float,
    cy: float,
    outer: float,
    inner: float | None = None,
    *,
    tips: int = DEFAULT_STAR_POINTS,
    corner_radius: float = 0,
    parametric: bool = False,
    **kwargs: Any,
) -> Polygon | Path:
    """Build a star with *tips* tips, pointing up.

    Parameters
    ----------
    cx, cy : float or point, optional
        Center; leave it out for the origin.
    outer : float
        Radius of the tips.
    inner : float, optional
        Radius of the notches. Defaults to half of `outer`.
    tips : int, optional
        Number of tips. Defaults to 5.
    corner_radius : float, optional
        Radius of the circular fillet at every tip and notch; it shrinks where the star is too small
        for it. Defaults to 0 (sharp).
    parametric : bool, optional
        Return a :class:`Star`, which keeps its parameters: assigning one redraws it, Inkscape's star
        tool edits it, and a saved file opens as a ``Star`` again. Defaults to False.
    **kwargs
        Presentation attributes forwarded to :class:`~vecscript.model.elements.Polygon`
        (:class:`~vecscript.model.elements.Path` when rounded or `parametric`).

    Returns
    -------
    Polygon or Path
        The star, a polygon unless `corner_radius` or `parametric` makes it a path.

    Raises
    ------
    ValueError
        If `parametric` is combined with `corner_radius`.

    See Also
    --------
    regular_polygon : A polygon without notches.
    Star : Edit a parametric star.

    Notes
    -----
    The number of positional numbers decides their meaning.
    ``star(outer)`` and ``star(outer, inner)`` leave the center out: the star sits at the origin.
    A point may replace ``cx, cy`` (``star((5, 5), 10)``), and a keyword size keeps the positionals as ``cx, cy``.

    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~vecscript.model.elements.Path`, e.g. ``vs.paths.star([0, 30, 60], 0, 10)``.

    Examples
    --------
    >>> from vecscript.library.paths import star
    >>> len(star(50, 50, 40).points)
    10
    >>> round(star(50, 50, 40, corner_radius=4).bbox.height, 1)
    64.0
    >>> star(50, 50, 40, parametric=True).get("sodipodi:type")
    'star'
    >>> star(10).bbox.center.x == 0
    True
    >>> shape = star((5, 5), 10, 4)
    >>> len(shape.points)
    10
    """
    if "points" in kwargs:
        raise TypeError("star() takes tips= for the number of tips; points are the vertices")
    inner = outer * DEFAULT_INNER_RATIO if inner is None else inner
    if parametric:
        return _parametric_star(cx, cy, outer, inner, tips, -QUARTER_TURN, corner_radius, flatsided=False, **kwargs)
    vertices = _ring(cx, cy, [outer, inner] * tips, -QUARTER_TURN)
    if corner_radius > 0:
        return rounded_outline(vertices, [corner_radius] * len(vertices), **kwargs)
    return Polygon(vertices, **kwargs)


@overload
def gear(cx: float, cy: float, radius: float, teeth: int = ..., **kwargs: Any) -> Polygon: ...
@overload
def gear(center: PointLike, radius: float, teeth: int = ..., **kwargs: Any) -> Polygon: ...
@overload
def gear(radius: float, teeth: int = ..., **kwargs: Any) -> Polygon: ...
@overload
def gear(cx: NumbersLike, cy: NumbersLike, radius: NumbersLike, teeth: NumbersLike = ..., **kwargs: Any) -> Path: ...
@overload
def gear(radius: NumbersLike, teeth: NumbersLike = ..., **kwargs: Any) -> Path: ...
@shape(centered=("radius",))
def gear(cx: float, cy: float, radius: float, teeth: int = DEFAULT_TEETH, **kwargs: Any) -> Polygon:
    """Build a gear outline with tapered, flat-topped teeth.

    Parameters
    ----------
    cx, cy : float or point, optional
        Center; leave it out for the origin.
    radius : float
        Radius of the tooth tips.
    teeth : int, optional
        Number of teeth. Defaults to 12.
    **kwargs
        Presentation attributes forwarded to :class:`~vecscript.model.elements.Polygon`.

    Returns
    -------
    Polygon
        The gear, four vertices per tooth, the first tooth pointing right. The root circle sits 25% of
        `radius` below the tips, less above 10 teeth so the teeth stay as tall as they are wide.

    See Also
    --------
    star : Another composite polygon.

    Notes
    -----
    The number of positional numbers decides their meaning.
    ``gear(radius)`` and ``gear(radius, teeth)`` leave the center out: the gear sits at the origin.
    A point may replace ``cx, cy`` (``gear((5, 5), 20)``), and a keyword size keeps the positionals as ``cx, cy``.

    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~vecscript.model.elements.Path`, e.g. ``vs.paths.gear([0, 50], 0, 20)``.

    Examples
    --------
    >>> from vecscript.library.paths import gear
    >>> len(gear(0, 0, 20, teeth=8).points)
    32
    >>> shape = gear(20, 8)
    >>> len(shape.points)
    32
    """
    root = radius * (1.0 - min(TOOTH_DEPTH_RATIO, TOOTH_DEPTH_PITCH / teeth))
    corners = ((-TOOTH_TIP / 2, radius), (TOOTH_TIP / 2, radius), ((1 - TOOTH_ROOT) / 2, root),
               ((1 + TOOTH_ROOT) / 2, root))
    pitch = 2 * math.pi / teeth
    points = [(cx + reach * math.cos((tooth + at) * pitch), cy + reach * math.sin((tooth + at) * pitch))
              for tooth in range(teeth) for at, reach in corners]
    return Polygon(points, **kwargs)


@overload
def arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    head: float = ...,
    **kwargs: Any,
) -> Path: ...
@overload
def arrow(
    p1: PointLike,
    p2: PointLike,
    head: float = ...,
    **kwargs: Any,
) -> Path: ...
@overload
def arrow(
    p1: PointLike,
    x2: float,
    y2: float,
    head: float = ...,
    **kwargs: Any,
) -> Path: ...
@overload
def arrow(
    x1: float,
    y1: float,
    p2: PointLike,
    head: float = ...,
    **kwargs: Any,
) -> Path: ...
@overload
def arrow(
    x1: NumbersLike,
    y1: NumbersLike,
    x2: NumbersLike,
    y2: NumbersLike,
    head: NumbersLike = ...,
    **kwargs: Any,
) -> Path: ...
@shape(role="arrow.line", ends=True, sample={"x1": 10, "y1": 50, "x2": 90, "y2": 50})
def arrow(x1: float, y1: float, x2: float, y2: float, head: float = DEFAULT_HEAD_SIZE, **kwargs: Any) -> Path:
    """Build a line with an open arrowhead at ``(x2, y2)``.

    Parameters
    ----------
    x1, y1 : float or point
        Start of the shaft.
    x2, y2 : float or point
        Tip of the arrow. Either end may be a point: ``arrow((0, 0), (10, 5))``.
    head : float, optional
        Length of each head stroke. Defaults to 10.0.
    **kwargs
        Presentation attributes forwarded to :class:`~vecscript.model.elements.Path`;
        ``fill`` defaults to ``"none"``.

    Returns
    -------
    Path
        The arrow as a single path.

    See Also
    --------
    vecscript.library.paths.arrow_marker : An arrowhead as a reusable marker.

    Notes
    -----
    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~vecscript.model.elements.Path`, e.g. ``vs.paths.arrow(0, 0, [10, 20], 0)``.

    Examples
    --------
    >>> from vecscript.library.paths import arrow
    >>> arrow((0, 0), (10, 0)).d == arrow(0, 0, 10, 0).d
    True
    >>> shape = arrow(0, 0, 10, 0)
    >>> shape.to_string(xml_declaration=False, pretty=False)
    '<path d="M0 0 L10 0 M1.3397 5 L10 0 M1.3397 -5 L10 0" fill="none" class="role-arrow-line"/>'
    """
    angle = math.atan2(y2 - y1, x2 - x1)
    spread = math.radians(ARROW_HEAD_ANGLE)
    builder = PathBuilder().move_to(x1, y1).line_to(x2, y2)
    for side in (-1, 1):
        a = angle + math.pi + side * spread
        builder.move_to(x2 + head * math.cos(a), y2 + head * math.sin(a)).line_to(x2, y2)
    kwargs.setdefault("fill", "none")
    return Path(builder, **kwargs)


@overload
def regular_polygon(
    cx: float,
    cy: float,
    radius: float,
    sides: int,
    *,
    rotation: float = ...,
    corner_radius: float = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Polygon | Path: ...
@overload
def regular_polygon(
    center: PointLike,
    radius: float,
    sides: int,
    *,
    rotation: float = ...,
    corner_radius: float = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Polygon | Path: ...
@overload
def regular_polygon(
    radius: float,
    sides: int,
    *,
    rotation: float = ...,
    corner_radius: float = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Polygon | Path: ...
@overload
def regular_polygon(
    cx: NumbersLike,
    cy: NumbersLike,
    radius: NumbersLike,
    sides: NumbersLike,
    *,
    rotation: NumbersLike = ...,
    corner_radius: NumbersLike = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Path: ...
@overload
def regular_polygon(
    radius: NumbersLike,
    sides: NumbersLike,
    *,
    rotation: NumbersLike = ...,
    corner_radius: NumbersLike = ...,
    parametric: bool = ...,
    **kwargs: Any,
) -> Path: ...
@shape(centered=("radius", "sides"), sample={"cx": 50, "cy": 50, "radius": 40, "sides": 6})
def regular_polygon(
    cx: float,
    cy: float,
    radius: float,
    sides: int,
    *,
    rotation: float = 0,
    corner_radius: float = 0,
    parametric: bool = False,
    **kwargs: Any,
) -> Polygon | Path:
    """Build a regular polygon with optionally rounded corners.

    Parameters
    ----------
    cx, cy : float or point, optional
        Center; leave it out for the origin.
    radius : float
        Distance from the center to each corner before rounding.
    sides : int
        Number of sides, at least 3.
    rotation : float, optional
        Clockwise rotation in degrees; the first corner is at the top when 0. Defaults to 0.
    corner_radius : float, optional
        Radius of the circular fillet at every corner. Defaults to 0 (sharp).
    parametric : bool, optional
        Return a flat-sided :class:`Star`, which keeps its parameters (see :func:`star`).
        Defaults to False.
    **kwargs
        Presentation attributes forwarded to :class:`~vecscript.model.elements.Polygon`
        (:class:`~vecscript.model.elements.Path` when rounded or `parametric`).

    Returns
    -------
    Polygon or Path
        The polygon, a path when `corner_radius` rounds it or `parametric` is set.

    Raises
    ------
    ValueError
        If `sides` is below 3, or `parametric` is combined with `corner_radius`.

    See Also
    --------
    star : A polygon with notches.

    Notes
    -----
    The number of positional numbers decides their meaning.
    ``regular_polygon(radius, sides)`` leaves the center out: the polygon sits at the origin.
    A point may replace ``cx, cy`` (``regular_polygon((5, 5), 10, 6)``), and a keyword size keeps the positionals as ``cx, cy``.
    ``regular_polygon(10, sides=6)`` works too.

    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~vecscript.model.elements.Path`, e.g. ``vs.paths.regular_polygon(0, 0, 10, [3, 4, 5])``.

    Examples
    --------
    >>> from vecscript.library.paths import regular_polygon
    >>> len(regular_polygon(0, 0, 10, 6).points)
    6
    >>> regular_polygon(0, 0, 10, 5, corner_radius=2).tag
    'path'
    >>> regular_polygon(0, 0, 10, 6, parametric=True).get("inkscape:flatsided")
    'true'
    >>> len(regular_polygon(10, 6).points)
    6
    >>> shape = regular_polygon((5, 5), 10, 6)
    >>> shape.bbox.center.x
    5.0
    """
    if sides < MIN_SIDES:
        raise ValueError(f"a polygon needs at least {MIN_SIDES} sides, got {sides}")
    if parametric:
        return _parametric_star(cx, cy, radius, radius * math.cos(math.pi / sides), sides, rotation - QUARTER_TURN, corner_radius,
                              flatsided=True, **kwargs)
    vertices = _ring(cx, cy, [radius] * sides, rotation - QUARTER_TURN)
    if corner_radius > 0:
        return rounded_outline(vertices, [corner_radius] * sides, **kwargs)
    return Polygon(vertices, **kwargs)


shape(Polygon.regular, name="polygon")
