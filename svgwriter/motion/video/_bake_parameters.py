"""
Animated component parameters as SMIL: redraw the component at every sample and write its changes as animations.
"""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING, Any, cast

from ..._internal._animation._parameters import PLAYERS, Timeline, same
from ..._internal._parts import _BASE, PARTS, capture, remember
from ...model.elements.animation import AnimationElement
from ._bake import _Baker
from ._bake_record import Tape
from ._constants import BAKE_TOLERANCE, PARAMETER_FPS, PARAMETER_RELEASE

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["bake_parameters", "play_parameters"]

_MADE = "_component_parameter_animation"
"""Instance field marking an animation element baked from parameters, so the next bake replaces it."""


def _draw(component: Element, values: dict[str, Any]) -> None:
    fields = component.__dict__
    for name, value in values.items():
        fields[name] = value
    component.redraw()  # type: ignore[attr-defined]


def play_parameters(component: Element, seconds: float, *, timeline: Timeline) -> None:
    """Per-frame animation a scene runs: draw *component* with its parameters at *seconds* (when they change)."""
    values = timeline.values(seconds)
    fields = component.__dict__
    if any(not same(fields[name], value) for name, value in values.items()):
        _draw(component, values)
    timeline.shown = values


def _own_animations(component: Element) -> list[Element]:
    """The SMIL the user put on the component itself, kept across the bake."""
    return [child for child in component.children
            if isinstance(child, AnimationElement) and not child.__dict__.get(_MADE)]


def _install(component: Element, tape: Tape, kept: list[Element], drawn: dict[str, dict[str, Any]]) -> None:
    """Make *component* hold the baked copy's content and named parts, with *kept* animations after.

    *drawn* is each named part's attributes as drawn at the first sample, before part edits, so edits stay
    edits through the next redraw.
    """
    baked = cast("Element", tape.root)
    for animation in baked.iter():
        if isinstance(animation, AnimationElement):
            animation.__dict__[_MADE] = True
    content = list(baked.children)
    baked.clear()
    component.clear()
    for name in [name for name in component.attributes if name not in baked.attributes]:
        component.attributes.pop(name)
    for name, value in baked.attributes.items():
        component.attributes[name] = value
    for child in [*content, *kept]:
        component.add(child)
    top = next(iter(tape.elements))
    component.__dict__[PARTS] = {name: tape.baked.get((top, name), part)
                                 for name, part in component.__dict__.get(PARTS, {}).items()}
    component.__dict__[_BASE] = drawn
    remember(component)


def bake_parameters(component: Element, timeline: Timeline) -> list[Element]:
    """Redraw *component* through *timeline* and replace its content with the first drawing plus SMIL.

    The parameters are left at their values at 0 s, which the static drawing shows.

    Returns
    -------
    list of Element
        The animation elements written, to start them on an event.
    """
    kept = _own_animations(component)
    for animation in kept:
        component.remove(animation)
    capture(component)
    tape = Tape(component)
    times = timeline.times(PARAMETER_FPS, PARAMETER_RELEASE)
    drawn: dict[str, dict[str, Any]] = {}
    for seconds in times:
        _draw(component, timeline.values(seconds))
        drawn = drawn or {name: dict(base) for name, base in component.__dict__.get(_BASE, {}).items()}
        tape.capture()
    tape.place()
    baker = _Baker(tape, times, BAKE_TOLERANCE)
    for key in list(tape.elements):
        baker.bake(key)
    start = timeline.values(0.0)
    component.__dict__.update(start)
    timeline.shown = start
    _install(component, tape, kept, drawn)
    if baker.issues:
        warnings.warn(f"SMIL cannot express these changes, left out of the animation: "
                      f"{'; '.join(dict.fromkeys(baker.issues))}", stacklevel=5)
    return [node for node in component.iter() if isinstance(node, AnimationElement) and node.__dict__.get(_MADE)]


PLAYERS.update(bake=bake_parameters, play=play_parameters)
