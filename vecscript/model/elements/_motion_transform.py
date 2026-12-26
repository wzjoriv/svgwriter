"""
Transform animation presets: rotate, scale, skew, the 3D turns, move, spin, grow, shrink, pulse, slide, shake, bounce and press.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any

from ..._internal._boxes import measured_box
from ..._internal._constants import (
    BOUNCE_HEIGHT,
    BOUNCE_TIMES,
    BOUNCE_VALUES,
    FOREVER,
    FULL_TURN,
    PRESS_DEPTH,
    PULSE_SCALE,
    SHAKE_DISTANCE,
    SHAKE_STEPS,
    SIDES,
    SLIDE_DISTANCE,
)
from ..._internal._numbers import format_number
from ..._internal._page import split_length
from ..theme.theme import motion_defaults
from .animation import AnimateTransform

if TYPE_CHECKING:
    from ..._internal._typing import TransformKind
    from ...types import EaseLike, LengthLike, Pivot
    from ._motion import Motion
    from .core import Element

__all__ = ["TransformPresets", "side_direction", "timing"]


def _pair(x: float, y: float) -> str:
    return f"{format_number(x)} {format_number(y)}"


Late = tuple[float, float]
"""A number now and its CSS-pixel part still waiting for a page (see ``split_length``)."""


def _deferred(animation: Element, rows: dict[str, list[list[Late]]]) -> Element:
    """Mark the attributes of *animation* whose numbers rescale when its element joins a page."""
    if any(late for values in rows.values() for row in values for _, late in row):
        animation.__dict__["_page_values"] = rows
    return animation


def timing(duration: float, begin: float, repeat: float | str | None, freeze: bool,
           ease: EaseLike | None = None) -> dict[str, Any]:
    """SMIL timing keywords shared by every preset."""
    result: dict[str, Any] = {"dur": duration, "begin": begin, "fill": "freeze" if freeze else None, "ease": ease}
    if repeat is not None:
        result["repeat_count"] = FOREVER if repeat in (math.inf, FOREVER) else repeat
    return result


class TransformPresets:
    """Presets that animate the ``transform``; mixed into :class:`~vecscript.model.elements.Motion`.

    Every animation is added (``additive="sum"``) after the element's own
    transform and after earlier transform presets, so they compose: two
    ``rotate(30)`` one after the other end at 60 degrees. Pivots follow the
    static transform methods: the element's :attr:`~vecscript.model.elements.Transformable.anchor`
    (its bounding-box center unless set), ``about="bottom"`` and the other
    anchor names, or ``about=(x, y)`` in parent coordinates (local ones
    with ``local=True``).

    SMIL applies these animations in the element's own frame, after its
    transform. On an element that is only moved, rotated or scaled evenly,
    the end state equals the static method's; on one that is already
    skewed or scaled unevenly, rotations and skews follow its own axes.
    """

    __slots__ = ()

    element: Element

    def _add(self, animation: Element) -> Motion:
        raise NotImplementedError

    def _pivot(self, about: Pivot | None = None, local: bool = False) -> tuple[float, float]:
        """The pivot in the element's own coordinates, where SMIL transforms apply."""
        return self._pivot_split(about, local)[0]

    def _pivot_split(self, about: Pivot | None = None,
                     local: bool = False) -> tuple[tuple[float, float], tuple[float, float]]:
        """The pivot in the element's own coordinates, and its part waiting for a page."""
        element: Any = self.element
        if not hasattr(element, "_pivot_split"):
            box = measured_box(element.local_bbox) if hasattr(element, "local_bbox") else None
            return ((box.x + box.width / 2, box.y + box.height / 2) if box is not None else (0.0, 0.0)), (0.0, 0.0)
        point, late = element._pivot_split(about, True)
        if about is not None and not isinstance(about, str) and not local:
            inverse = element.matrix.inverse()
            point = inverse.map(point.x, point.y)
            shift = element._page_shift()
            lx, ly = late[0] - shift[0], late[1] - shift[1]
            late = (inverse.a * lx + inverse.c * ly, inverse.b * lx + inverse.d * ly)
        return (point.x, point.y), late

    def _vector(self, dx: float, dy: float, local: bool) -> tuple[float, float]:
        """An offset in the element's own axes; *dx*, *dy* are along the parent's unless *local*."""
        element: Any = self.element
        if local or not hasattr(element, "matrix"):
            return dx, dy
        inverse = element.matrix.inverse()
        origin, end = inverse.map(0.0, 0.0), inverse.map(dx, dy)
        return end.x - origin.x, end.y - origin.y

    def _transform(self, kind: TransformKind, start: str, end: str, duration: float, begin: float, repeat: Any, freeze: bool,
                   ease: EaseLike | None, late: dict[str, list[list[Late]]] | None = None) -> Motion:
        animation = AnimateTransform(kind, attribute_name="transform", from_=start, to=end, additive="sum",
                                     **timing(duration, begin, repeat, freeze, ease))
        return self._add(_deferred(animation, late) if late else animation)

    def _about(self, steps: list[tuple[TransformKind, str]],
               pivot: tuple[tuple[float, float], tuple[float, float]], duration: float, begin: float,
               repeat: Any, freeze: bool, ease: EaseLike | None) -> Motion:
        """Translate to *pivot*, run each ``(kind, values)`` step, translate back (all additive).

        *pivot* carries its part waiting for a page (see ``split_length``).
        """
        (cx, cy), (lx, ly) = pivot
        held = timing(duration, begin, repeat, freeze)
        there, back = _pair(cx, cy), _pair(-cx, -cy)
        go = [(cx, lx), (cy, ly)]
        self._add(_deferred(AnimateTransform("translate", attribute_name="transform", values=f"{there};{there}",
                                             additive="sum", **held), {"values": [go, go]}))
        for kind, values in steps:
            self._add(AnimateTransform(kind, attribute_name="transform", values=values, additive="sum",
                                       **{**held, "ease": ease}))
        come = [(-cx, -lx), (-cy, -ly)]
        return self._add(_deferred(AnimateTransform("translate", attribute_name="transform",
                                                    values=f"{back};{back}", additive="sum", **held),
                                   {"values": [come, come]}))

    def rotate(self, degrees: float, *, duration: float | None = None, about: Pivot | None = None,
               local: bool = False, begin: float = 0.0, repeat: float | str | None = None, freeze: bool = True,
               ease: EaseLike | None = None) -> Motion:
        """Turn by *degrees* from wherever the element is, about its anchor.

        Parameters
        ----------
        degrees : float
            Degrees; positive turns clockwise on screen, as :meth:`Transformable.rotate`.
        duration : float, optional
            Seconds the turn takes. Defaults to None, the theme's motion duration (1 s unless set).
        about : str or (float, float), optional
            Pivot: a name such as ``"bottom"`` or ``"top_left"`` (see
            :attr:`~vecscript.model.elements.Transformable.anchor`), or a point in
            parent coordinates (local ones with *local*). Defaults
            to the element's anchor, so ``el.rotate(a)`` and
            ``el.animate.rotate(a)`` turn about the same point.
        local : bool, optional
            Read *about* in the element's own coordinates. Defaults to False.
        begin : float, optional
            Seconds before it starts. Defaults to 0.0.
        repeat : float or str, optional
            A count or ``"indefinite"``. Defaults to None (once).
        freeze : bool, optional
            Keep the end angle. Defaults to True.
        ease : str, tuple or callable, optional
            Timing curve (see :class:`~vecscript.Ease`). Defaults to None, the theme's motion easing (linear unless set).

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        spin : Whole turns.

        Notes
        -----
        SMIL adds animated transforms after the element's own, so a pivot
        given in parent coordinates is mapped into the element's frame.

        Examples
        --------
        >>> import vecscript as vs
        >>> bar = vs.rect(0, 0, 40, 10)
        >>> _ = bar.animate.rotate(90, duration=2).rotate(-45, begin=2)
        >>> [a.get("to") for a in bar.children]
        ['90 20 5', '-45 20 5']
        >>> vs.rect(0, 0, 40, 10).animate.rotate(90, about="bottom_left").element.children[0].get("to")
        '90 0 10'
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        (cx, cy), (lx, ly) = self._pivot_split(about, local)
        late = {"from": [[(0.0, 0.0), (cx, lx), (cy, ly)]], "to": [[(degrees, 0.0), (cx, lx), (cy, ly)]]}
        return self._transform("rotate", f"0 {_pair(cx, cy)}", f"{degrees:g} {_pair(cx, cy)}", duration, begin,
                               repeat, freeze, ease, late)

    def scale(self, factor: float | tuple[float, float], *, duration: float | None = None,
              about: Pivot | None = None, local: bool = False, begin: float = 0.0,
              repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Scale by *factor* from the element's current size, about its anchor.

        Parameters
        ----------
        factor : float or (float, float)
            One factor for both axes, or ``(sx, sy)``; negative values mirror.
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        about : str or (float, float), optional
            Fixed point: a name or a point, as for :meth:`rotate`.
            Defaults to the element's anchor.
        local : bool, optional
            Read *about* in the element's own coordinates. Defaults to False.
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        grow, shrink, pulse : Scaling from or to nothing, and a swell.

        Examples
        --------
        >>> import vecscript as vs
        >>> dot = vs.circle(50, 50, 10)
        >>> _ = dot.animate.scale(2).scale((1, 0.5), begin=1)
        >>> [a.get("values") for a in dot.children if a.get("type") == "scale"]
        ['1;2', '1 1;1 0.5']
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        values = f"1;{factor:g}" if isinstance(factor, int | float) else f"1 1;{factor[0]:g} {factor[1]:g}"
        return self._about([("scale", values)], self._pivot_split(about, local), duration, begin, repeat, freeze, ease)

    def skew(self, x_degrees: float = 0.0, y_degrees: float = 0.0, *, duration: float | None = None,
             about: Pivot | None = None, local: bool = False, begin: float = 0.0,
             repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Skew by *x_degrees* then *y_degrees* from the element's current shape, about its anchor.

        Parameters
        ----------
        x_degrees, y_degrees : float, optional
            Skew angles along x and y, as :meth:`Transformable.skew`. Defaults to 0.
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        about : str or (float, float), optional
            Fixed point: a name or a point, as for :meth:`rotate`.
            Defaults to the element's anchor.
        local : bool, optional
            Read *about* in the element's own coordinates. Defaults to False.
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Raises
        ------
        ValueError
            If both angles are 0.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 20, 10)
        >>> _ = card.animate.skew(x_degrees=30)
        >>> [a.get("type") for a in card.children]
        ['translate', 'skewX', 'translate']
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        angles: tuple[tuple[TransformKind, float], ...] = (("skewY", y_degrees), ("skewX", x_degrees))
        steps: list[tuple[TransformKind, str]] = [(kind, f"0;{angle:g}") for kind, angle in angles if angle]
        if not steps:
            raise ValueError("skew needs an angle: animate.skew(x_degrees=20) or animate.skew(y_degrees=-10)")
        return self._about(steps, self._pivot_split(about, local), duration, begin, repeat, freeze, ease)

    def _space(self, kind: str, amount: tuple[float, ...], about: Pivot | None, local: bool, duration: float | None,
               begin: float, repeat: float | str | None, freeze: bool, ease: EaseLike | None) -> Motion:
        """Keep a 3D track on the element (see :mod:`vecscript._internal._animation._space`)."""
        from ..._internal._animation._space import Track3D, add_track
        from .animation import Ease

        if not hasattr(self.element, "matrix3d"):
            raise TypeError(f"<{self.element.tag}> has no transform to animate in 3D")
        duration, ease = motion_defaults(self.element, duration, ease)
        pivot = self._pivot(about, local) if kind != "translate3d" else (0.0, 0.0)
        count = math.inf if repeat in (math.inf, FOREVER) else 1.0 if repeat is None else float(repeat)
        add_track(self.element, Track3D(kind, amount, pivot, begin, duration, Ease(ease if ease is not None else "linear"),
                                        freeze, count))
        return self  # type: ignore[return-value]

    def rotate_x(self, degrees: float, *, duration: float | None = None, about: Pivot | None = None, local: bool = False,
                 begin: float = 0.0, repeat: float | str | None = None, freeze: bool = True,
                 ease: EaseLike | None = None) -> Motion:
        """Turn by *degrees* about the horizontal line through the anchor, in 3D (see ``rotate_x``).

        Parameters
        ----------
        degrees : float
            Degrees; positive tips the top away from the viewer, as
            :meth:`Transformable.rotate_x <vecscript.model.elements.Transformable.rotate_x>`.
        duration : float, optional
            Seconds the turn takes. Defaults to None, the theme's motion duration (1 s unless set).
        about : str or (float, float), optional
            Pivot, as for :meth:`rotate`. Defaults to the element's anchor.
        local : bool, optional
            Read *about* in the element's own coordinates. Defaults to False.
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        rotate_y, rotate3d, perspective

        Notes
        -----
        SMIL has no 3D transforms, so the turn is kept on the element and written sampled
        (30 samples a second): as additive ``animateTransform`` steps while there is no
        perspective, else as the projected outlines' ``d`` values. ``Document.snapshot``, video and
        animated raster export play the exact turn. A 3D animation that repeats for ever must
        share its timing with the element's other 3D animations.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 40)
        >>> lid = doc.add(vs.rect(10, 10, 20, 20))
        >>> _ = lid.animate.rotate_x(60, duration=2)
        >>> round(doc.snapshot(2).root.children[0].bbox.height, 3)
        10.0
        """
        return self._space("rotate3d", (1.0, 0.0, 0.0, degrees), about, local, duration, begin, repeat, freeze, ease)

    def rotate_y(self, degrees: float, *, duration: float | None = None, about: Pivot | None = None, local: bool = False,
                 begin: float = 0.0, repeat: float | str | None = None, freeze: bool = True,
                 ease: EaseLike | None = None) -> Motion:
        """Turn by *degrees* about the vertical line through the anchor, in 3D: a card flip.

        Parameters
        ----------
        degrees : float
            Degrees; positive swings the right side away from the viewer.
        duration : float, optional
            Seconds the turn takes. Defaults to None, the theme's motion duration (1 s unless set).
        about : str or (float, float), optional
            Pivot, as for :meth:`rotate`. Defaults to the element's anchor.
        local : bool, optional
            Read *about* in the element's own coordinates. Defaults to False.
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        rotate_x : Written and played the same way.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 40)
        >>> card = doc.add(vs.rect(10, 10, 20, 20).perspective(80))
        >>> _ = card.animate.rotate_y(180, duration=1)
        >>> "<animate" in doc.to_string()
        True
        """
        return self._space("rotate3d", (0.0, 1.0, 0.0, degrees), about, local, duration, begin, repeat, freeze, ease)

    def rotate3d(self, x: float, y: float, z: float, degrees: float, *, duration: float | None = None,
                  about: Pivot | None = None, local: bool = False, begin: float = 0.0,
                  repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Turn by *degrees* about the axis ``(x, y, z)`` through the anchor, in 3D.

        Parameters
        ----------
        x, y, z : float
            Axis direction, as for ``Transformable.rotate3d``.
        degrees : float
            Degrees.
        duration : float, optional
            Seconds the turn takes. Defaults to None, the theme's motion duration (1 s unless set).
        about : str or (float, float), optional
            Pivot, as for :meth:`rotate`. Defaults to the element's anchor.
        local : bool, optional
            Read *about* in the element's own coordinates. Defaults to False.
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Raises
        ------
        ValueError
            If the axis is ``(0, 0, 0)``.

        See Also
        --------
        rotate_x : Written and played the same way.

        Examples
        --------
        >>> import vecscript as vs
        >>> tile = vs.rect(0, 0, 10, 10)
        >>> tile.animate.rotate3d(1, 1, 0, 180, duration=2) is not None
        True
        """
        if not (x or y or z):
            raise ValueError("rotate3d needs a non-zero axis")
        return self._space("rotate3d", (x, y, z, degrees), about, local, duration, begin, repeat, freeze, ease)

    def translate_z(self, dz: float, *, duration: float | None = None, begin: float = 0.0,
                    repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Glide *dz* units towards the viewer (away when negative); shows with perspective.

        Parameters
        ----------
        dz : float
            Distance along the element's own z axis.
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        rotate_x : Written and played the same way.

        Examples
        --------
        >>> import vecscript as vs
        >>> doc = vs.Document(40, 40)
        >>> dot = doc.add(vs.rect(10, 10, 20, 20).perspective(100))
        >>> _ = dot.animate.translate_z(50, duration=1)
        >>> round(doc.snapshot(1).root.children[0].bbox.width, 3)
        40.0
        """
        return self._space("translate3d", (0.0, 0.0, dz), None, False, duration, begin, repeat, freeze, ease)

    def perspective(self, distance: float, *, duration: float | None = None, about: Pivot | None = None,
                    local: bool = False, begin: float = 0.0, repeat: float | str | None = None, freeze: bool = True,
                    ease: EaseLike | None = None) -> Motion:
        """Fade in perspective from none to an eye *distance* units away, after the element's own transform.

        Parameters
        ----------
        distance : float
            Final eye distance in user units; must be positive.
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        about : str or (float, float), optional
            Perspective origin, as for :meth:`rotate`. Defaults to the element's anchor.
        local : bool, optional
            Read *about* in the element's own coordinates. Defaults to False.
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Raises
        ------
        ValueError
            If *distance* is not positive.

        See Also
        --------
        rotate_x : Written and played the same way.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 10, 10).rotate_y(50)
        >>> card.animate.perspective(40, duration=1) is not None
        True
        """
        if not distance > 0:
            raise ValueError(f"perspective distance must be positive, got {distance}")
        return self._space("perspective", (float(distance),), about, local, duration, begin, repeat, freeze, ease)

    def translate(self, dx: LengthLike, dy: LengthLike = 0.0, *, duration: float | None = None, local: bool = False,
                  begin: float = 0.0, repeat: float | str | None = None, freeze: bool = True,
                  ease: EaseLike | None = None) -> Motion:
        """Glide by ``(dx, dy)`` from wherever the element is.

        Parameters
        ----------
        dx, dy : float or Length
            Offset along the parent's axes (the element's own with *local*); lengths count as for
            :meth:`~vecscript.Element.translate`.
            *dy* defaults to 0.
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        local : bool, optional
            Measure along the element's own (rotated, scaled) axes. Defaults to False.
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        place : Glide to a point.

        Examples
        --------
        >>> import vecscript as vs
        >>> dot = vs.circle(0, 0, 5)
        >>> dot.animate.translate(30, 10).element.children[0].get("to")
        '30 10'
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        (x, late_x), (y, late_y) = split_length(dx, self.element), split_length(dy, self.element)
        return self._translate((x, late_x), (y, late_y), duration, local, begin, repeat, freeze, ease)

    def _translate(self, dx: Late, dy: Late, duration: float, local: bool, begin: float, repeat: Any, freeze: bool,
                   ease: EaseLike | None) -> Motion:
        x, y = self._vector(dx[0], dy[0], local)
        late_x, late_y = self._vector(dx[1], dy[1], local)
        return self._transform("translate", "0 0", _pair(x, y), duration, begin, repeat, freeze, ease,
                               {"to": [[(x, late_x), (y, late_y)]]})

    def place(self, x: LengthLike, y: LengthLike, *, duration: float | None = None, begin: float = 0.0,
              repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Glide so the element's anchor (its center unless set) ends at ``(x, y)`` in parent coordinates."""
        duration, ease = motion_defaults(self.element, duration, ease)
        element: Any = self.element
        here = element.position if hasattr(element, "position") else self._pivot()
        (tx, late_x), (ty, late_y) = split_length(x, element), split_length(y, element)
        mx, my = element._page_shift() if hasattr(element, "_page_shift") else (0.0, 0.0)
        return self._translate((tx - here[0], late_x - mx), (ty - here[1], late_y - my), duration, False, begin, repeat,
                               freeze, ease)

    def slide_in(self, side: str = "left", duration: float | None = None, *, distance: LengthLike = SLIDE_DISTANCE,
                 begin: float = 0.0, repeat: float | str | None = None, freeze: bool = True,
                 ease: EaseLike | None = None) -> Motion:
        """Arrive from *distance* units toward a side (``left``, ``right``, ``top``, ``bottom``)."""
        duration, ease = motion_defaults(self.element, duration, ease)
        dx, dy = side_direction(side, "slide_in")
        far, late = split_length(distance, self.element)
        return self._transform("translate", f"{dx * far:g} {dy * far:g}", "0 0", duration, begin, repeat,
                               freeze, ease, {"from": [[(dx * far, dx * late), (dy * far, dy * late)]]})

    def spin(self, duration: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
             turns: float = 1.0, about: Pivot | None = None, local: bool = False, freeze: bool = True,
             ease: EaseLike | None = None) -> Motion:
        """Rotate by *turns* full turns about the anchor (or *about*, as for :meth:`rotate`)."""
        duration, ease = motion_defaults(self.element, duration, ease)
        return self.rotate(FULL_TURN * turns, duration=duration, about=about, local=local, begin=begin, repeat=repeat,
                           freeze=freeze, ease=ease)

    def grow(self, duration: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
             about: Pivot | None = None, local: bool = False, freeze: bool = True,
             ease: EaseLike | None = None) -> Motion:
        """Scale up from nothing to full size about the anchor (or *about*, as for :meth:`scale`)."""
        duration, ease = motion_defaults(self.element, duration, ease)
        return self._about([("scale", "0;1")], self._pivot_split(about, local), duration, begin, repeat, freeze, ease)

    def shrink(self, duration: float | None = None, *, begin: float = 0.0, repeat: float | str | None = None,
               about: Pivot | None = None, local: bool = False, freeze: bool = True,
               ease: EaseLike | None = None) -> Motion:
        """Scale down from full size to nothing about the anchor (or *about*, as for :meth:`scale`)."""
        duration, ease = motion_defaults(self.element, duration, ease)
        return self._about([("scale", "1;0")], self._pivot_split(about, local), duration, begin, repeat, freeze, ease)

    def pulse(self, duration: float | None = None, *, begin: float = 0.0, repeat: float | str | None = FOREVER,
              scale: float = PULSE_SCALE, about: Pivot | None = None, local: bool = False,
              ease: EaseLike | None = None) -> Motion:
        """Swell slightly and back about the anchor, by default forever."""
        duration, ease = motion_defaults(self.element, duration, ease)
        return self._about([("scale", f"1;{scale:g};1")], self._pivot_split(about, local), duration, begin, repeat, False,
                           ease)

    def shake(self, duration: float | None = None, *, begin: float = 0.0, distance: float = SHAKE_DISTANCE,
              repeat: float | str | None = None, ease: EaseLike | None = None) -> Motion:
        """Jitter sideways and settle back."""
        duration, ease = motion_defaults(self.element, duration, ease, scale=0.5)
        far, late = split_length(distance, self.element)
        values = ";".join(["0 0", *(f"{far if i % 2 == 0 else -far:g} 0" for i in range(SHAKE_STEPS)), "0 0"])
        rest = [(0.0, 0.0), (0.0, 0.0)]
        signs = [1.0 if i % 2 == 0 else -1.0 for i in range(SHAKE_STEPS)]
        rows = [rest, *([(sign * far, sign * late), (0.0, 0.0)] for sign in signs), rest]
        return self._add(_deferred(AnimateTransform("translate", attribute_name="transform", values=values,
                                                    additive="sum", **timing(duration, begin, repeat, False, ease)),
                                   {"values": rows}))

    def bounce(self, duration: float | None = None, *, begin: float = 0.0, height: float = BOUNCE_HEIGHT,
               repeat: float | str | None = None, ease: EaseLike | None = None) -> Motion:
        """Hop up and settle with smaller hops."""
        duration, ease = motion_defaults(self.element, duration, ease)
        high, late = split_length(height, self.element)
        values = ";".join(f"0 {-high * v:g}" for v in BOUNCE_VALUES)
        rows = [[(0.0, 0.0), (-high * v, -late * v)] for v in BOUNCE_VALUES]
        times = ";".join(f"{t:g}" for t in BOUNCE_TIMES)
        return self._add(_deferred(AnimateTransform("translate", attribute_name="transform", values=values,
                                                    key_times=times, additive="sum",
                                                    **timing(duration, begin, repeat, False, ease)), {"values": rows}))

    def press(self, duration: float | None = None, *, begin: float = 0.0, depth: float = PRESS_DEPTH,
              repeat: float | str | None = None, ease: EaseLike | None = None) -> Motion:
        """Dip down by *depth* and spring back, like a key being pressed (a quarter of the default duration).

        Examples
        --------
        >>> import vecscript as vs
        >>> key = vs.rect(0, 0, 20, 20)
        >>> _ = key.animate.press(depth=2, begin=1)
        >>> key.children[-1].get("values")
        '0 0;0 2;0 0'
        """
        duration, ease = motion_defaults(self.element, duration, ease, scale=0.25)
        far, late = split_length(depth, self.element)
        rows = [[(0.0, 0.0), (0.0, 0.0)], [(0.0, 0.0), (far, late)], [(0.0, 0.0), (0.0, 0.0)]]
        return self._add(_deferred(AnimateTransform("translate", attribute_name="transform", values=f"0 0;0 {far:g};0 0",
                                                    additive="sum", **timing(duration, begin, repeat, False, ease)),
                                   {"values": rows}))


def side_direction(side: object, preset: str) -> tuple[float, float]:
    """The unit step toward *side* (``"left"``, ``"right"``, ``"top"``, ``"bottom"``) for the motion *preset*."""
    if isinstance(side, str) and side in SIDES:
        return SIDES[side]
    hint = f"; the side comes first, as in {preset}('left', {side!r})" if isinstance(side, (int, float)) else ""
    raise ValueError(f"{preset}: side must be one of {', '.join(map(repr, SIDES))}, got {side!r}{hint}")
