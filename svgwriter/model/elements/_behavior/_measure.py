"""
Exact measurement for path operands: simplification, stroking, offsets, silhouettes, exact boxes, hit tests, arc length and frames.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast, overload

from ...._internal._boxes import measured_box
from ...._internal._constants import DEFAULT_MITER_LIMIT, MATRIX_3D
from ...._internal._frames import spaced_box
from ...._internal._page import to_page
from ...._internal._providers import provider
from ...pathdata.data import BBox
from ...pathdata.frame import PathFrame
from ...transform.matrix import Point

if TYPE_CHECKING:
    import numpy as np

    from ....types import Cap, Join, LengthLike, PointLike, PointsLike
    from ...pathdata.data import PathData
    from ...units.angles import Angle
    from ..shapes import Path
    from ._geometry import PathOperand

__all__ = ["Measurement"]


if TYPE_CHECKING:
    from ..core import Element as _Host
else:
    _Host = object


class Measurement(_Host):
    """Measuring an outline; mixed into :class:`~svgwriter.model.elements.PathOperand`."""

    __slots__ = ()

    if TYPE_CHECKING:
        def outline(self) -> PathData: ...
        def _result(self, data: PathData) -> Path: ...

    def simplify(self) -> Path:
        """Same area without overlaps or self-intersections (skia).

        Returns
        -------
        Path
            A new ``<path>``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 4, 4).simplify().exact_bbox.width
        4.0
        """
        from ....ops.boolean import simplify

        return self._result(simplify(cast("PathOperand", self)))

    def stroked(
        self,
        width: float | None = None,
        *,
        cap: Cap | None = None,
        join: Join | None = None,
        miter_limit: float | None = None,
    ) -> Path:
        """The stroke as a filled ``<path>`` (skia).

        Unset arguments come from this element's ``stroke-*`` attributes.
        The result is filled with the stroke paint and has no stroke.

        Parameters
        ----------
        width : float, optional
            Stroke width. Defaults to the element's ``stroke-width``, or 1.
        cap : Cap, optional
            Line cap. Defaults to the element's ``stroke-linecap``, or butt.
        join : Join, optional
            Line join. Defaults to the element's ``stroke-linejoin``, or miter.
        miter_limit : float, optional
            Miter limit. Defaults to the element's ``stroke-miterlimit``.

        Returns
        -------
        Path
            A new filled ``<path>``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> outline = svg.line(0, 0, 10, 0, stroke="red").stroked(2)
        >>> outline.exact_bbox.height, outline.get("fill")
        (2.0, 'red')
        """
        from ....ops.measure import stroked
        from ...units.lengths import Length

        width = width if width is not None else Length.from_string(self.get("stroke-width", 1)).to_user_units()
        data = stroked(
            cast("PathOperand", self),
            width,
            cap=cap or str(self.get("stroke-linecap", "butt")),  # type: ignore[arg-type]
            join=join or str(self.get("stroke-linejoin", "miter")),  # type: ignore[arg-type]
            miter_limit=miter_limit if miter_limit is not None else float(self.get("stroke-miterlimit", DEFAULT_MITER_LIMIT)),
        )
        path = self._result(data)
        path.set("fill", self.get("stroke", "black"))
        for name in ("stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "stroke-dasharray"):
            path.discard(name)
        return path

    def offset(self, distance: LengthLike, *, join: Join = "miter", miter_limit: float = DEFAULT_MITER_LIMIT) -> Path:
        """The parallel curve *distance* to the left of the outline's direction of travel, as a new ``<path>``.

        Positive distances go to the left as the outline is drawn (on screen), negative ones to the
        right: rectangles, circles and ellipses are drawn clockwise on screen, so a positive distance
        grows them and a negative one shrinks them. Overlaps at the inside of corners and tight bends
        are cut away; see :func:`svgwriter.ops.offset`.

        Parameters
        ----------
        distance : float, str or Length
            How far, measured in parent coordinates like :attr:`length`.
        join : {"miter", "round", "bevel"}, optional
            How the curve goes around the outside of a corner. Defaults to "miter".
        miter_limit : float, optional
            Longest miter, as a multiple of *distance*, before it becomes a bevel. Defaults to 4.0.

        Returns
        -------
        Path
            The parallel curve, with this element's presentation attributes.

        Raises
        ------
        ValueError
            If *join* is not a known join.

        See Also
        --------
        svgwriter.ops.offset : The same curve as path data.
        stroked : Both sides at once, as an area to fill.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.rect(0, 0, 10, 10, fill="gold").offset(2).d)
        'M-2 -2 L12 -2 L12 12 L-2 12 Z'
        >>> lane = svg.path("M0 0 C40 0 60 40 100 40", stroke="gray", fill="none")
        >>> edge = lane.offset(-6, join="round")
        >>> edge.get("stroke"), edge.at(0)
        ('gray', Point(x=0.0, y=6.0))
        """
        offset = provider("offset").offset

        return self._result(offset(cast("PathOperand", self), to_page(distance, cast("PathOperand", self)),
                                   join=join, miter_limit=miter_limit))

    def silhouette(self, *, holes: bool = True) -> Path:
        """The area this element paints, its fills and strokes merged, as a new ``<path>``.

        A group gives the union of what its shapes paint, each stroke as the area it covers. Outer edges run
        clockwise and the edges of holes counter-clockwise, so ``silhouette().offset(d)`` grows the whole
        drawing by *d*, as a sticker's cut line does. See :func:`svgwriter.ops.silhouette`.

        Parameters
        ----------
        holes : bool, optional
            Keep the holes. Defaults to True; False keeps only the outer edges.

        Returns
        -------
        Path
            The silhouette, filled with this element's fill and without its stroke.

        See Also
        --------
        svgwriter.ops.silhouette : The same outline as path data.
        offset : Grow or shrink it.

        Examples
        --------
        >>> import svgwriter as svg
        >>> badge = svg.group(svg.circle(0, 0, 10, fill="gold"), svg.rect(-4, -4, 8, 8, fill="white"))
        >>> cut = badge.silhouette().offset(3, join="round")
        >>> cut.bbox
        BBox(x=-13.0, y=-13.0, width=26.0, height=26.0)
        """
        path = self._result(provider("silhouette").silhouette(cast("PathOperand", self), holes=holes))
        for name in ("stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit",
                     "stroke-dasharray", "stroke-dashoffset", "stroke-opacity"):
            path.discard(name)
        return path

    @property
    def exact_bbox(self) -> BBox:
        """Tight bounding box of the transformed outline, computed from the curves (skia).

        :attr:`bbox` encloses the local box; this one hugs the curves, so it is
        smaller for rotated or curved outlines. Kept until anything changes, so repeated reads
        cost nothing.

        Returns
        -------
        BBox
            The box in parent coordinates.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(5, 5, 5).exact_bbox
        BBox(x=0.0, y=0.0, width=10.0, height=10.0)
        """
        from ...._internal._boxes import cached_box
        from ....ops.measure import exact_bbox

        box = cached_box(cast("_Host", self), "exact", lambda: exact_bbox(cast("PathOperand", self)))
        if box is None or box.empty:
            box = self._empty_bbox() if hasattr(self, "_empty_bbox") else BBox.empty_at()
        return spaced_box(box, self.parent)  # type: ignore[no-any-return]

    @overload
    def contains(self, x: float, y: float) -> bool: ...
    @overload
    def contains(self, x: PointLike) -> bool: ...
    @overload
    def contains(self, x: PointsLike) -> np.ndarray: ...
    def contains(self, x: Any, y: float | None = None) -> Any:
        """Whether points lie inside the filled outline (skia).

        Parameters
        ----------
        x : float, (float, float), Point or array-like
            The x coordinate with `y`, or a point, or an ``(n, 2)`` array of points,
            in parent coordinates.
        y : float, optional
            The y coordinate when `x` is a number. Defaults to None.

        Returns
        -------
        bool or numpy.ndarray
            True when inside; one boolean per point for an array.

        Examples
        --------
        >>> import numpy as np
        >>> import svgwriter as svg
        >>> r = svg.rect(0, 0, 10, 10)
        >>> r.contains(5, 5), r.contains((20, 5))
        (True, False)
        >>> r.contains(np.array([[1, 1], [11, 1], [9, 9]])).tolist()
        [True, False, True]
        """
        import numpy as np

        from ....ops import to_skia

        if y is not None:
            points = np.array([[float(x), float(y)]])
            single = True
        else:
            points = np.asarray(x, dtype=float)
            single = points.ndim == 1
            points = points.reshape(-1, 2)
        outline = to_skia(self.outline(), fill_rule="evenodd" if str(self.get("fill-rule", "nonzero")) == "evenodd" else "nonzero")
        inside = np.fromiter((outline.contains(px, py) for px, py in points), dtype=bool, count=len(points))
        return bool(inside[0]) if single else inside

    @property
    def length(self) -> float:
        """Length of the outline, like ``getTotalLength()`` (skia).

        Returns
        -------
        float
            The outline length in user units.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 5).length
        30.0
        """
        from ....ops.measure import length

        return length(cast("PathOperand", self))

    def at_length(self, distance: float) -> Point:
        """Point *distance* along the outline, like ``getPointAtLength()`` (skia).

        Parameters
        ----------
        distance : float
            Distance from the start of the outline, in user units.

        Returns
        -------
        Point
            The point on the outline.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 0, 10, 0).at_length(4)
        Point(x=4.0, y=0.0)
        """
        from ....ops.measure import at_length

        return at_length(cast("PathOperand", self), distance)

    def tangent_at_length(self, distance: float) -> Point:
        """The unit direction of travel *distance* along the outline (skia).

        Parameters
        ----------
        distance : float
            Distance from the start of the outline, in user units; clamped to ``0..length``.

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
        tangent_at : The same at a fraction of the length.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 0, 0, 10).tangent_at_length(4)
        Point(x=0.0, y=1.0)
        """
        from ....ops.measure import tangent_at_length

        return tangent_at_length(cast("PathOperand", self), distance)

    def normal_at_length(self, distance: float) -> Point:
        """The unit normal *distance* along the outline: the tangent turned 90 degrees counter-clockwise on screen.

        For outlines drawn clockwise on screen, as rectangles, circles and
        ellipses are, it points outwards.

        Parameters
        ----------
        distance : float
            Distance from the start of the outline, in user units; clamped to ``0..length``.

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
        normal_at : The same at a fraction of the length.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).normal_at_length(5)
        Point(x=0.0, y=-1.0)
        """
        from ....ops.measure import normal_at_length

        return normal_at_length(cast("PathOperand", self), distance)

    def at_angle(self, degrees: float | Angle | str, *, about: PointLike | None = None) -> Point:
        """The point of the outline at an angle from the center: where a ray from there leaves the shape.

        Unlike :meth:`at`, which walks the outline by length, this aims: ``at_angle(-90)`` is the top of a
        circle and ``at_angle(45)`` the point down and to the right, on any shape. On a turned or scaled shape
        the ray is aimed on the page, from the center the shape turns about.

        Parameters
        ----------
        degrees : float, Angle or str
            The ray's direction (numbers are degrees): 0 points right, 90 down the page, as :meth:`rotate`
            turns.
        about : (float, float), optional
            Where the ray starts, in parent coordinates (a point read from another element converts from its
            space). Defaults to None, the center of the element's own box.

        Returns
        -------
        Point
            The point in parent coordinates; on an outline the ray crosses several times (a star, a ring), the
            last crossing.

        Raises
        ------
        ValueError
            If the ray misses the outline.

        See Also
        --------
        at : The point a fraction of the way along the outline.
        svgwriter.model.pathdata.PathData.at_angle : The same on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(50, 50, 20).at_angle(-90)
        Point(x=50.0, y=30.0)
        >>> svg.ellipse(0, 0, 40, 10).at_angle(90)
        Point(x=0.0, y=10.0)
        >>> svg.rect(0, 0, 100, 40).at_angle(45)
        Point(x=70.0, y=40.0)

        Hang labels around a hub, each where its spoke leaves the shape:

        >>> hub = svg.circle(0, 0, 30)
        >>> [tuple(round(v, 3) for v in hub.at_angle(a)) for a in (0, 120, 240)]
        [(30.0, 0.0), (-15.0, 25.981), (-15.0, -25.981)]
        """
        from ...._internal._frames import convert

        outline = self.outline()
        if about is not None:
            point = convert(about, self.parent)  # type: ignore[attr-defined]
            origin = Point(float(point[0]), float(point[1]))
        else:
            origin = self._ray_origin(outline)
        return outline.at_angle(degrees, about=origin)

    def _ray_origin(self, outline: PathData) -> Point:
        """The center of the element's own box where it is drawn: the point it turns about by default."""
        space = self.__dict__.get(MATRIX_3D)
        box = measured_box(self.local_bbox)  # type: ignore[attr-defined]
        if box is None or (space is not None and not space.is_affine):
            drawn = outline.bbox
            return drawn.center if not drawn.empty else Point(0.0, 0.0)
        return self.matrix.map(*box.center)  # type: ignore[attr-defined, no-any-return]

    def frame_at_length(self, distance: float) -> PathFrame:
        """The point, direction of travel, normal and angle *distance* along the outline (skia).

        Parameters
        ----------
        distance : float
            Distance from the start of the outline, in user units; clamped to ``0..length``.

        Returns
        -------
        PathFrame
            The point with the unit tangent, the unit normal (to the left of the direction of travel)
            and the tangent's angle, as :meth:`rotate` takes it.

        Raises
        ------
        ValueError
            If the outline has zero length.

        See Also
        --------
        frame_at : The same at a fraction of the length.
        place_along : Put an element there, facing along the outline.

        Examples
        --------
        >>> import svgwriter as svg
        >>> frame = svg.rect(0, 0, 10, 10).frame_at_length(15)
        >>> frame.point, frame.tangent, frame.normal, frame.angle.degrees
        (Point(x=10.0, y=5.0), Point(x=0.0, y=1.0), Point(x=1.0, y=0.0), 90.0)
        """
        return PathFrame._of(self.at_length(distance), self.tangent_at_length(distance))
