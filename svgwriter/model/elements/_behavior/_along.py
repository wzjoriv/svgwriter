"""
Positions along an outline by fraction of its length, sub-paths, and corner rounding.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal, cast

from ...._internal._page import to_page
from ...transform.matrix import Point

if TYPE_CHECKING:
    from collections.abc import Callable

    from ....ops.corners import Corner
    from ....types import CornerFilter, Fillet, StampOrient
    from ...units.lengths import Length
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
            Fraction of the total length, clamped to 0..1.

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
        tangent_at : The direction there.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 0, 10, 0).at(0.25)
        Point(x=2.5, y=0.0)
        """
        from ....ops.measure import at_length

        return at_length(self, t * self.length)  # type: ignore[arg-type, attr-defined]

    def tangent_at(self, t: float) -> Point:
        """The unit direction of travel a fraction *t* of the way along the outline.

        Parameters
        ----------
        t : float
            Fraction of the total length, clamped to 0..1.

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
            Fraction of the total length, clamped to 0..1.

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

    def sample(self, count: int) -> list[Point]:
        """*count* points evenly spaced along the outline.

        A closed outline is split into *count* equal steps without repeating
        the start; an open one includes both ends.

        Parameters
        ----------
        count : int
            How many points; at least 1.

        Returns
        -------
        list of Point
            The points in drawing order.

        Examples
        --------
        >>> import svgwriter as svg
        >>> svg.line(0, 0, 10, 0).sample(3)
        [Point(x=0.0, y=0.0), Point(x=5.0, y=0.0), Point(x=10.0, y=0.0)]
        """
        from ....ops.along import sample

        return sample(self, count)  # type: ignore[arg-type]

    def between(self, start: Length | float = 0.0, end: Length | float | None = None, *,
                by: Literal["fraction", "length"] = "fraction") -> Path:
        """The part of the outline from *start* to *end*, as a new ``<path>``.

        Parameters
        ----------
        start, end : float or Length, optional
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
        from ....ops.measure import segment

        if by not in ("fraction", "length"):
            raise ValueError(f"by must be 'fraction' or 'length', got {by!r}")
        total = self.length  # type: ignore[attr-defined]
        low = to_page(start, cast("PathOperand", self)) * (total if by == "fraction" else 1.0)
        high = total if end is None else to_page(end, cast("PathOperand", self)) * (total if by == "fraction" else 1.0)
        return self._result(segment(self, low, high))  # type: ignore[arg-type, attr-defined, no-any-return]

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

    def round_corners(self, radius: Length | float, *, where: CornerFilter = None, fillet: Fillet = "arc") -> Path:
        """A ``<path>`` with sharp corners replaced by fillets of *radius*.

        Parameters
        ----------
        radius : float or Length
            Fillet radius; fillets shrink where the sides are too short.
        where : callable, iterable of int or None, optional
            Which corners: all (None), those a predicate on `Corner` accepts,
            or vertex numbers from :meth:`corners`. Defaults to None.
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
        >>> len(tri.round_corners(1).corners()), len(tri.round_corners(1, where=lambda c: c.angle > 100).corners())
        (0, 1)
        """
        from ....ops.corners import round_corners

        return self._result(round_corners(self, to_page(radius, self), where=where, fillet=fillet))  # type: ignore[arg-type, attr-defined, no-any-return]

    def roughen(self, segment: Length | float | None = None, deviation: Length | float | None = None, *,
                seed: int = 0) -> Path:
        """A hand-drawn version: the outline broken into short pieces whose ends wobble at random.

        Parameters
        ----------
        segment : float or Length, optional
            Length of the pieces. Defaults to None, 4 CSS pixels.
        deviation : float or Length, optional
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

    def dash(self, *intervals: Length | float, offset: Length | float = 0.0) -> Path:
        """The outline cut into dashes as real geometry, so formats without dash support draw them too.

        Parameters
        ----------
        *intervals : float or Length
            Dash and gap lengths, alternating, as in ``stroke-dasharray``. None given means 6 and 4 CSS pixels.
        offset : float or Length, optional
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

    def stamp(self, shape: Any, spacing: Length | float | None = None, *, offset: Length | float = 0.0,
              orient: StampOrient = "rotate") -> Path:
        """Copies of *shape* repeated along this outline, as one ``<path>``: dots, arrows, ticks, chains.

        Parameters
        ----------
        shape : Element or PathData
            What to repeat, drawn around its own origin (the origin lands on the path).
        spacing : float or Length, optional
            Distance between copies. Defaults to None, 10 CSS pixels.
        offset : float or Length, optional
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

    @property
    def path_effect(self) -> PathEffects:
        """Path effects for this element's outline; each returns a new ``<path>`` and leaves this one as it is.

        ``el.path_effect.roughen(seed=1)`` or, with the name as data, ``el.path_effect("roughen", seed=1)``.
        The built-in effects are ``roughen``, ``dash``, ``stamp`` and ``taper``; ones registered with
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

    def taper(self, *widths: Length | float | Callable[[float], float], samples: int = 64) -> Path:
        """A brush stroke along this line: its width changes from start to end, drawn as a filled outline.

        Parameters
        ----------
        *widths : float, Length or callable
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

    def round_corner(self, index: int, radius: Length | float, *, fillet: Fillet = "arc") -> Path:
        """A ``<path>`` with the corner at vertex *index* rounded.

        Parameters
        ----------
        index : int
            The vertex number, as :meth:`corners` reports it.
        radius : float or Length
            Fillet radius.
        fillet : {"arc", "quad"}, optional
            A circular arc or a quadratic curve. Defaults to "arc".

        Returns
        -------
        Path
            The outline with that one corner rounded.

        Raises
        ------
        ValueError
            If the vertex is not a corner.

        Examples
        --------
        >>> import svgwriter as svg
        >>> str(svg.polyline([(0, 0), (10, 0), (10, 10)]).round_corner(1, 2).d)
        'M0 0 L8 0 A2 2 0 0 1 10 2 L10 10'
        """
        return self.round_corners(radius, where=[index], fillet=fillet)
