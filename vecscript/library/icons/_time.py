"""
The time icons: clocks, calendars, timers and alarms.
"""

from __future__ import annotations

from ...model.elements import Element
from ._draw import outline, shape, solid
from ._geometry import circle
from ._registry import ICONS

__all__: list[str] = []

PAGE = "M6 5.5H18a2.5 2.5 0 0 1 2.5 2.5V18a2.5 2.5 0 0 1-2.5 2.5H6A2.5 2.5 0 0 1 3.5 18V8A2.5 2.5 0 0 1 6 5.5Z"
"""A calendar's page."""


@ICONS.register(name="time.clock")
def clock(*, filled: bool = False) -> dict[str, Element]:
    """A clock face with its hands."""
    hands = "M12 7V12L15.5 14"
    if filled:
        return {"face": solid("M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0Z", hands)}
    return {"face": outline(circle(12, 12, 9)), "hands": outline(hands)}


@ICONS.register(name="time.history")
def history() -> dict[str, Element]:
    """A clock face drawn by an arrow turning back: what happened before."""
    return {"arrow": outline("M3.5 12a8.5 8.5 0 1 0 2.5-6M3.5 3.5V8H8"), "hands": outline("M12 7.5V12L15 14")}


@ICONS.register(name="time.alarm")
def alarm(*, filled: bool = False) -> dict[str, Element]:
    """An alarm clock with its bells and feet."""
    hands = "M12 9.5V13L14.5 14.5"
    parts: dict[str, Element] = {"bells": outline("M3.5 6.5L6.5 3.5M20.5 6.5L17.5 3.5"),
                                 "feet": outline("M6.75 18.75L5 20.5M17.25 18.75L19 20.5")}
    if filled:
        parts["face"] = solid("M19.5 13a7.5 7.5 0 1 1-15 0a7.5 7.5 0 1 1 15 0Z", hands)
    else:
        parts["face"] = outline(circle(12, 13, 7.5))
        parts["hands"] = outline(hands)
    return parts


@ICONS.register(name="time.stopwatch")
def stopwatch(*, filled: bool = False) -> dict[str, Element]:
    """A stopwatch with its crown button."""
    hand = "M12 13.5L14.5 11"
    parts: dict[str, Element] = {"crown": outline("M10 2.5H14M12 2.5V6M18 7.5L19.5 6")}
    if filled:
        parts["face"] = solid("M19.5 13.5a7.5 7.5 0 1 1-15 0a7.5 7.5 0 1 1 15 0Z", hand)
    else:
        parts["face"] = outline(circle(12, 13.5, 7.5))
        parts["hand"] = outline(hand)
    return parts


@ICONS.register(name="time.timer")
def timer() -> dict[str, Element]:
    """A dial with a wedge of time marked off from twelve o'clock."""
    return {"face": outline(circle(12, 12, 9)), "wedge": shape("M12 12V6.5A5.5 5.5 0 0 1 16.76 14.75Z", True)}


@ICONS.register(name="time.hourglass")
def hourglass(*, filled: bool = False) -> dict[str, Element]:
    """An hourglass."""
    return {"ends": outline("M6 3H18M6 21H18"),
            "glass": shape("M7.5 3V6.5L12 12L7.5 17.5V21H16.5V17.5L12 12L16.5 6.5V3Z", filled)}


@ICONS.register(name="time.calendar")
def calendar(*, filled: bool = False) -> dict[str, Element]:
    """A page of a calendar with its rings."""
    rings = outline("M8 3.5V7.5M16 3.5V7.5")
    if filled:
        return {"page": solid(PAGE, "M3.5 10.5H20.5"), "rings": rings}
    return {"page": outline(PAGE + "M3.5 10.5H20.5"), "rings": rings}


@ICONS.register(name="time.calendar_check")
def calendar_check(*, filled: bool = False) -> dict[str, Element]:
    """A calendar page with a check mark: a date that is set."""
    rings, mark = outline("M8 3.5V7.5M16 3.5V7.5"), "M8.75 15L11 17.25L15.5 12.75"
    if filled:
        return {"page": solid(PAGE, "M3.5 10.5H20.5" + mark), "rings": rings}
    return {"page": outline(PAGE + "M3.5 10.5H20.5"), "rings": rings, "check": outline(mark)}
