"""
The people icons: a person, a group, adding or removing someone, and identity.
"""

from __future__ import annotations

from ...model.elements import Element
from ._draw import outline, shape, solid
from ._geometry import box, circle
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="people.user")
def user(*, filled: bool = False) -> dict[str, Element]:
    """A person's head and shoulders."""
    return {"head": shape(circle(12, 8, 4), filled),
            "body": shape("M4.5 20.5C4.5 16.5 7.75 14 12 14S19.5 16.5 19.5 20.5Z" if filled
                          else "M4.5 20.5C4.5 16.5 7.75 14 12 14S19.5 16.5 19.5 20.5", filled)}


def _beside(sign: str, filled: bool) -> dict[str, Element]:
    """A person moved left to make room for the mark *sign* at the right."""
    body = "M3 20.5C3 16.75 5.9 14.25 9.5 14.25S16 16.75 16 20.5"
    return {"head": shape(circle(9.5, 8, 3.75), filled), "body": shape(body + "Z" if filled else body, filled),
            "sign": outline(sign)}


@ICONS.register(name="people.user_plus")
def user_plus(*, filled: bool = False) -> dict[str, Element]:
    """A person with a plus sign: add someone."""
    return _beside("M19 8.5V14.5M16 11.5H22", filled)


@ICONS.register(name="people.user_minus")
def user_minus(*, filled: bool = False) -> dict[str, Element]:
    """A person with a minus sign: remove someone."""
    return _beside("M16 11.5H22", filled)


@ICONS.register(name="people.user_check")
def user_check(*, filled: bool = False) -> dict[str, Element]:
    """A person with a check mark: someone confirmed."""
    return _beside("M15.75 11.5L17.75 13.5L21.75 9.5", filled)


@ICONS.register(name="people.users")
def users(*, filled: bool = False) -> dict[str, Element]:
    """Two people, one behind the other: a group."""
    body = "M2.5 20.5C2.5 16.75 5.4 14.25 9 14.25S15.5 16.75 15.5 20.5"
    return {"back": outline("M15 4.4a3.5 3.5 0 0 1 0 6.7M17.5 14.5c2.4.6 4 2.75 4 6"),
            "head": shape(circle(9, 8, 3.75), filled), "body": shape(body + "Z" if filled else body, filled)}


@ICONS.register(name="people.user_circle")
def user_circle(*, filled: bool = False) -> dict[str, Element]:
    """A person in a circle: an account."""
    figure = "M15 10a3 3 0 1 1-6 0a3 3 0 1 1 6 0ZM6.5 18.5C7.75 16.5 9.75 15.5 12 15.5s4.25 1 5.5 3"
    ring = "M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0Z"
    if filled:
        return {"badge": solid(ring, figure)}
    return {"ring": outline(ring), "person": outline(figure)}


@ICONS.register(name="people.id_card")
def id_card(*, filled: bool = False) -> dict[str, Element]:
    """An identity card with a portrait and two lines."""
    card, marks = box(2.5, 5, 19, 14, 2.5), "M10.5 10.5a2 2 0 1 1-4 0a2 2 0 1 1 4 0ZM5.5 16a3 3 0 0 1 6 0M14.5 10H18.5M14.5 14H17.5"
    if filled:
        return {"card": solid(card, marks)}
    return {"card": outline(card), "marks": outline(marks)}
