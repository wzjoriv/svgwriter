"""
Entrance, exit and emphasis presets: zooms, pops, drifts, flips, slide_out, heartbeat, wobble, swing, jello,
rubber_band, levitate and nod.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, cast

from ..._internal._constants import (
    DRIFT_DISTANCE,
    FOREVER,
    HEARTBEAT_SCALE,
    JELLO_ANGLE,
    JELLO_STEPS,
    LEVITATE_HEIGHT,
    LEVITATE_PERIOD,
    LEVITATE_SAMPLES,
    POP_OVERSHOOT,
    RUBBER_AMOUNT,
    RUBBER_STEPS,
    SHAKE_DISTANCE,
    SHAKE_STEPS,
    SLIDE_DISTANCE,
    SWING_ANGLE,
    SWING_STEPS,
    WOBBLE_ANGLE,
    WOBBLE_STEPS,
    ZOOM_SCALE,
)
from ..._internal._numbers import format_number
from ..._internal._page import split_length
from ..theme.theme import motion_defaults
from ._motion_transform import TransformPresets, _deferred, side_direction, timing
from .animation import AnimateTransform

if TYPE_CHECKING:
    from ..._internal._typing import TransformKind
    from ...types import EaseLike, Pivot
    from ._motion import Motion

__all__ = ["AccentPresets"]

_AXES = {"y": ("0 1", "1 1"), "x": ("1 0", "1 1")}


def _steps(peak: float, fractions: Sequence[float]) -> str:
    """SMIL ``values`` of *peak* times each fraction."""
    return ";".join(format_number(peak * fraction) for fraction in fractions)


def _flat(axis: str) -> tuple[str, str]:
    """The edge-on and the full scale of a flip about *axis*."""
    if axis not in _AXES:
        raise ValueError(f"flip axis is 'y' (turning about the vertical line) or 'x' (the horizontal one), not {axis!r}")
    return _AXES[axis]


class AccentPresets(TransformPresets):
    """Entrances, exits and emphasis built from transforms and fades; mixed into :class:`~vecscript.model.elements.Motion`.

    Entrances (``zoom_in``, ``pop_in``, ``drift_in``, ``flip_in``) end where the element rests, and exits
    (``zoom_out``, ``pop_out``, ``drift_out``, ``flip_out``, ``slide_out``) keep their end state unless
    ``freeze=False``. Emphasis presets (``heartbeat``, ``wobble``, ``swing``, ``jello``, ``rubber_band``,
    ``levitate``, ``nod``) return the element to rest. Scales and turns are about the element's anchor, or
    ``about=``, as for :meth:`~vecscript.types.Motion.rotate`.
    """

    __slots__ = ()

    def _motion(self) -> Motion:
        return cast("Motion", self)

    def zoom_in(self, duration: float | None = None, *, scale: float = ZOOM_SCALE, begin: float = 0.0,
                about: Pivot | None = None, local: bool = False, freeze: bool = True,
                ease: EaseLike | None = None) -> Motion:
        """Fade in while growing from *scale* times its size to full size, as if coming closer.

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        scale : float, optional
            The size it starts from, as a factor. Defaults to 0.5.
        begin : float, optional
            Seconds before it starts; until then the element is hidden. Defaults to 0.0.
        about : str or (float, float), optional
            Fixed point, as for :meth:`rotate`. Defaults to the element's anchor.
        local : bool, optional
            Read *about* in the element's own coordinates. Defaults to False.
        freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        zoom_out : The exit.
        grow : Scaling up from nothing, without the fade.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 40, 20)
        >>> _ = card.animate.zoom_in(0.4, scale=0.8)
        >>> [a.get("values") for a in card.children if a.get("type") == "scale"], card.children[-1].get("to")
        (['0.8;1'], 1.0)
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        self._about([("scale", f"{format_number(scale)};1")], self._pivot_split(about, local), duration, begin,
                    None, freeze, ease)
        return self._motion().fade_in(duration, begin=begin, freeze=freeze, ease=ease)

    def zoom_out(self, duration: float | None = None, *, scale: float = ZOOM_SCALE, begin: float = 0.0,
                 about: Pivot | None = None, local: bool = False, freeze: bool = True,
                 ease: EaseLike | None = None) -> Motion:
        """Fade out while shrinking to *scale* times its size, as if moving away.

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        scale : float, optional
            The size it ends at, as a factor. Defaults to 0.5.
        begin, about, local, freeze, ease : optional
            As for :meth:`zoom_in`; the element shows until *begin*.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 40, 20)
        >>> _ = card.animate.zoom_out()
        >>> [a.get("values") for a in card.children if a.get("type") == "scale"], card.children[-1].get("to")
        (['1;0.5'], 0)
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        self._about([("scale", f"1;{format_number(scale)}")], self._pivot_split(about, local), duration, begin,
                    None, freeze, ease)
        return self._motion().fade_out(duration, begin=begin, freeze=freeze, ease=ease)

    def pop_in(self, duration: float | None = None, *, overshoot: float = POP_OVERSHOOT, begin: float = 0.0,
               about: Pivot | None = None, local: bool = False, ease: EaseLike | None = None) -> Motion:
        """Spring up from nothing past full size to *overshoot*, then settle at full size (half the default duration).

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, half the theme's motion duration.
        overshoot : float, optional
            How far past full size it swells, as a factor. Defaults to 1.15.
        begin, about, local, ease : optional
            As for :meth:`zoom_in`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        grow : A plain scale up from nothing.

        Examples
        --------
        >>> import vecscript as vs
        >>> badge = vs.circle(10, 10, 8)
        >>> _ = badge.animate.pop_in(overshoot=1.2)
        >>> badge.children[1].get("values")
        '0;0.8;1.2;1'
        """
        duration, ease = motion_defaults(self.element, duration, ease, scale=0.5)
        values = _steps(1.0, (0.0, 2 * overshoot / 3, overshoot, 1.0))
        return self._about([("scale", values)], self._pivot_split(about, local), duration, begin, None, True, ease)

    def pop_out(self, duration: float | None = None, *, overshoot: float = POP_OVERSHOOT, begin: float = 0.0,
                about: Pivot | None = None, local: bool = False, freeze: bool = True,
                ease: EaseLike | None = None) -> Motion:
        """Swell to *overshoot* then snap down to nothing, like a bubble bursting (half the default duration).

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, half the theme's motion duration.
        overshoot : float, optional
            How far past full size it swells first, as a factor. Defaults to 1.15.
        begin, about, local, freeze, ease : optional
            As for :meth:`zoom_in`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> badge = vs.circle(10, 10, 8)
        >>> _ = badge.animate.pop_out()
        >>> badge.children[1].get("values")
        '1;1.15;0'
        """
        duration, ease = motion_defaults(self.element, duration, ease, scale=0.5)
        values = _steps(1.0, (1.0, overshoot, 0.0))
        return self._about([("scale", values)], self._pivot_split(about, local), duration, begin, None, freeze, ease)

    def drift_in(self, side: str = "bottom", duration: float | None = None, *, distance: float = DRIFT_DISTANCE,
                 begin: float = 0.0, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Fade in while gliding a short way in from *side*: the usual entrance of a card or a line of text.

        Parameters
        ----------
        side : str, optional
            Where it comes from: ``"left"``, ``"right"``, ``"top"`` or ``"bottom"``. Defaults to ``"bottom"``, so
            it rises into place.
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        distance : float, optional
            How far it glides, in user units or a length. Defaults to 24.
        begin : float, optional
            Seconds before it starts; until then the element is hidden. Defaults to 0.0.
        freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        slide_in : The long slide, without the fade.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 40, 20)
        >>> _ = card.animate.drift_in(distance=10)
        >>> [child.get("from") for child in card.children]
        ['0 10', 0]
        """
        side_direction(side, "drift_in")
        motion = self._motion()
        motion.slide_in(side, duration, distance=distance, begin=begin, freeze=freeze, ease=ease)
        return motion.fade_in(duration, begin=begin, freeze=freeze, ease=ease)

    def drift_out(self, side: str = "bottom", duration: float | None = None, *, distance: float = DRIFT_DISTANCE,
                  begin: float = 0.0, freeze: bool = True, ease: EaseLike | None = None) -> Motion:
        """Fade out while gliding a short way toward *side*.

        Parameters
        ----------
        side : str, optional
            Where it goes: ``"left"``, ``"right"``, ``"top"`` or ``"bottom"``. Defaults to ``"bottom"``, so it
            sinks away.
        duration, distance, freeze, ease : optional
            As for :meth:`drift_in`.
        begin : float, optional
            Seconds before it starts. Defaults to 0.0.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 40, 20)
        >>> _ = card.animate.drift_out("top", distance=10)
        >>> [child.get("to") for child in card.children]
        ['0 -10', 0]
        """
        motion = self._motion()
        side_direction(side, "drift_out")
        motion.slide_out(side, duration, distance=distance, begin=begin, freeze=freeze, ease=ease)
        return motion.fade_out(duration, begin=begin, freeze=freeze, ease=ease)

    def slide_out(self, side: str = "left", duration: float | None = None, *, distance: float = SLIDE_DISTANCE,
                  begin: float = 0.0, repeat: float | str | None = None, freeze: bool = True,
                  ease: EaseLike | None = None) -> Motion:
        """Leave by *distance* units toward a side (``left``, ``right``, ``top``, ``bottom``); the reverse of :meth:`slide_in`.

        Parameters
        ----------
        side : str, optional
            Where it goes. Defaults to ``"left"``.
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        distance : float, optional
            How far it goes, in user units or a length. Defaults to 100.
        begin, repeat, freeze, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 40, 20)
        >>> card.animate.slide_out("right", distance=50).element.children[0].get("to")
        '50 0'
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        dx, dy = side_direction(side, "slide_out")
        far, late = split_length(distance, self.element)
        return self._transform("translate", "0 0", f"{dx * far:g} {dy * far:g}", duration, begin, repeat, freeze,
                               ease, {"to": [[(dx * far, dx * late), (dy * far, dy * late)]]})

    def flip_in(self, duration: float | None = None, *, axis: str = "y", begin: float = 0.0,
                about: Pivot | None = None, local: bool = False, freeze: bool = True,
                ease: EaseLike | None = None) -> Motion:
        """Turn into view from edge-on, like a card flipping over (half the default duration).

        The turn is flat: the element widens from a line, without perspective (``rotate_y`` turns in 3D).

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, half the theme's motion duration.
        axis : str, optional
            ``"y"`` turns about the vertical line through the anchor, ``"x"`` about the horizontal one. Defaults
            to ``"y"``.
        begin, about, local, freeze, ease : optional
            As for :meth:`zoom_in`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Raises
        ------
        ValueError
            If *axis* is neither ``"x"`` nor ``"y"``.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 40, 20)
        >>> card.animate.flip_in(axis="x").element.children[1].get("values")
        '1 0;1 1'
        """
        duration, ease = motion_defaults(self.element, duration, ease, scale=0.5)
        edge, full = _flat(axis)
        return self._about([("scale", f"{edge};{full}")], self._pivot_split(about, local), duration, begin, None,
                           freeze, ease)

    def flip_out(self, duration: float | None = None, *, axis: str = "y", begin: float = 0.0,
                 about: Pivot | None = None, local: bool = False, freeze: bool = True,
                 ease: EaseLike | None = None) -> Motion:
        """Turn away until edge-on and gone, like a card flipping over (half the default duration).

        Parameters
        ----------
        duration, axis, begin, about, local, freeze, ease : optional
            As for :meth:`flip_in`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Raises
        ------
        ValueError
            If *axis* is neither ``"x"`` nor ``"y"``.

        Examples
        --------
        >>> import vecscript as vs
        >>> card = vs.rect(0, 0, 40, 20)
        >>> card.animate.flip_out().element.children[1].get("values")
        '1 1;0 1'
        """
        duration, ease = motion_defaults(self.element, duration, ease, scale=0.5)
        edge, full = _flat(axis)
        return self._about([("scale", f"{full};{edge}")], self._pivot_split(about, local), duration, begin, None,
                           freeze, ease)

    def heartbeat(self, duration: float | None = None, *, scale: float = HEARTBEAT_SCALE, begin: float = 0.0,
                  repeat: float | str | None = FOREVER, about: Pivot | None = None, local: bool = False,
                  ease: EaseLike | None = None) -> Motion:
        """Two quick beats and a rest, swelling to *scale*, by default forever.

        Parameters
        ----------
        duration : float, optional
            Seconds of one beat-beat-rest. Defaults to None, the theme's motion duration (1 s unless set).
        scale : float, optional
            How far each beat swells, as a factor. Defaults to 1.15.
        begin, repeat, about, local, ease : optional
            Timing and pivot, as for :meth:`rotate`; *repeat* defaults to ``"indefinite"``.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        pulse : One even swell.

        Examples
        --------
        >>> import vecscript as vs
        >>> heart = vs.circle(10, 10, 8)
        >>> heart.animate.heartbeat(scale=1.2).element.children[1].get("values")
        '1;1.2;1;1.2;1;1'
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        values = _steps(1.0, (1.0, scale, 1.0, scale, 1.0, 1.0))
        return self._about([("scale", values)], self._pivot_split(about, local), duration, begin, repeat, False, ease)

    def wobble(self, duration: float | None = None, *, angle: float = WOBBLE_ANGLE, begin: float = 0.0,
               repeat: float | str | None = None, about: Pivot | None = None, local: bool = False,
               ease: EaseLike | None = None) -> Motion:
        """Rock either way about the anchor in shrinking turns and come to rest.

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        angle : float, optional
            The first and widest turn, in degrees. Defaults to 12.
        begin, repeat, about, local, ease : optional
            Timing and pivot, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        See Also
        --------
        wiggle : An endless rocking run by a scene every frame.

        Examples
        --------
        >>> import vecscript as vs
        >>> bell = vs.rect(0, 0, 20, 20)
        >>> bell.animate.wobble(angle=10).element.children[1].get("values")
        '0;-10;8;-6;4;-2;0'
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        return self._about([("rotate", _steps(angle, WOBBLE_STEPS))], self._pivot_split(about, local), duration,
                           begin, repeat, False, ease)

    def swing(self, duration: float | None = None, *, angle: float = SWING_ANGLE, begin: float = 0.0,
              repeat: float | str | None = None, about: Pivot | None = "top", local: bool = False,
              ease: EaseLike | None = None) -> Motion:
        """Swing like a sign on a hook: hung from its top, in smaller and smaller swings.

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        angle : float, optional
            The first and widest swing, in degrees. Defaults to 15.
        about : str or (float, float), optional
            The hook, as for :meth:`rotate`. Defaults to ``"top"``, the middle of the top edge.
        begin, repeat, local, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> sign = vs.rect(0, 0, 40, 20)
        >>> _ = sign.animate.swing(angle=6)
        >>> sign.children[0].get("values"), sign.children[1].get("values")
        ('20 0;20 0', '0;6;-4;2;-1;0')
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        return self._about([("rotate", _steps(angle, SWING_STEPS))], self._pivot_split(about, local), duration,
                           begin, repeat, False, ease)

    def jello(self, duration: float | None = None, *, angle: float = JELLO_ANGLE, begin: float = 0.0,
              repeat: float | str | None = None, about: Pivot | None = None, local: bool = False,
              ease: EaseLike | None = None) -> Motion:
        """Wobble like jelly: skewed both ways at once, each skew half the last, until it settles.

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        angle : float, optional
            The first and widest skew, in degrees. Defaults to 12.
        begin, repeat, about, local, ease : optional
            Timing and pivot, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> blob = vs.rect(0, 0, 20, 20)
        >>> [a.get("type") for a in blob.animate.jello().element.children]
        ['translate', 'skewX', 'skewY', 'translate']
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        values = _steps(angle, JELLO_STEPS)
        steps: list[tuple[TransformKind, str]] = [("skewX", values), ("skewY", values)]
        return self._about(steps, self._pivot_split(about, local), duration, begin, repeat, False, ease)

    def rubber_band(self, duration: float | None = None, *, amount: float = RUBBER_AMOUNT, begin: float = 0.0,
                    repeat: float | str | None = None, about: Pivot | None = None, local: bool = False,
                    ease: EaseLike | None = None) -> Motion:
        """Stretch wide and flat, then tall and thin, and snap back like a rubber band.

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, the theme's motion duration (1 s unless set).
        amount : float, optional
            The first stretch, as a fraction of the size (it squeezes the other way as much). Defaults to 0.25.
        begin, repeat, about, local, ease : optional
            Timing and pivot, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> key = vs.rect(0, 0, 20, 20)
        >>> key.animate.rubber_band(amount=0.2).element.children[1].get("values").split(";")[:3]
        ['1 1', '1.2 0.8', '0.8 1.2']
        """
        duration, ease = motion_defaults(self.element, duration, ease)
        values = ";".join(f"{format_number(1 + amount * step)} {format_number(1 - amount * step)}"
                          for step in RUBBER_STEPS)
        return self._about([("scale", values)], self._pivot_split(about, local), duration, begin, repeat, False, ease)

    def levitate(self, duration: float | None = None, *, height: float = LEVITATE_HEIGHT, begin: float = 0.0,
                 repeat: float | str | None = FOREVER, ease: EaseLike | None = None) -> Motion:
        """Float gently up by *height* and back down, easing at both ends, by default forever.

        Plain SMIL, so it plays in browsers and in any snapshot or video; ``bob`` is the per-frame float a scene
        runs in Python.

        Parameters
        ----------
        duration : float, optional
            Seconds of one rise and fall. Defaults to None, three times the theme's motion duration.
        height : float, optional
            How high it floats, in user units or a length. Defaults to 6.
        begin, repeat, ease : optional
            Timing, as for :meth:`rotate`; *repeat* defaults to ``"indefinite"``.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> balloon = vs.circle(10, 10, 8)
        >>> values = balloon.animate.levitate(height=4).element.children[0].get("values").split(";")
        >>> values[0], values[6], values[-1]
        ('0 0', '0 -4', '0 0')
        """
        duration, ease = motion_defaults(self.element, duration, ease, scale=LEVITATE_PERIOD)
        high, late = split_length(height, self.element)
        lifts = [(1 - math.cos(math.tau * step / LEVITATE_SAMPLES)) / 2 for step in range(LEVITATE_SAMPLES + 1)]
        values = ";".join(f"0 {format_number(-high * lift)}" for lift in lifts)
        rows = [[(0.0, 0.0), (-high * lift, -late * lift)] for lift in lifts]
        return self._add(_deferred(AnimateTransform("translate", attribute_name="transform", values=values,
                                                    additive="sum", **timing(duration, begin, repeat, False, ease)),
                                   {"values": rows}))

    def nod(self, duration: float | None = None, *, begin: float = 0.0, distance: float = SHAKE_DISTANCE,
            repeat: float | str | None = None, ease: EaseLike | None = None) -> Motion:
        """Jitter up and down and settle back: :meth:`shake` turned upright, a "yes" to its "no".

        Parameters
        ----------
        duration : float, optional
            Seconds it takes. Defaults to None, half the theme's motion duration.
        distance : float, optional
            How far it moves each way, in user units or a length. Defaults to 4.
        begin, repeat, ease : optional
            Timing, as for :meth:`rotate`.

        Returns
        -------
        Motion
            The presets, for chaining.

        Examples
        --------
        >>> import vecscript as vs
        >>> head = vs.circle(10, 10, 8)
        >>> head.animate.nod(distance=2).element.children[0].get("values")
        '0 0;0 2;0 -2;0 2;0 -2;0 2;0 -2;0 0'
        """
        duration, ease = motion_defaults(self.element, duration, ease, scale=0.5)
        far, late = split_length(distance, self.element)
        signs = [1.0 if i % 2 == 0 else -1.0 for i in range(SHAKE_STEPS)]
        values = ";".join(["0 0", *(f"0 {format_number(sign * far)}" for sign in signs), "0 0"])
        rest = [(0.0, 0.0), (0.0, 0.0)]
        rows: list[Any] = [rest, *([(0.0, 0.0), (sign * far, sign * late)] for sign in signs), rest]
        return self._add(_deferred(AnimateTransform("translate", attribute_name="transform", values=values,
                                                    additive="sum", **timing(duration, begin, repeat, False, ease)),
                                   {"values": rows}))
