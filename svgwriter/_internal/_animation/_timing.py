"""
SMIL timing: clock values, begin and end lists with sync bases, and the active interval at one moment.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .._constants import (
    ACTIVATE,
    CLOCK_RE,
    EPSILON,
    EVENT_SEQUENCES,
    EVENTBASE_RE,
    INDEFINITE,
    INTERVAL_LIMIT,
    SECONDS_PER_HOUR,
    SECONDS_PER_MINUTE,
    SYNC_DEPTH,
    SYNCBASE_RE,
    TIME_SCALE,
    TIMECOUNT_RE,
)

if TYPE_CHECKING:
    from ...model.elements.core import Element

__all__ = ["Fired", "Timing", "bubbling", "clock", "expand", "intervals", "iteration", "timing"]


def clock(value: object) -> float | None:
    """Seconds of a SMIL clock value (``2s``, ``150ms``, ``1:30``, ``0:01:30.5``), or None.

    Examples
    --------
    >>> clock("150ms"), clock("1:30"), clock("click")
    (0.15, 90.0, None)
    """
    text = str(value)
    match = TIMECOUNT_RE.match(text)
    if match:
        return float(match.group(1)) * TIME_SCALE[match.group(2)]
    match = CLOCK_RE.match(text)
    if match:
        hours = float(match.group(1) or 0)
        return hours * SECONDS_PER_HOUR + float(match.group(2)) * SECONDS_PER_MINUTE + float(match.group(3))
    return None


@dataclass(frozen=True)
class Fired:
    """One event that happened: the elements it bubbles through (its target first), its SVG 1.1 name and when.

    A *path* of None is an event on the whole document, which every listener hears.
    """

    path: tuple[Element, ...] | None
    event: str
    time: float

    def reaches(self, listener: Element) -> bool:
        """Whether a listener on *listener* hears the event."""
        return self.path is None or any(node is listener for node in self.path)


def bubbling(element: Element) -> tuple[Element, ...]:
    """The elements an event on *element* passes through: what a ``<use>`` shows, the element, its ancestors."""
    from ...model.elements.structure import Use

    path = []
    if isinstance(element, Use) and (shown := element.referenced()) is not None:
        path.append(shown)
    node: Element | None = element
    while node is not None:
        path.append(node)
        node = node.parent
    return tuple(path)


def expand(events: Sequence[Fired]) -> list[Fired]:
    """*events* with the ones each implies: a click is also a press, a release and an activation."""
    return [Fired(f.path, name, f.time) for f in events for name in EVENT_SEQUENCES.get(f.event, (f.event,))]


@dataclass(frozen=True)
class Timing:
    """One interval of an animation: when it begins, its simple duration and active length, and its fill."""

    begin: float
    dur: float | None
    active: float
    freeze: bool

    def progress(self, time: float) -> float | None:
        """Simple-time fraction in ``0..1`` at *time*, or None when the animation has no effect.

        Examples
        --------
        >>> Timing(1.0, 2.0, 2.0, False).progress(2.0)
        0.5
        >>> Timing(1.0, 2.0, 2.0, False).progress(4.0) is None
        True
        """
        if time < self.begin:
            return None
        elapsed = time - self.begin
        if elapsed >= self.active:
            if not self.freeze:
                return None
            if self.dur is None or math.isinf(self.active):
                return 1.0
            remainder = (self.active / self.dur) % 1.0
            return remainder if remainder > EPSILON else 1.0
        if self.dur is None:
            return 1.0
        return (elapsed % self.dur) / self.dur


def iteration(interval: Timing, time: float) -> int:
    """How many whole repeats of *interval* have played before the one shown at *time* (for ``accumulate``)."""
    if interval.dur is None or time < interval.begin:
        return 0
    elapsed = min(time - interval.begin, interval.active)
    if math.isinf(elapsed):
        return 0
    count = int(elapsed // interval.dur)
    return count - 1 if count and elapsed >= interval.active and (elapsed / interval.dur) % 1.0 <= EPSILON else count


def timing(animation: Element, time: float, depth: int = 0, events: Sequence[Fired] = ()) -> Timing:
    """The interval of *animation* that governs *time*: the latest begin at or before it.

    ``begin`` and ``end`` are lists of clock values and sync bases (``other.begin + 1s``,
    ``other.end``) and event bases (``button.click+1s``), which start at the *events* that reach them;
    following a link to the animation (``<a xlink:href="#fade">``) begins it too.
    ``indefinite`` and events that never happened never occur, so an animation that only has those never starts.

    Parameters
    ----------
    animation : Element
        An animation element inside its document.
    time : float
        The document time in seconds.
    depth : int, optional
        How many sync bases led here (guards cycles). Defaults to 0.
    events : sequence of Fired, optional
        The events that happened, with the ones each implies (see :func:`expand`). Defaults to none.

    Returns
    -------
    Timing
        The governing interval; its ``begin`` is infinite when none has started.

    Examples
    --------
    >>> import svgwriter as svg
    >>> doc = svg.Document.from_string(
    ...     '<svg xmlns="http://www.w3.org/2000/svg"><rect><set id="a" attributeName="x" to="1" '
    ...     'begin="1s" dur="2s"/><set attributeName="y" to="1" begin="a.end+1s; click"/></rect></svg>')
    >>> first, second = doc.root.iter("set")
    >>> timing(second, 10.0).begin
    4.0
    """
    found = intervals(animation, time, depth, events)
    started = [interval for interval in found if interval[0] <= time + EPSILON]
    dur, active, freeze = _durations(animation)
    if started:
        begin, end = started[-1]
        return Timing(begin, dur, end - begin, freeze)
    return Timing(found[0][0] if found else math.inf, dur, active, freeze)


def _durations(animation: Element) -> tuple[float | None, float, bool]:
    """The simple duration (None when indefinite), the active duration before ``end`` and the fill."""
    raw_dur = str(animation.get("dur", ""))
    dur = clock(raw_dur) if raw_dur != INDEFINITE else None
    count, repeat_dur = animation.get("repeatCount"), animation.get("repeatDur")
    active = math.inf if dur is None else dur
    if count is not None:
        active = math.inf if str(count) == INDEFINITE else (dur or 0.0) * float(count)
    if repeat_dur is not None:
        limit = math.inf if str(repeat_dur) == INDEFINITE else clock(repeat_dur) or math.inf
        active = limit if count is None else min(active, limit)
    return (dur if dur else None), active, str(animation.get("fill", "remove")) == "freeze"


def intervals(animation: Element, until: float, depth: int = 0,
              events: Sequence[Fired] = ()) -> list[tuple[float, float]]:
    """The ``(begin, end)`` intervals *animation* plays, in order, up to the first that begins after *until*.

    Each interval begins at the first begin instant at or after the previous end, so a begin list that
    refers back to the animation's own end (``begin="0s; fade.end+1s"``) repeats it.
    """
    _, active, _ = _durations(animation)
    found: list[tuple[float, float]] = []
    while len(found) < INTERVAL_LIMIT:
        floor = found[-1][1] if found else -math.inf
        begins = (_instants(animation, "begin", depth, events, found, until) if animation.get("begin") is not None
                  else [0.0]) + _activations(animation, events)
        later = [b for b in begins if b >= floor - EPSILON and (not found or b > found[-1][0] + EPSILON)]
        if not later:
            break
        begin = min(later)
        end = begin + active
        if animation.get("end") is not None:
            ends = [e for e in _instants(animation, "end", depth, events, [*found, (begin, end)], until) if e >= begin]
            if ends:
                end = min(end, min(ends))
        found.append((begin, end))
        if begin > until or not math.isfinite(end):
            break
    return found


def _instants(animation: Element, name: str, depth: int, events: Sequence[Fired] = (),
              own: list[tuple[float, float]] | None = None, until: float = math.inf) -> list[float]:
    """The instants of the *name* (``begin`` or ``end``) list; sync bases on the animation itself read *own*."""
    times = []
    for token in str(animation.get(name)).split(";"):
        token = token.strip()
        value = clock(token)
        if value is not None:
            times.append(value)
            continue
        match = SYNCBASE_RE.match(token)
        if match is None:
            times.extend(_event_instants(animation, token, events))
            continue
        if depth >= SYNC_DEPTH:
            continue
        base = animation.root.get_element_by_id(match.group(1))
        if base is None:
            continue
        offset = _offset(match.group(3), match.group(4))
        if offset is None:
            continue
        played = (own or []) if base is animation else intervals(base, until, depth + 1, events)
        for begin, end in played:
            moment = begin if match.group(2) == "begin" else end
            if math.isfinite(moment):
                times.append(moment + offset)
    return times


def _activations(animation: Element, events: Sequence[Fired]) -> list[float]:
    """When a link to *animation* (``<a xlink:href="#fade">``) was followed: following one begins it."""
    name = animation.id if events else None
    if not name:
        return []
    target = f"#{name}"
    return [f.time for f in events if f.event == ACTIVATE and f.path
            and any(node.tag == "a" and str(node.get("xlink:href") or node.get("href") or "") == target
                    for node in f.path)]


def _offset(sign: str | None, text: str | None) -> float | None:
    value = clock(text.replace(" ", "")) if text else 0.0
    return None if value is None else (-value if sign == "-" else value)


def _event_instants(animation: Element, token: str, events: Sequence[Fired]) -> list[float]:
    """The moments an event base (``click``, ``go.mouseover+1s``) begins at, given the *events* that happened."""
    match = EVENTBASE_RE.match(token) if events else None
    if match is None:
        return []
    offset = _offset(match.group(3), match.group(4))
    if offset is None:
        return []
    source, event = match.group(1), match.group(2)
    if event.startswith("accessKey"):
        return [f.time + offset for f in events if f.event == event]
    listener = animation.root.get_element_by_id(source) if source else _listener(animation)
    if listener is None:
        return []
    return [f.time + offset for f in events if f.event == event and f.reaches(listener)]


def _listener(animation: Element) -> Element | None:
    href = animation.get("xlink:href") or animation.get("href")
    return animation.root.get_element_by_id(str(href).lstrip("#")) if href else animation.parent
