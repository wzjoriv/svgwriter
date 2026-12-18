"""
Animating a component's parameters: ``gauge.animate.value(70, 1)`` redraws it over time.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Any

from ..._internal._animation._parameters import PLAYERS, Track, timeline_of, whole_number
from ..._internal._animation._scenes import scene_of
from ..theme.theme import motion_defaults
from .animation import Ease

if TYPE_CHECKING:
    from collections.abc import Callable

    from ...types import EaseLike
    from ._motion import Motion
    from .core import Element

__all__ = ["parameter_preset", "parameters_of", "tween_parameter"]


def parameters_of(element: Element) -> tuple[str, ...]:
    """The parameters of a component that draws itself; empty for other elements."""
    cls = type(element)
    return tuple(getattr(cls, "parameters", ())) if callable(getattr(cls, "draw", None)) else ()


def tween_parameter(element: Element, name: str, end: Any, duration: float | None = None, *, begin: float = 0.0,
                    start: Any = None, freeze: bool = True, ease: EaseLike | None = None,
                    repeat: float | str | None = None, trigger: tuple[Element, str] | None = None) -> None:
    """Add a tween of parameter *name* to the component's timeline and play it.

    In a scene that owns the component the timeline runs frame by frame; anywhere else (or after an event) the
    component is redrawn at every sample and its changes are written as SMIL.

    Raises
    ------
    ValueError
        If the component's parameters already animate on another trigger (the clock or another event), *duration*
        or *begin* is negative, or *repeat* is given (a parameter tween plays once).
    """
    if repeat is not None:
        raise ValueError(f"parameter {name!r} tweens once; repeat is for attributes")
    duration, ease = motion_defaults(element, duration, ease)
    if duration < 0 or begin < 0:
        raise ValueError(f"duration and begin must be 0 or more, got duration={duration}, begin={begin}")
    timeline = timeline_of(element)
    if timeline.tracks and not _same_trigger(timeline.trigger, trigger):
        raise ValueError(f"the parameters of {type(element).__name__} already animate "
                         f"{_describe(timeline.trigger)}; one component plays its parameter tweens on the clock "
                         "or after one event, so animate a second copy for the other")
    timeline.trigger = trigger
    timeline.tracks.append(Track(name, end, begin, duration, Ease(ease if ease is not None else "linear"), start,
                                 freeze, whole_number(type(element), name)))
    scene = scene_of(element) if trigger is None else None
    if scene is None:
        made = PLAYERS["bake"](element, timeline)
        if trigger is not None:
            _start_on(made, *trigger)
    elif not timeline.playing:
        scene.attach(element, PLAYERS["play"], timeline=timeline)
        timeline.playing = True


def _start_on(animations: list[Element], source: Element, event: str) -> None:
    """Start *animations* on *event* on *source*, played back by its reverse event where it has one."""
    from ..._internal._presets import EVENTS
    from ._motion_events import EventStart, _seconds, play_back

    back = EVENTS.get(event).back_event is not None
    for animation in animations:
        animation.attributes["begin"] = EventStart(source, event, _seconds(animation.get("begin")))
        if back:
            play_back(animation, EventStart(source, event, back=True))


def _same_trigger(a: tuple[Element, str] | None, b: tuple[Element, str] | None) -> bool:
    if a is None or b is None:
        return a is b
    return a[0] is b[0] and a[1] == b[1]


def _describe(trigger: tuple[Element, str] | None) -> str:
    return "on the clock" if trigger is None else f"on {trigger[1]!r}"


def parameter_preset(motion: Motion, name: str, trigger: tuple[Element, str] | None = None
                     ) -> Callable[..., Any]:
    """``element.animate.<parameter>``: tween one parameter of a component to a value."""

    def preset(to: Any, duration: float | None = None, *, begin: float = 0.0, start: Any = None, freeze: bool = True,
               ease: EaseLike | None = None) -> Any:
        tween_parameter(motion.element, name, to, duration, begin=begin, start=start, freeze=freeze, ease=ease,
                        trigger=trigger)
        return motion

    functools.update_wrapper(preset, _template, assigned=("__doc__",))
    preset.__name__ = preset.__qualname__ = name
    return preset


def _template() -> None:
    """Tween this component parameter to *to*, redrawing the component over time.

    Parameters
    ----------
    to : object
        The value at the end. Numbers, points, numeric lists and colors blend (an ``int`` parameter stays
        whole); other values switch halfway.
    duration : float, optional
        Seconds. Defaults to the theme's motion duration.
    begin : float, optional
        Seconds before it starts. Defaults to 0.
    start : object, optional
        The value at the start. Defaults to the value the parameter has when the tween begins.
    freeze : bool, optional
        Keep the end value afterwards. Defaults to True.
    ease : str, tuple, callable or Ease, optional
        Timing curve. Defaults to the theme's motion easing.

    Returns
    -------
    Motion
        The element's presets, to chain.
    """
