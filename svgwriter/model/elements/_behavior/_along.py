"""
Positions along an outline by fraction of its length, sub-paths, and corner rounding.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, cast

from ...._internal._page import to_page
from ...transform.matrix import Point

if TYPE_CHECKING:
    from collections.abc import Callable

    import numpy as np

    from ....ops.corners import Corner
    from ....types import CornerFilter, Fillet, LengthLike, StampOrient
    from ...pathdata.frame import PathFrame
    from .._accessors import PathEffects
    from ..shapes import Path
    from ._geometry import PathOperand

__all__ = ["AlongPath"]


class AlongPath:
    """Walking an outline; mixed into :class:`~svgwriter.model.elements.PathOperand`.

    Positions are fractions of the total length (0 is the start, 1 the end),
    measured on the outline in parent coordinates.
    """

    __slots__ = ()

    def at(self, t: float) -> Point:
        """The point a fraction *t* of the way along the outline.

        Parameters
        ----------
        t : float
            Fraction of the total length, clamped to 0..1: 0 is where the outline starts, 1 where it
            ends (the same point again on a closed shape). See Notes for where each shape starts.

        Returns
        -------
        Point
            The position.

        Raises
        ------
        ValueError
            If the outline has zero length.

        See Also
        --------
        at_length : The same at a distance along.
        tangent_at : The direction there.

        Notes
        -----
        *t* runs by arc length, the same distance for the same step of *t*, on every shape; it is not
        an angle. Where it starts and which way it runs, on screen (y pointing down):

        - circle and ellipse: t = 0 at the rightmost point ``(cx + rx, cy)``, running clockwise, so
          t = 0.25 is the bottom, 0.5 the left and 0.75 the top. On an ellipse, t = 0.125 is an eighth
          of the way round the outline, not the point at 45 degrees.
        - rect: t = 0 at the top-left corner (``(x + rx, y)`` when the corners are rounded), running
          clockwise: along the top edge to the right first.
        - line: from ``(x1, y1)`` to ``(x2, y2)``.
        - polyline and polygon: from the first point through the points in order; a polygon then closes
          back to the first.
        - path: from its first ``M`` along the commands in order, subpath after subpath; the jumps between
          subpaths add no length.

        Lengths are measured in parent coordinates, so a transform that stretches the shape changes them.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 0, 10, 0).at(0.25)
        Point(x=2.5, y=0.0)
        >>> ring = svg.circle(0, 0, 10)
        >>> [tuple(round(v) + 0 for v in ring.at(t)) for t in (0, 0.25, 0.5, 0.75)]  # right, bottom, left, top
        [(10, 0), (0, 10), (-10, 0), (0, -10)]
        >>> svg.rect(0, 0, 20, 10).at(0.1)  # along the top edge, rightwards
        Point(x=6.0, y=0.0)
        """
        from ....ops.measure import at_length

        return at_length(self, t * self.length)  # type: ignore[arg-type, attr-defined]

    def tangent_at(self, t: float) -> Point:
        """The unit direction of travel a fraction *t* of the way along the outline.

        Parameters
        ----------
        t : float
            Fraction of the total length, clamped to 0..1; where it starts and which way it runs on each
            shape is in the Notes of :meth:`at`.

        Returns
        -------
        Point
            A unit vector.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 0, 0, 10).tangent_at(0.5)
        Point(x=0.0, y=1.0)
        """
        from ....ops.measure import tangent_at_length

        return tangent_at_length(self, t * self.length)  # type: ignore[arg-type, attr-defined]

    def normal_at(self, t: float) -> Point:
        """The unit normal a fraction *t* of the way along: the tangent turned 90 degrees counter-clockwise on screen.

        For outlines drawn clockwise on screen, as rectangles, circles and
        ellipses are, it points outwards.

        Parameters
        ----------
        t : float
            Fraction of the total length, clamped to 0..1, as for :meth:`at`.

        Returns
        -------
        Point
            A unit vector.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 10, 10).normal_at(0.125)
        Point(x=0.0, y=-1.0)
        """
        return self.normal_at_length(t * self.length)  # type: ignore[attr-defined, no-any-return]

    def frame_at(self, t: float) -> PathFrame:
        """The point, direction of travel, normal and angle a fraction *t* of the way along the outline.

        Parameters
        ----------
        t : float
            Fraction of the total length, clamped to 0..1, as for :meth:`at`.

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
        frame_at_length : The same at a distance.
        place_along : Put an element there, facing along the outline.

        Examples
        --------
        >>> import svgwriter as svg
        >>> frame = svg.line(0, 0, 0, 10).frame_at(0.5)
        >>> frame.point, frame.angle
        (Point(x=0.0, y=5.0), Angle(value=90.0, unit='deg'))
        >>> arrow = svg.polygon([(-3, -2), (3, 0), (-3, 2)]).rotate(frame.angle).place(frame.point)
        """
        return self.frame_at_length(t * self.length)  # type: ignore[attr-defined, no-any-return]

    def sample(self, count: int) -> np.ndarray:
        """*count* points evenly spaced along the outline.

        A closed outline is split into *count* equal steps without repeating
        the start; an open one includes both ends.

        Parameters
        ----------
        count : int
            How many points; at least 1.

        Returns
        -------
        numpy.ndarray
            The points in drawing order, shape ``(count, 2)``.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 0, 10, 0).sample(3).tolist()
        [[0.0, 0.0], [5.0, 0.0], [10.0, 0.0]]
        """
        from ....ops.along import sample

        return sample(self, count)  # type: ignore[arg-type]

    def between(self, start: LengthLike = 0.0, end: LengthLike | None = None, *,
                by: Literal["fraction", "length"] = "fraction") -> Path:
        """The part of the outline from *start* to *end*, as a new ``<path>``.

        Parameters
        ----------
        start, end : float, str or Length, optional
            Where the piece begins and ends: fractions of the total length, or
            distances from the start with ``by="length"``. Default to the
            start and the end of the outline.
        by : {"fraction", "length"}, optional
            How *start* and *end* are measured. Defaults to "fraction".

        Returns
        -------
        Path
            The piece, with this element's presentation attributes.

        Raises
        ------
        ValueError
            If *end* comes before *start*, or *by* is unknown.

        Examples
        --------
        >>> import svgwriter as svg
        >>> line = svg.line(0, 0, 10, 0, stroke="red")
        >>> str(line.between(0.2, 0.5).d), str(line.between(1, 4, by="length").d)
        ('M2 0 L5 0', 'M1 0 L4 0')
        """
        from ....ops.measure import between

        if by not in ("fraction", "length"):
            raise ValueError(f"by must be 'fraction' or 'length', got {by!r}")
        total = self.length  # type: ignore[attr-defined]
        low = to_page(start, cast("PathOperand", self)) * (total if by == "fraction" else 1.0)
        high = total if end is None else to_page(end, cast("PathOperand", self)) * (total if by == "fraction" else 1.0)
        return self._result(between(self, low, high))  # type: ignore[arg-type, attr-defined, no-any-return]

    def corners(self) -> list[Corner]:
        """The sharp vertices of the outline.

        Returns
        -------
        list of Corner
            Each corner's vertex number, position and turning angle.

        See Also
        --------
        round_corners : Replace them with fillets.

        Examples
        --------
        >>> import svgwriter as svg
        >>> [(c.index, c.angle.degrees) for c in svg.polyline([(0, 0), (10, 0), (10, 10)]).corners()]
        [(1, 90.0)]
        """
        from ....ops.corners import corners

        return corners(self)  # type: ignore[arg-type]

    def round_corners(self, radius: LengthLike, *, where: CornerFilter = None, fillet: Fillet = "arc") -> Path:
        """A ``<path>`` with sharp corners replaced by fillets of *radius*.

        Parameters
        ----------
        radius : float, str or Length
            Fillet radius; fillets shrink where the sides are too short.
        where : callable, int, iterable of int or None, optional
            Which corners: all (None), those a predicate on `Corner` accepts,
            or one or more vertex numbers from :meth:`corners`. Defaults to None.
        fillet : {"arc", "quad"}, optional
            A circular arc, or a quadratic curve pulled towards the old vertex. Defaults to "arc".

        Returns
        -------
        Path
            The rounded outline, with this element's presentation attributes.

        Raises
        ------
        ValueError
            If a listed vertex is not a corner.

        Examples
        --------
        >>> import svgwriter as svg
        >>> tri = svg.polygon([(0, 0), (10, 0), (0, 10)])
        >>> len(tri.round_corners(1).corners()), len(tri.round_corners(1, where=lambda c: c.angle > svg.deg(100)).corners())
        (0, 1)
        >>> str(svg.polyline([(0, 0), (10, 0), (10, 10)]).round_corners(2, where=1).d)
        'M0 0 L8 0 A2 2 0 0 1 10 2 L10 10'
        """
        from ....ops.corners import round_corners

        return self._result(round_corners(self, to_page(radius, self), where=where, fillet=fillet))  # type: ignore[arg-type, attr-defined, no-any-return]

    def smooth(self, tension: float = 0.0, *, keep: CornerFilter = None) -> Path:
        """A ``<path>`` curving smoothly through this outline's vertices: a polyline of samples drawn as a flowing line.

        Parameters
        ----------
        tension : float, optional
            How tight the curve is, 0 to 1: 0 swings widest through the points, 1 draws the straight lines
            between them. Defaults to 0.
        keep : callable, int, iterable of int or None, optional
            Corners kept sharp: None for none, a predicate on `Corner`, or one or more vertex numbers from
            :meth:`corners`. Defaults to None.

        Returns
        -------
        Path
            The smooth outline, with this element's presentation attributes.

        Raises
        ------
        ValueError
            If *tension* is outside 0 to 1, or a vertex in *keep* is not a corner.

        See Also
        --------
        svgwriter.ops.smooth : The same curve as path data.
        round_corners : Round the corners and keep the straight sides.

        Examples
        --------
        >>> import svgwriter as svg
        >>> wave = svg.polyline([(0, 10), (10, 0), (20, 10), (30, 0)], fill="none", stroke="black").smooth()
        >>> wave.tag, len(wave.corners())
        ('path', 0)
        """
        return self.path_effect("smooth", tension, keep=keep)  # type: ignore[no-any-return]

    def roughen(self, segment: LengthLike | None = None, deviation: LengthLike | None = None, *,
                seed: int = 0) -> Path:
        """A hand-drawn version: the outline broken into short pieces whose ends wobble at random.

        Parameters
        ----------
        segment : float, str or Length, optional
            Length of the pieces. Defaults to None, 4 CSS pixels.
        deviation : float, str or Length, optional
            Largest wobble. Defaults to None, 1.5 CSS pixels.
        seed : int, optional
            Random seed; the same seed draws the same wobble. Defaults to 0.

        Returns
        -------
        Path
            The roughened outline, with this element's presentation attributes.

        Raises
        ------
        ValueError
            If *segment* is not positive.

        See Also
        --------
        svgwriter.ops.roughen : The same effect on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(20, 20, 15, fill="none", stroke="black").roughen(seed=1).tag
        'path'
        """
        from ....ops import roughen

        return self.path_effect.apply(roughen, segment, deviation, seed=seed)  # type: ignore[no-any-return]

    def dash(self, *intervals: LengthLike, offset: LengthLike = 0.0) -> Path:
        """The outline cut into dashes as real geometry, so formats without dash support draw them too.

        Parameters
        ----------
        *intervals : float, str or Length
            Dash and gap lengths, alternating, as in ``stroke-dasharray``. None given means 6 and 4 CSS pixels.
        offset : float, str or Length, optional
            Distance into the pattern where the outline starts. Defaults to 0.

        Returns
        -------
        Path
            The dashes as open paths, with this element's presentation attributes (stroke them).

        Raises
        ------
        ValueError
            If no interval is positive.

        See Also
        --------
        svgwriter.ops.dash : The same effect on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 0, 50, 0, stroke="black").dash(8, 4).tag
        'path'
        """
        from ....ops import dash

        return self.path_effect.apply(dash, *intervals, offset=offset)  # type: ignore[no-any-return]

    def stamp(self, shape: Any, spacing: LengthLike | None = None, *, offset: LengthLike = 0.0,
              orient: StampOrient = "rotate") -> Path:
        """Copies of *shape* repeated along this outline, as one ``<path>``: dots, arrows, ticks, chains.

        Parameters
        ----------
        shape : Element or PathData
            What to repeat, drawn around its own origin (the origin lands on the path).
        spacing : float, str or Length, optional
            Distance between copies. Defaults to None, 10 CSS pixels.
        offset : float, str or Length, optional
            Distance along the outline of the first copy. Defaults to 0.
        orient : {"rotate", "translate", "morph"}, optional
            Turn each copy with the path, keep it upright, or bend it along the path. Defaults to "rotate".

        Returns
        -------
        Path
            The copies, filled with this element's stroke paint when it has one, else its fill.

        Raises
        ------
        ValueError
            If *spacing* is not positive or *orient* is unknown.

        See Also
        --------
        svgwriter.ops.stamp : The same effect on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> arrow = svg.Polygon([(-3, -3), (3, 0), (-3, 3)])
        >>> svg.path("M0 40 C40 0 80 80 120 40", fill="black").stamp(arrow, 12).tag
        'path'
        """
        from ....ops import stamp

        return self.path_effect.apply(stamp, shape, spacing, offset=offset, orient=orient)  # type: ignore[no-any-return]

    def zigzag(self, wavelength: LengthLike | None = None, amplitude: LengthLike | None = None) -> Path:
        """This outline as sharp zigzags swinging *amplitude* to either side, one zig and zag every *wavelength*.

        Parameters
        ----------
        wavelength : float, str or Length, optional
            Length of one zig and zag along the outline. Defaults to None, 8 CSS pixels.
        amplitude : float, str or Length, optional
            How far each point reaches to the side. Defaults to None, 3 CSS pixels.

        Returns
        -------
        Path
            The zigzag outline, with this element's presentation attributes.

        See Also
        --------
        svgwriter.ops.zigzag : The same effect on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 10, 60, 10, stroke="black").zigzag(10, 4).bbox.height
        8.0
        """
        return self.path_effect("zigzag", wavelength, amplitude)  # type: ignore[no-any-return]

    def scallop(self, size: LengthLike | None = None, *, inward: bool = False) -> Path:
        """This outline as a row of half-circle bumps *size* across: a scalloped edge, a cloud, a stamp.

        Parameters
        ----------
        size : float, str or Length, optional
            Width of one scallop along the outline. Defaults to None, 8 CSS pixels.
        inward : bool, optional
            Bite the scallops into the shape instead of bulging out. Defaults to False.

        Returns
        -------
        Path
            The scalloped outline, with this element's presentation attributes.

        See Also
        --------
        svgwriter.ops.scallop : The same effect on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.rect(0, 0, 40, 40, fill="gold").scallop(10).bbox.width > 40
        True
        """
        return self.path_effect("scallop", size, inward=inward)  # type: ignore[no-any-return]

    def sketch(self, passes: int | None = None, deviation: LengthLike | None = None, *, seed: int = 0) -> Path:
        """This outline drawn over *passes* times by an unsteady hand, each stroke wobbling its own way.

        Parameters
        ----------
        passes : int, optional
            Strokes drawn over each other, at least 1. Defaults to None, 2.
        deviation : float, str or Length, optional
            Largest wobble of a stroke. Defaults to None, 1.5 CSS pixels.
        seed : int, optional
            Random seed; the same seed draws the same strokes. Defaults to 0.

        Returns
        -------
        Path
            Every stroke in one path, with this element's presentation attributes.

        See Also
        --------
        svgwriter.ops.sketch : The same effect on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.circle(20, 20, 15, fill="none", stroke="black").sketch(3, seed=1).tag
        'path'
        """
        return self.path_effect("sketch", passes, deviation, seed=seed)  # type: ignore[no-any-return]

    def dotted(self, spacing: LengthLike | None = None, radius: LengthLike | None = None) -> Path:
        """Round dots every *spacing* along this outline as filled shapes, painted with its stroke.

        Parameters
        ----------
        spacing : float, str or Length, optional
            Distance between dot centers. Defaults to None, 6 CSS pixels.
        radius : float, str or Length, optional
            Dot radius. Defaults to None, 1.5 CSS pixels.

        Returns
        -------
        Path
            The dots, filled with this element's stroke paint.

        See Also
        --------
        svgwriter.ops.dotted : The same effect on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dots = svg.line(0, 0, 60, 0, stroke="teal").dotted(10)
        >>> dots.get("fill"), dots.get("stroke")
        ('teal', 'none')
        """
        return self.path_effect("dotted", spacing, radius)  # type: ignore[no-any-return]

    @property
    def path_effect(self) -> PathEffects:
        """Path effects for this element's outline; each returns a new ``<path>`` and leaves this one as it is.

        ``el.path_effect.roughen(seed=1)`` or, with the name as data, ``el.path_effect("roughen", seed=1)``.
        The built-in effects are ``roughen``, ``dash``, ``smooth``, ``stamp``, ``taper``, ``wiggle``, ``zigzag``,
        ``scallop``, ``sketch``, ``dotted`` and ``round_corners``; ones registered with
        :data:`svgwriter.registry.path_effect` appear too. Effects registered with ``fills=True`` return an
        outline to fill, so the stroke paint becomes the fill.

        Returns
        -------
        PathEffects
            The path effects, bound to this element.

        Raises
        ------
        svgwriter.errors.UnknownNameError
            From the call form, if no effect has that name.

        Examples
        --------
        >>> import svgwriter as svg
        >>> ring = svg.circle(20, 20, 15, fill="none", stroke="black")
        >>> ring.path_effect("roughen", seed=1).tag, ring.path_effect.dash(4, 2).tag
        ('path', 'path')
        """
        from .._accessors import PathEffects

        return PathEffects(self)

    def taper(self, *widths: LengthLike | Callable[[float], float], samples: int = 64) -> Path:
        """A brush stroke along this line: its width changes from start to end, drawn as a filled outline.

        Parameters
        ----------
        *widths : float, str, Length or callable
            Widths spread evenly along the line: ``taper(0, 8, 0)`` swells in the middle, ``taper(6, 0)``
            thins to a point, one width gives an even stroke; or one function of the position ``0..1``. None
            given means 1, 6 and 1 CSS pixels.
        samples : int, optional
            Points taken along each part of the line. Defaults to 64.

        Returns
        -------
        Path
            The outline, filled with this element's stroke paint.

        See Also
        --------
        svgwriter.ops.taper : The same effect on path data.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.path("M0 20 C40 0 80 40 120 20", stroke="navy").taper(0, 8, 0).get("fill"))
        'navy'
        """
        from ....ops import taper

        return self.path_effect.apply(taper, *widths, samples=samples)  # type: ignore[no-any-return]
