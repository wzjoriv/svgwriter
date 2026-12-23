"""
Animations started by a click, a hover or another registered event instead of the clock: ``el.animate.on("click")``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ..._internal._constants import DEFAULT_PRECISION, KEY_TIME_DIGITS, PLAY_BACK_HOLD
from ..._internal._numbers import format_number
from ..._internal._pictured import Pictured

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...types import EaseLike, EventLike
    from ._motion import Motion
    from .core import Element

__all__ = ["EventStart", "Triggered", "play_back"]


@dataclass(frozen=True)
class EventStart:
    """A SMIL ``begin`` that waits for an event on an element: ``button.click+0.5s``.

    The element's current id is read when the value is written, so it follows ids assigned later, and the
    event's SVG token is looked up in ``svg.registry.event`` then, so ``replace=True`` changes it. A format
    of your own reads :attr:`event` (the registered name) to map events itself.

    Parameters
    ----------
    source : Element
        The element the event happens on.
    event : str
        The registered event name (``"click"``, ``"hover"``, ``"longpress"``, ...).
    offset : float, optional
        Seconds after the event. Defaults to 0.
    back : bool, optional
        Start on the event that plays the animation back (``mouseout`` for ``"hover"``) instead. Defaults
        to False.

    Examples
    --------
    >>> import svgwriter as svg
    >>> str(svg.types.EventStart(svg.rect(0, 0, 1, 1, id="key"), "click", 0.25))
    'key.click+0.25s'
    >>> str(svg.types.EventStart(svg.rect(0, 0, 1, 1, id="key"), "hover"))
    'key.mouseover'
    >>> str(svg.types.EventStart(svg.rect(0, 0, 1, 1, id="key"), "hover", back=True))
    'key.mouseout'
    """

    source: Element
    event: str
    offset: float = 0.0
    back: bool = False

    def __svgwriter__(self) -> Any:
        """The element the event happens on, under the begin value (``doc.add(start)``, notebook display)."""
        from ..._internal._handle_previews import reference_picture

        return reference_picture(f"begins on {self.svg_value()}", self.source)

    _repr_svg_ = Pictured._repr_svg_
    _repr_png_ = Pictured._repr_png_


    @property
    def svg_event(self) -> str | None:
        """The SVG 1.1 event (SMIL ``begin`` token) the event starts on, or None when SVG can't express it."""
        from ..._internal._presets import EVENTS

        found = EVENTS.find(self.event)
        if found is None:
            return None
        return found.back_event if self.back else found.svg_event

    def svg_value(self, precision: int = DEFAULT_PRECISION) -> str:
        """The ``begin`` text, such as ``key.click`` or ``key.mouseover+1s``; ``indefinite`` (resting state) when
        SVG can't express the event."""
        token = self.svg_event
        if token is None:
            return "indefinite"
        start = f"{self.source.ensure_id()}.{token}"
        return f"{start}+{format_number(self.offset, precision)}s" if self.offset else start

    def __str__(self) -> str:
        return self.svg_value()


