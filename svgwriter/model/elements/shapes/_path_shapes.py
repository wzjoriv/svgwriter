"""
Whole shapes as subpaths of ``<path>``: ``circle``, ``rect``, ``polygon``, ..., every ``svg.paths`` shape and
every shape registered with ``svg.registry.shape``.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Iterator
from typing import TYPE_CHECKING, Any, Literal

from ...._internal._broadcast import broadcast
from ...._internal._lazy import lazy_numpy
from ...._internal._typing import Self
from ...pathdata.data import PathData

if TYPE_CHECKING:
    import numpy as np

    from ....types import NumbersLike, PointsLike
    from ..core import Element
else:
    np = lazy_numpy(globals())

__all__ = ["PathShapes"]


@functools.cache
def _keywords(function: Callable[..., Any]) -> frozenset[str]:
    """The named parameters of *function*: what a path drawing method may forward to it."""
    kinds = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    return frozenset(p.name for p in inspect.signature(function).parameters.values() if p.kind in kinds)


def _point_sets(points: PointsLike) -> Iterator[Any]:
    """One point array per subpath: an ``(N, 2)`` array is one, ``(K, N, 2)`` or a list of arrays are several."""
    try:
        array = np.asarray(points, dtype=float)
    except ValueError:  # ragged: point lists of different lengths
        yield from points
        return
    yield from (array if array.ndim == 3 else [points])


class PathShapes:
    """Whole shapes appended as subpaths; mixed into :class:`~svgwriter.model.elements.shapes.Path`.

    Every method adds closed (or open, for lines) subpaths to ``d`` and returns the path, so shapes chain
    into one ``<path>``: ``svg.path().star(0, 0, 10).circle(30, 0, 3)``. Numeric arguments broadcast
    (numpy rules), one subpath per item. A path has one style, so the methods take geometry only: style
    the path itself (``svg.path(fill="gold")``).
    """

    __slots__ = ()

    if TYPE_CHECKING:
        d: PathData

    def _append(self, data: Iterator[Any] | list[Any] | PathData) -> Self:
        self.attributes["d"] = PathData((*self.d, *data))  # type: ignore[attr-defined]
        return self

    def _primitive(self, make: Callable[..., Element], **values: Any) -> Self:
        items = broadcast(values) or [values]
        return self._append([command for item in items for command in make(**item).outline()])

    def _library(self, function: Callable[..., Element], name: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Self:
        allowed = _keywords(function)
        for key in kwargs:
            if key not in allowed:
                raise TypeError(f"path.{name}() takes geometry only, not {key}=; a path has one style, so set it "
                                f"on the path: svg.path({key}=...)")
        return self._append(function(*args, **kwargs).outline())

    def _named(self, name: str, **kwargs: Any) -> Self:
        from ....library import paths

        return self._library(getattr(paths, name), name, (), {k: v for k, v in kwargs.items() if v is not None})

    def circle(self, cx: NumbersLike, cy: NumbersLike, r: NumbersLike) -> Self:
        """Append a circle as a closed subpath of two half arcs, starting at its leftmost point.

        Parameters
        ----------
        cx, cy : float or array_like
            Center; arrays broadcast, one circle per item.
        r : float or array_like
            Radius.

        Returns
        -------
        Path
            This path, for chaining.

        See Also
        --------
        ellipse : Different radii along x and y.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path().circle(5, 5, 5).d)
        'M10 5 A5 5 0 0 1 0 5 A5 5 0 0 1 10 5 Z'
        >>> len(svg.path().circle([0, 10, 20], 0, 2).d.subpaths())
        3
        """
        from ._circle import Circle

        return self._primitive(Circle, cx=cx, cy=cy, r=r)

    def ellipse(self, cx: NumbersLike, cy: NumbersLike, rx: NumbersLike, ry: NumbersLike) -> Self:
        """Append an axis-aligned ellipse as a closed subpath.

        Parameters
        ----------
        cx, cy : float or array_like
            Center; arrays broadcast, one ellipse per item.
        rx, ry : float or array_like
            Radii along x and y.

        Returns
        -------
        Path
            This path, for chaining.

        See Also
        --------
        circle : Equal radii.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path().ellipse(0, 0, 4, 2).d)
        'M4 0 A4 2 0 0 1 -4 0 A4 2 0 0 1 4 0 Z'
        """
        from ._ellipse import Ellipse

        return self._primitive(Ellipse, cx=cx, cy=cy, rx=rx, ry=ry)

    def rect(self, x: NumbersLike, y: NumbersLike, width: NumbersLike, height: NumbersLike, *,
             rx: NumbersLike | None = None, ry: NumbersLike | None = None) -> Self:
        """Append a rectangle, optionally with rounded corners, as a closed subpath.

        Parameters
        ----------
        x, y : float or array_like
            Top-left corner; arrays broadcast, one rectangle per item.
        width, height : float or array_like
            Size.
        rx, ry : float or array_like, optional
            Corner radii, as on ``<rect>`` (one given sets both). Defaults to None (square corners).

        Returns
        -------
        Path
            This path, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path().rect(0, 0, 4, 3).d)
        'M0 0 H4 V3 H0 Z'
        >>> str(svg.path().rect([0, 10], 0, 4, 3).d)
        'M0 0 H4 V3 H0 Z M10 0 H14 V3 H10 Z'
        """
        from ._rect import Rect

        return self._primitive(lambda **v: Rect(**{k: value for k, value in v.items() if value is not None}),
                               x=x, y=y, width=width, height=height, rx=rx, ry=ry)

    def line(self, x1: NumbersLike, y1: NumbersLike, x2: NumbersLike, y2: NumbersLike) -> Self:
        """Append a straight segment as an open subpath.

        Parameters
        ----------
        x1, y1 : float or array_like
            Start; arrays broadcast, one segment per item.
        x2, y2 : float or array_like
            End.

        Returns
        -------
        Path
            This path, for chaining.

        See Also
        --------
        polyline : Several connected segments.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path().line(0, [0, 5], 10, [0, 5]).d)
        'M0 0 L10 0 M0 5 L10 5'
        """
        from ._line import Line

        return self._primitive(Line, x1=x1, y1=y1, x2=x2, y2=y2)

    def polygon(self, points: PointsLike) -> Self:
        """Append a closed polygon through *points*.

        Parameters
        ----------
        points : array_like
            An ``(N, 2)`` array of vertices; a ``(K, N, 2)`` array or a list of point arrays appends one polygon
            per item.

        Returns
        -------
        Path
            This path, for chaining.

        See Also
        --------
        regular_polygon : Equal sides around a center.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path().polygon([(0, 0), (4, 0), (2, 3)]).d)
        'M0 0 L4 0 L2 3 Z'
        """
        from ._polygon import Polygon

        return self._append([c for points_ in _point_sets(points) for c in Polygon(points_).outline()])

    def polyline(self, points: PointsLike) -> Self:
        """Append an open polyline through *points*.

        Parameters
        ----------
        points : array_like
            An ``(N, 2)`` array of vertices; a ``(K, N, 2)`` array or a list of point arrays appends one polyline
            per item.

        Returns
        -------
        Path
            This path, for chaining.

        See Also
        --------
        polygon : The closed form.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path().polyline([(0, 0), (4, 0), (2, 3)]).d)
        'M0 0 L4 0 L2 3'
        """
        from ._poly import Polyline

        return self._append([c for points_ in _point_sets(points) for c in Polyline(points_).outline()])

    def star(self, cx: NumbersLike, cy: NumbersLike, outer: NumbersLike, inner: NumbersLike | None = None,
             *, points: NumbersLike | None = None, corner_radius: NumbersLike | None = None) -> Self:
        """Append a star pointing up (:func:`svgwriter.paths.star`).

        Parameters
        ----------
        cx, cy : float or array_like
            Center; arrays broadcast, one star per item.
        outer : float or array_like
            Radius of the tips.
        inner : float or array_like, optional
            Radius of the notches. Defaults to None (half of `outer`).
        points : int or array_like, optional
            Number of tips. Defaults to None (5).
        corner_radius : float or array_like, optional
            Fillet radius at every tip and notch. Defaults to None (sharp).

        Returns
        -------
        Path
            This path, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> len(svg.path().star(0, 0, 10).star(30, 0, 10, points=6).d.subpaths())
        2
        """
        return self._named("star", cx=cx, cy=cy, outer=outer, inner=inner, points=points, corner_radius=corner_radius)

    def regular_polygon(self, cx: NumbersLike, cy: NumbersLike, radius: NumbersLike, sides: NumbersLike, *,
                        rotation: NumbersLike | None = None, corner_radius: NumbersLike | None = None) -> Self:
        """Append a regular polygon (:func:`svgwriter.paths.regular_polygon`).

        Parameters
        ----------
        cx, cy : float or array_like
            Center; arrays broadcast, one polygon per item.
        radius : float or array_like
            Distance from the center to each corner.
        sides : int or array_like
            Number of sides, at least 3.
        rotation : float or array_like, optional
            Clockwise rotation in degrees. Defaults to None (first corner at the top).
        corner_radius : float or array_like, optional
            Fillet radius at every corner. Defaults to None (sharp).

        Returns
        -------
        Path
            This path, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> len(svg.path().regular_polygon([0, 30, 60], 0, 10, [3, 4, 5]).d.subpaths())
        3
        """
        return self._named("regular_polygon", cx=cx, cy=cy, radius=radius, sides=sides, rotation=rotation, corner_radius=corner_radius)

    def gear(self, cx: NumbersLike, cy: NumbersLike, radius: NumbersLike, teeth: NumbersLike | None = None) -> Self:
        """Append a gear outline (:func:`svgwriter.paths.gear`).

        Parameters
        ----------
        cx, cy : float or array_like
            Center; arrays broadcast, one gear per item.
        radius : float or array_like
            Radius of the tooth tips.
        teeth : int or array_like, optional
            Number of teeth. Defaults to None (12).

        Returns
        -------
        Path
            This path, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> len(svg.path().gear(0, 0, 20, teeth=8).d)
        33
        """
        return self._named("gear", cx=cx, cy=cy, radius=radius, teeth=teeth)

    def arrow(self, x1: NumbersLike, y1: NumbersLike, x2: NumbersLike, y2: NumbersLike,
              head: NumbersLike | None = None) -> Self:
        """Append a line with an open arrowhead at ``(x2, y2)`` (:func:`svgwriter.paths.arrow`).

        Parameters
        ----------
        x1, y1 : float or array_like
            Start of the shaft; arrays broadcast, one arrow per item.
        x2, y2 : float or array_like
            Tip of the arrow.
        head : float or array_like, optional
            Length of each head stroke. Defaults to None (10).

        Returns
        -------
        Path
            This path, for chaining; the arrow is open, so stroke the path.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path().arrow(0, 0, 10, 0).d)
        'M0 0 L10 0 M1.3397 5 L10 0 M1.3397 -5 L10 0'
        """
        return self._named("arrow", x1=x1, y1=y1, x2=x2, y2=y2, head=head)

    def heart(self, cx: NumbersLike, cy: NumbersLike, size: NumbersLike) -> Self:
        """Append a heart (:func:`svgwriter.paths.heart`).

        Parameters
        ----------
        cx, cy : float or array_like
            Center; arrays broadcast, one heart per item.
        size : float or array_like
            Width of the heart.

        Returns
        -------
        Path
            This path, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> round(svg.path().heart(0, 0, 10).bbox.width, 1)
        10.0
        """
        return self._named("heart", cx=cx, cy=cy, size=size)

    def callout(self, x: NumbersLike, y: NumbersLike, width: NumbersLike, height: NumbersLike, *,
                tail: tuple[float, float], shape: Any = None, corner_radius: NumbersLike | None = None) -> Self:
        """Append a speech bubble whose tail points at *tail* (:func:`svgwriter.paths.callout`).

        Parameters
        ----------
        x, y : float or array_like
            Top-left corner of the body; arrays broadcast, one bubble per item.
        width, height : float or array_like
            Size of the body.
        tail : (float, float)
            The point the tail touches.
        shape : str or callable, optional
            The outline (see :func:`svgwriter.paths.callout`). Defaults to None (``"speech"``).
        corner_radius : float or array_like, optional
            Radius of the body's corners. Defaults to None (8).

        Returns
        -------
        Path
            This path, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.path().callout(0, 0, 100, 40, tail=(20, 70)).bbox.height
        70.0
        """
        return self._named("callout", x=x, y=y, width=width, height=height, tail=tail, shape=shape, corner_radius=corner_radius)

    def cross(self, cx: NumbersLike, cy: NumbersLike, size: NumbersLike, *, thickness: NumbersLike | None = None) -> Self:
        """Append a plus sign (:func:`svgwriter.paths.cross`).

        Parameters
        ----------
        cx, cy : float or array_like
            Center; arrays broadcast, one cross per item.
        size : float or array_like
            Width and height.
        thickness : float or array_like, optional
            Width of the bars. Defaults to None (a third of `size`).

        Returns
        -------
        Path
            This path, for chaining.

        Examples
        --------
        >>> import svgwriter as svg
        >>> len(svg.path().cross(0, 0, 9).d)
        13
        """
        return self._named("cross", cx=cx, cy=cy, size=size, thickness=thickness)

    def grid(self, x: NumbersLike, y: NumbersLike, width: NumbersLike, height: NumbersLike, *,
             rows: NumbersLike | None = None, columns: NumbersLike | None = None,
             spacing: float | tuple[float, float] | None = None) -> Self:
        """Append graph-paper lines (:func:`svgwriter.paths.grid`).

        Parameters
        ----------
        x, y : float or array_like
            Top-left corner; arrays broadcast, one grid per item.
        width, height : float or array_like
            Size.
        rows, columns : int or array_like, optional
            Number of cells down and across. Defaults to None (one, unless `spacing` is given).
        spacing : float or (float, float), optional
            Distance between lines instead of counts. Defaults to None.

        Returns
        -------
        Path
            This path, for chaining; the lines are open, so stroke the path.

        Examples
        --------
        >>> import svgwriter as svg
        >>> len(svg.path().grid(0, 0, 10, 10, rows=2, columns=2).d.subpaths())
        6
        """
        return self._named("grid", x=x, y=y, width=width, height=height, rows=rows, columns=columns, spacing=spacing)

    def spiral(self, cx: NumbersLike, cy: NumbersLike, *, turns: NumbersLike, start_radius: NumbersLike,
               end_radius: NumbersLike) -> Self:
        """Append an Archimedean spiral (:func:`svgwriter.paths.spiral`).

        Parameters
        ----------
        cx, cy : float or array_like
            Center; arrays broadcast, one spiral per item.
        turns : float or array_like
            Number of turns.
        start_radius, end_radius : float or array_like
            Radius at the start and at the end.

        Returns
        -------
        Path
            This path, for chaining; the spiral is open, so stroke the path.

        Examples
        --------
        >>> import svgwriter as svg
        >>> len(svg.path().spiral(0, 0, turns=[1, 2], start_radius=1, end_radius=9).d.subpaths())
        2
        """
        return self._named("spiral", cx=cx, cy=cy, turns=turns, start_radius=start_radius, end_radius=end_radius)

    def wave(self, x: NumbersLike, y: NumbersLike, width: NumbersLike, *, amplitude: NumbersLike,
             wavelength: NumbersLike, kind: Literal["sine", "triangle", "square"] | None = None) -> Self:
        """Append a periodic line along a horizontal axis (:func:`svgwriter.paths.wave`).

        Parameters
        ----------
        x, y : float or array_like
            Start of the axis; arrays broadcast, one wave per item.
        width : float or array_like
            Length of the axis.
        amplitude : float or array_like
            Height of the crests above the axis.
        wavelength : float or array_like
            Length of one period.
        kind : {"sine", "triangle", "square"}, optional
            The wave form. Defaults to None (``"sine"``).

        Returns
        -------
        Path
            This path, for chaining; the wave is open, so stroke the path.

        Examples
        --------
        >>> import svgwriter as svg
        >>> len(svg.path().wave(0, [0, 20, 40], 100, amplitude=5, wavelength=25).d.subpaths())
        3
        """
        return self._named("wave", x=x, y=y, width=width, amplitude=amplitude, wavelength=wavelength, kind=kind)
