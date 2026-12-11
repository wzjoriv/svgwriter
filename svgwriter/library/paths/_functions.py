"""
Small conveniences: themed presets of the basic shapes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, overload

from ..._internal._broadcast import broadcast_shape
from ..._internal._component import recorded
from ..._internal._points import centered
from ..._internal._roles import with_role
from ...model.elements.shapes import Circle, Line, Path, Rect
from ._constants import DASH_PATTERN, DOT_RADIUS, FALLBACK_INK

if TYPE_CHECKING:
    from ...types import NumbersLike, PointLike

__all__ = ["dashed_line", "dot", "outline"]


@overload
def outline(x: float, y: float, width: float, height: float, **kwargs: Any) -> Rect: ...
@overload
def outline(
    x: NumbersLike,
    y: NumbersLike,
    width: NumbersLike,
    height: NumbersLike,
    **kwargs: Any,
) -> Path: ...
@recorded("outline", category="shapes", preview=(0, 0, 40, 24))
@broadcast_shape
def outline(x: float, y: float, width: float, height: float, **kwargs: Any) -> Rect:
    """An unfilled rectangle with the theme role ``"outline"``.

    Parameters
    ----------
    x, y : float
        Top-left corner.
    width, height : float
        Size.
    **kwargs
        Forwarded to :class:`~svgwriter.model.elements.Rect`; presentation attributes keep priority over the role.

    Returns
    -------
    Rect
        The rectangle; unfilled and black-stroked when written without a document theme.

    Notes
    -----
    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~svgwriter.model.elements.Path`, e.g. ``svg.paths.outline([0, 20], 0, 10, 10)``.

    Examples
    --------
    >>> from svgwriter.library.paths import outline
    >>> outline(0, 0, 5, 5).to_string(plain=True, xml_declaration=False, pretty=False)
    '<rect x="0" y="0" width="5" height="5" fill="none" stroke="black" class="role-outline"/>'
    """
    return with_role(Rect(x, y, width, height, **kwargs), "outline", kwargs, {"fill": "none", "stroke": FALLBACK_INK})


@overload
def dashed_line(x1: float, y1: float, x2: float, y2: float, **kwargs: Any) -> Line: ...
@overload
def dashed_line(
    x1: NumbersLike,
    y1: NumbersLike,
    x2: NumbersLike,
    y2: NumbersLike,
    **kwargs: Any,
) -> Path: ...
@recorded("dashed_line", category="shapes", preview=(0, 0, 60, 20))
@broadcast_shape
def dashed_line(x1: float, y1: float, x2: float, y2: float, **kwargs: Any) -> Line:
    """A dashed line with the theme role ``"line"``.

    Parameters
    ----------
    x1, y1, x2, y2 : float
        End points.
    **kwargs
        Forwarded to :class:`~svgwriter.model.elements.Line`; presentation attributes keep priority over the role.

    Returns
    -------
    Line
        The line, dashed ``4 2``; black when written without a document theme.

    Notes
    -----
    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~svgwriter.model.elements.Path`, e.g. ``svg.paths.dashed_line(0, [0, 5, 10], 100, [0, 5, 10])``.

    Examples
    --------
    >>> from svgwriter.library.paths import dashed_line
    >>> line = dashed_line(0, 0, 10, 0, stroke="red")
    >>> line.style["stroke"], line.get("stroke-dasharray")
    ('red', (4, 2))
    """
    line = with_role(Line(x1, y1, x2, y2, **kwargs), "line", kwargs, {"stroke": FALLBACK_INK})
    if "stroke-dasharray" not in line.style:
        line.attributes["stroke-dasharray"] = DASH_PATTERN   # a fallback the role may restyle
    return line


@overload
def dot(cx: float, cy: float, r: float = ..., **kwargs: Any) -> Circle: ...
@overload
def dot(center: PointLike, r: float = ..., **kwargs: Any) -> Circle: ...
@overload
def dot(r: float = ..., **kwargs: Any) -> Circle: ...
@overload
def dot(cx: NumbersLike, cy: NumbersLike, r: NumbersLike = ..., **kwargs: Any) -> Path: ...
@overload
def dot(r: NumbersLike = ..., **kwargs: Any) -> Path: ...
@centered(())
@recorded("dot", category="shapes", preview=(0, 0, 6))
@broadcast_shape
def dot(cx: float, cy: float, r: float = DOT_RADIUS, **kwargs: Any) -> Circle:
    """A small filled circle with the theme role ``"dot"``.

    Parameters
    ----------
    cx, cy : float or point, optional
        Center; leave it out for the origin.
    r : float, optional
        Radius. Defaults to 2.
    **kwargs
        Forwarded to :class:`~svgwriter.model.elements.Circle`; presentation attributes keep priority over the role.

    Returns
    -------
    Circle
        The circle.

    Notes
    -----
    The number of positional numbers decides their meaning.
    ``dot()`` and ``dot(r)`` sit at the origin.
    A point may replace ``cx, cy`` (``dot((5, 5))``), and a keyword size keeps the positionals as ``cx, cy``.

    Numeric arguments broadcast (numpy rules): arrays draw one subpath per item and return a single
    :class:`~svgwriter.model.elements.Path`, e.g. ``svg.paths.dot([0, 10, 20], 0)``.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(10, 10, theme="dark")
    >>> doc += svg.paths.dot(5, 5)
    >>> ".role-dot { fill:#b45309" in doc.to_string()
    True
    >>> svg.paths.dot(r=3).get("r")
    3
    """
    return with_role(Circle(cx, cy, r, **kwargs), "dot", kwargs)