class Triggered:
    """``element.animate.on(event)``: the same presets, started by *event* instead of the clock.

    Each preset's ``begin`` becomes a delay after the event. Browsers and SVG viewers play the animation
    when the event happens; still images, PDF and video show the resting state. An event registered with
    ``back=`` (``"hover"``) also plays each animation back, from wherever it got to, when that event
    happens, so a hover effect undoes itself when the pointer leaves.

    Parameters
    ----------
    motion : Motion
        The element's animation presets.
    event : str
        A name registered in ``svg.registry.event``: ``"click"``, ``"hover"``, ``"leave"``, ``"press"``,
        ``"release"``, ``"focus"``, ``"blur"``, an SVG 1.1 event name as written (``"mousemove"``,
        ``"activate"``, ``"load"``, ...) or one of your own.
    source : Element, optional
        The element the event happens on. Defaults to the animated element.

    Raises
    ------
    UnknownNameError
        If *event* is not registered; the message suggests the closest names.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document(width=60, height=30)
    >>> key = doc.rect(0, 0, 20, 20, id="key")
    >>> _ = key.animate.on("click").pulse(0.3)
    >>> key.children[-1].get("begin").svg_value()
    'key.click'
    >>> _ = key.animate.on("hover").tween("opacity", 1, 0.5, duration=0.2)
    >>> [str(node.get("begin")) for node in key.children[-2:]]
    ['key.mouseover', 'key.mouseout']
    """

    __slots__ = ("back", "event", "motion", "source")

    def __init__(self, motion: Motion, event: EventLike, source: Element | None = None) -> None:
        from ..._internal._presets import EVENTS, Event

        self.motion = motion
        self.event = EVENTS.get(event.name if isinstance(event, Event) else event).name
        self.back = EVENTS.get(self.event).back_event is not None
        self.source = motion.element if source is None else source
        self.source.ensure_id()

    def __getattr__(self, name: str) -> Any:
        from ..._internal._presets import ANIMATIONS
        from ._motion_params import parameter_preset, parameters_of

        if name in parameters_of(self.motion.element) and ANIMATIONS.find(name) is None:
            tween = parameter_preset(self.motion, name, (self.source, self.event))

            def parameter(*args: Any, **options: Any) -> Triggered:
                tween(*args, **options)
                return self

            return parameter
        preset = getattr(self.motion, name)
        if not callable(preset):
            return preset

        def started(*args: Any, **options: Any) -> Triggered:
            before = {id(node) for node in _animations(self.motion.element)}
            preset(*args, **options)
            for node in [node for node in _animations(self.motion.element) if id(node) not in before]:
                node.attributes["begin"] = EventStart(self.source, self.event, _seconds(node.get("begin")))
                if self.back:
                    play_back(node, EventStart(self.source, self.event, back=True))
            return self

        return started

    def __dir__(self) -> list[str]:
        return dir(self.motion)

    def tween(self, attribute: str, start: Any, end: Any, *, duration: float | None = None, begin: float = 0.0,
              repeat: float | str | None = None, freeze: bool = True, ease: EaseLike | None = None) -> Triggered:
        """:meth:`Motion.tween <svgwriter.types.Motion.tween>` started by the event, a component parameter too.

        Examples
        --------
        >>> import svgwriter as svg
        >>> dot = svg.Document(20, 20).circle(10, 10, 5, id="dot")
        >>> _ = dot.animate.on("click").tween("r", 5, 8, duration=0.3)
        >>> str(dot.children[-1].get("begin"))
        'dot.click'
        """
        from ._motion_params import parameters_of, tween_parameter

        if attribute not in parameters_of(self.motion.element):
            started: Callable[..., Triggered] = self.__getattr__("tween")
            return started(attribute, start, end, duration=duration, begin=begin, repeat=repeat, freeze=freeze, ease=ease)
        tween_parameter(self.motion.element, attribute, end, duration, begin=begin, start=start, freeze=freeze, ease=ease,
                        repeat=repeat, trigger=(self.source, self.event))
        return self


def play_back(animation: Element, begin: EventStart) -> None:
    """Undo *animation* when *begin* happens, by ending it there or adding a sibling that plays it back.

    A ``<set>`` and a repeating animation stop there. A plain animation is played back as a to-animation of
    its first value, so it leaves from wherever the forward one got to. An additive or motion-path one
    holds its last keyframe until *begin* (for up to ``PLAY_BACK_HOLD`` seconds), then stops and plays its
    keyframes in reverse from the end; that reverse leaves nothing behind and stops when the forward one
    starts again, so offsets never pile up.

    Parameters
    ----------
    animation : Element
        A SMIL animation started by an event, already in its parent.
    begin : EventStart
        The event that plays it back.

    Examples
    --------
    >>> import svgwriter as svg
    >>> dot = svg.Document(20, 20).circle(10, 10, 5, id="dot")
    >>> _ = dot.animate.on("hover").fade_out(0.4)
    >>> back = dot.children[-1]
    >>> str(back.get("begin")), back.get("to"), back.get("from")
    ('dot.mouseout', 1.0, None)
    """
    parent = animation.parent
    keyframes = _keyframes(animation)
    additive = str(animation.get("additive", "replace")) == "sum" or animation.get("by") is not None
    repeats = str(animation.get("repeatCount", "1")) not in ("1", "1.0") or animation.get("repeatDur") is not None
    if parent is None or animation.tag == "set" or repeats:
        animation.update(end=begin, fill="remove")
        return
    if additive or animation.tag == "animateMotion":
        animation.update(end=begin, fill="remove")
    changes: dict[str, Any] = {"begin": begin, "fill": "freeze", "repeatCount": None, "repeatDur": None,
                               "end": None}
    if animation.tag == "animateMotion" and keyframes is None:
        changes.update(keyPoints="1;0", keyTimes="0;1", calcMode="linear", keySplines=None)
    elif keyframes is None:
        return
    elif additive or animation.tag == "animateMotion":
        times, splines = animation.get("keyTimes"), animation.get("keySplines")
        changes.update(values=";".join(reversed(keyframes)), to=None, by=None, keyTimes=None if times is None else
                       ";".join(format_number(1 - float(t)) for t in reversed(str(times).split(";"))),
                       keySplines=None if splines is None else
                       ";".join(_mirror(spline) for spline in reversed(str(splines).split(";"))))
        changes["from"] = None
        if additive:
            changes.update(fill="remove", end=animation.get("begin"))
    else:
        splines = str(animation.get("keySplines") or "").split(";")
        single = animation.get("keySplines") is not None and len(splines) == 1
        first = keyframes[0] if animation.get("values") is not None else animation.get("from")
        changes.update(values=None, by=None, to=first, keyTimes="0;1" if single else None, keySplines=_mirror(splines[0]) if single
                       else None, calcMode="spline" if single else None)
        changes["from"] = None
    reverse = animation.clone()
    for name, value in changes.items():
        reverse.set(name, value)
    parent.insert(parent.children.index(animation) + 1, reverse)
    if additive and keyframes is not None:
        _hold(animation, keyframes)


