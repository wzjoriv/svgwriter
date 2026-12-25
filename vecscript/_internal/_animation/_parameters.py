"""
Animated component parameters: the tweens of one component and the parameter values they give at any time.

A component keeps one timeline. Each tween runs one parameter from a start value (by default the value it has
when the tween begins) to an end value; the latest tween that has begun decides the value. The timeline plays
on the clock, or after one event.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from .._constants import EPSILON

if TYPE_CHECKING:
    from ...model.elements.animation import Ease
    from ...model.elements.core import Element

__all__ = ["PLAYERS", "PLAYER_PROVIDER", "TIMELINE", "Timeline", "Track", "blend", "player", "same", "timeline_of", "whole_number"]

TIMELINE = "_component_timeline"
"""Instance field: the component's :class:`Timeline`."""
PLAYERS: Final[dict[str, Callable[..., Any]]] = {}
"""How a timeline plays, filled in by the video package: ``"bake"`` (``bake(component, timeline)`` writes SMIL and
returns the animations made) and ``"play"`` (the per-frame animation a scene attaches). Read it through
:func:`player`, which loads the provider on first use."""
PLAYER_PROVIDER: Final = "vecscript.motion.video._bake_parameters"
"""The module that fills :data:`PLAYERS`, imported the first time a player is needed."""


def player(name: str) -> Callable[..., Any]:
    """The timeline player *name* (``"bake"`` or ``"play"``), importing :data:`PLAYER_PROVIDER` on first use."""
    if name not in PLAYERS:
        importlib.import_module(PLAYER_PROVIDER)
    return PLAYERS[name]


def same(a: Any, b: Any) -> bool:
    """Whether two parameter values are equal (arrays compare element by element)."""
    try:
        return bool(a is b or a == b)
    except (TypeError, ValueError):
        try:
            return bool((a == b).all())
        except (AttributeError, TypeError, ValueError):
            return False


def blend(start: Any, end: Any, progress: float, whole: bool = False) -> Any:
    """The value *progress* of the way from *start* to *end*, rounded when *whole*.

    Values that do not blend (text, flags, lists of different lengths) switch halfway, as SMIL's discrete
    mode does.

    Examples
    --------
    >>> blend(0, 10, 0.25), blend(0, 10, 0.26, whole=True), blend("a", "b", 0.4), blend(True, False, 0.5)
    (2.5, 3, 'a', False)
    """
    from ...ops.interpolate import interpolate

    if isinstance(start, bool) or isinstance(end, bool) or same(start, end):
        return end if progress >= 0.5 else start
    try:
        value = interpolate(start, end, progress)
    except (TypeError, ValueError):
        return end if progress >= 0.5 else start
    return round(value) if whole else value


def whole_number(cls: type, name: str) -> bool:
    """Whether parameter *name* of component class *cls* is annotated ``int``, so tweens keep it whole."""
    for klass in cls.__mro__:
        annotation = klass.__dict__.get("__annotations__", {}).get(name)
        if annotation is not None:
            return annotation is int or annotation == "int"
    return False


@dataclass(frozen=True)
class Track:
    """One tween of one parameter.

    Attributes
    ----------
    name : str
        The parameter.
    end : object
        Its value at the end.
    begin, dur : float
        When it starts and how long it runs, in seconds.
    ease : Ease
        The timing curve.
    start : object, optional
        Its value at the start; None for the value it has then.
    freeze : bool
        Keep the end value afterwards (else return to the value before the tween).
    whole : bool
        Round the value (an ``int`` parameter).
    """

    name: str
    end: Any
    begin: float
    dur: float
    ease: Ease
    start: Any = None
    freeze: bool = True
    whole: bool = False

    @property
    def finish(self) -> float:
        """When the tween ends, in seconds."""
        return self.begin + self.dur

    def value(self, before: Any, seconds: float) -> Any:
        """The parameter at *seconds*, given its value *before* this tween (*seconds* is at or after the begin)."""
        if seconds >= self.finish and not self.freeze:
            return before
        start = before if self.start is None else self.start
        progress = 1.0 if self.dur <= 0 else min((seconds - self.begin) / self.dur, 1.0)
        return blend(start, self.end, self.ease(progress), self.whole)


@dataclass
class Timeline:
    """A component's parameter tweens and the values the parameters had before them.

    Attributes
    ----------
    base : dict
        Each tweened parameter's value before any tween.
    tracks : list of Track
        The tweens, in the order they were added.
    trigger : tuple of (Element, str) or None
        The element and event that start the timeline; None on the clock.
    shown : dict
        The parameter values the component was drawn with last, to tell whether they changed since.
    playing : bool
        Whether a scene plays the timeline frame by frame.
    """

    base: dict[str, Any] = field(default_factory=dict)
    tracks: list[Track] = field(default_factory=list)
    trigger: tuple[Element, str] | None = None
    shown: dict[str, Any] = field(default_factory=dict)
    playing: bool = False

    @property
    def duration(self) -> float:
        """When the last tween ends, in seconds."""
        return max((track.finish for track in self.tracks), default=0.0)

    def values(self, seconds: float) -> dict[str, Any]:
        """Every tweened parameter's value at *seconds*.

        Examples
        --------
        >>> from vecscript.model.elements.animation import Ease
        >>> line = Timeline(base={"value": 0.0})
        >>> line.tracks += [Track("value", 10.0, 0, 1, Ease()), Track("value", 0.0, 2, 1, Ease())]
        >>> [line.values(t)["value"] for t in (0.5, 1.5, 2.5)]
        [5.0, 10.0, 5.0]
        """
        found = dict(self.base)
        for track in sorted(self.tracks, key=lambda track: track.begin):
            if seconds + EPSILON >= track.begin:
                found[track.name] = track.value(found[track.name], seconds)
        return found

    def times(self, fps: float, release: float) -> list[float]:
        """Sample times: 0, then *fps* a second across every tween, and *release* after each that lets go."""
        found = {0.0}
        for track in self.tracks:
            count = max(1, round(track.dur * fps))
            found.update(track.begin + track.dur * index / count for index in range(count + 1))
            if not track.freeze:
                found.add(track.finish + release)
        return sorted(found)


def timeline_of(component: Element) -> Timeline:
    """The timeline of *component*, made on first use; restarted when its parameters were set since it drew."""
    fields = component.__dict__
    timeline: Timeline | None = fields.get(TIMELINE)
    now = {name: fields[name] for name in type(component).parameters}  # type: ignore[attr-defined]
    if timeline is None or any(not same(now[name], value) for name, value in timeline.shown.items()):
        timeline = Timeline(base=now)
        fields[TIMELINE] = timeline
    return timeline