def _hold(animation: Element, keyframes: list[str]) -> None:
    """Stretch *animation* so it keeps its last keyframe for ``PLAY_BACK_HOLD`` seconds after it plays.

    An additive animation cannot freeze while it waits to be played back, since the frozen offset would
    stay under the reverse, so it ends on the playing-back event with ``fill="remove"`` and holds by
    repeating its last value. Paced and discrete timing, which have no key time to stretch, are left alone.

    Examples
    --------
    >>> import svgwriter as svg
    >>> box = svg.Document(20, 20).rect(5, 5, 10, 10, id="box")
    >>> _ = box.animate.on("hover").translate(0, -4, duration=0.2)
    >>> forward = box.children[0]
    >>> forward.get("values"), forward.get("keyTimes"), forward.get("dur")
    ('0 0;0 -4;0 -4', '0;0.0000555525;1', '3600.2s')
    """
    from ..._internal._animation._timing import clock

    seconds = clock(str(animation.get("dur")))
    mode = str(animation.get("calcMode", "linear"))
    if not seconds or mode not in ("linear", "spline") or animation.get("keyPoints") is not None:
        return
    share = seconds / (seconds + PLAY_BACK_HOLD)
    times = animation.get("keyTimes")
    spaced = ([float(t) for t in str(times).split(";")] if times is not None
              else [i / (len(keyframes) - 1) for i in range(len(keyframes))])
    changes = {"values": ";".join([*keyframes, keyframes[-1]]), "from": None, "to": None, "by": None,
               "dur": f"{format_number(seconds + PLAY_BACK_HOLD)}s",
               "keyTimes": ";".join([*(_digits(t * share) for t in spaced[:-1]), _digits(share), "1"])}
    for name, value in changes.items():
        animation.set(name, value)
    splines = animation.get("keySplines")
    if mode == "spline" and splines is not None:
        animation.set("keySplines", f"{splines};0 0 1 1")


def _digits(fraction: float) -> str:
    """*fraction* in plain decimals fine enough for a key time far below 1."""
    return f"{fraction:.{KEY_TIME_DIGITS}f}".rstrip("0").rstrip(".") or "0"


def _keyframes(animation: Element) -> list[str] | None:
    """The values *animation* passes through, first to last, or None when it names no start."""
    values = animation.get("values")
    if values is not None:
        return [part.strip() for part in str(values).split(";") if part.strip()]
    start, stop = animation.get("from"), animation.get("to")
    return None if start is None or stop is None else [str(start), str(stop)]


def _mirror(spline: str) -> str:
    """The ``keySplines`` entry easing the same way played backwards."""
    x1, y1, x2, y2 = (float(n) for n in spline.replace(",", " ").split())
    return " ".join(format_number(n) for n in (1 - x2, 1 - y2, 1 - x1, 1 - y1))


def _animations(element: Element) -> list[Element]:
    from .animation import AnimationElement

    return [node for node in element.iter() if isinstance(node, AnimationElement)]


def _seconds(begin: Any) -> float:
    """A clock ``begin`` in seconds (0 when absent or not a plain clock value)."""
    from ..._internal._animation._timing import clock

    value = clock(str(begin)) if begin is not None else 0.0
    return value if value is not None and math.isfinite(value) else 0.0
