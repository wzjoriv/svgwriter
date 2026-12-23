"""
The communication icons: mail, messages, calls and the ways a message is sent or announced.
"""

from __future__ import annotations

from ...model.elements import Element
from ._draw import outline, shape, solid
from ._geometry import box, circle
from ._registry import ICONS

__all__: list[str] = []

ENVELOPE = "M5.5 5.5H18.5a2.5 2.5 0 0 1 2.5 2.5V16a2.5 2.5 0 0 1-2.5 2.5H5.5A2.5 2.5 0 0 1 3 16V8A2.5 2.5 0 0 1 5.5 5.5Z"


@ICONS.register(name="communication.mail")
def mail(*, filled: bool = False) -> dict[str, Element]:
    """A closed envelope."""
    flap = "M3.5 7.5L12 13.5L20.5 7.5"
    if filled:
        return {"envelope": solid(ENVELOPE, flap)}
    return {"envelope": outline(ENVELOPE), "flap": outline(flap)}


@ICONS.register(name="communication.mail_open")
def mail_open(*, filled: bool = False) -> dict[str, Element]:
    """An open envelope."""
    body = ("M3.5 10.25V18a2.5 2.5 0 0 0 2.5 2.5H18a2.5 2.5 0 0 0 2.5-2.5V10.25a1.5 1.5 0 0 0-.7-1.27L12.8 4.6"
            "a1.5 1.5 0 0 0-1.6 0L4.2 8.98a1.5 1.5 0 0 0-.7 1.27Z")
    fold = "M4 10L12 15.5L20 10"
    if filled:
        return {"envelope": solid(body, fold)}
    return {"envelope": outline(body), "fold": outline(fold)}


@ICONS.register(name="communication.inbox")
def inbox(*, filled: bool = False) -> dict[str, Element]:
    """A tray with a dip in its floor where letters land."""
    tray = ("M7.4 4.5H16.6a1.5 1.5 0 0 1 1.42 1.03L20.5 13V18a2.5 2.5 0 0 1-2.5 2.5H6A2.5 2.5 0 0 1 3.5 18V13"
            "L5.98 5.53A1.5 1.5 0 0 1 7.4 4.5Z")
    dip = "M3.5 13H8L9.5 15.5H14.5L16 13H20.5"
    if filled:
        return {"tray": solid(tray, dip)}
    return {"tray": outline(tray), "dip": outline(dip)}


@ICONS.register(name="communication.send")
def send(*, filled: bool = False) -> dict[str, Element]:
    """A paper plane flying to the upper right."""
    plane, fold = "M20.5 3.5L14.5 20.5L11 13L3.5 9.5Z", "M20.5 3.5L11 13"
    if filled:
        return {"plane": solid(plane, fold)}
    return {"plane": outline(plane), "fold": outline(fold)}


@ICONS.register(name="communication.reply")
def reply() -> dict[str, Element]:
    """An arrow turning back to the left and down: answer a message."""
    return {"head": outline("M9.5 6L4 11.5L9.5 17"), "shaft": outline("M4 11.5H14a6 6 0 0 1 6 6V19")}


@ICONS.register(name="communication.chat")
def chat(*, filled: bool = False) -> dict[str, Element]:
    """A speech bubble with a tail at its lower left."""
    return {"bubble": shape("M6 4.5H18a2.5 2.5 0 0 1 2.5 2.5V14a2.5 2.5 0 0 1-2.5 2.5H10.5L6 20V16.5A2.5 2.5 0 0 1 3.5 14V7"
                            "A2.5 2.5 0 0 1 6 4.5Z", filled)}


@ICONS.register(name="communication.chats")
def chats(*, filled: bool = False) -> dict[str, Element]:
    """Two speech bubbles, one behind the other: a conversation."""
    return {"back": outline("M8.5 7V5a2 2 0 0 1 2-2H19a2 2 0 0 1 2 2V10.5a2 2 0 0 1-2 2H18.5V15L16 12.5"),
            "front": shape("M5 9H13.5a2 2 0 0 1 2 2V16a2 2 0 0 1-2 2H9L5.5 21V18H5a2 2 0 0 1-2-2V11a2 2 0 0 1 2-2Z", filled)}


@ICONS.register(name="communication.phone")
def phone(*, filled: bool = False) -> dict[str, Element]:
    """A telephone handset."""
    return {"handset": shape("M5.5 3.5H8.25a1 1 0 0 1 .95.68L10.4 8a1 1 0 0 1-.3 1.07L8.25 10.75A11.5 11.5 0 0 0 13.25 15.75"
                             "L14.93 13.9a1 1 0 0 1 1.07-.3L19.82 14.8a1 1 0 0 1 .68.95V18.5a2 2 0 0 1-2 2"
                             "C10.5 20.5 3.5 13.5 3.5 5.5a2 2 0 0 1 2-2Z", filled)}


@ICONS.register(name="communication.at")
def at() -> dict[str, Element]:
    """The at sign."""
    return {"ring": outline(circle(12, 12, 3.75)),
            "tail": outline("M15.75 8.25V13.25a2.5 2.5 0 0 0 5 0V12a8.75 8.75 0 1 0-3.5 7")}


@ICONS.register(name="communication.contact")
def contact(*, filled: bool = False) -> dict[str, Element]:
    """An address book: a card with a person on it and tabs down its side."""
    card = box(5.5, 3, 15, 18, 2.5)
    person = "M15 10a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0ZM8.75 17a3.75 3.75 0 0 1 7.5 0"
    parts: dict[str, Element] = {"tabs": outline("M3.5 7.5H5.5M3.5 12H5.5M3.5 16.5H5.5")}
    if filled:
        parts["card"] = solid(card, person)
    else:
        parts["card"] = outline(card)
        parts["person"] = outline(person)
    return parts


@ICONS.register(name="communication.megaphone")
def megaphone(*, filled: bool = False) -> dict[str, Element]:
    """A megaphone with its handle: an announcement."""
    return {"horn": shape("M3.5 10.5a1.5 1.5 0 0 1 1.5-1.5H8L17 4.5V19.5L8 15H5a1.5 1.5 0 0 1-1.5-1.5Z", filled),
            "handle": outline("M7.5 15V18.5a1.5 1.5 0 0 0 3 0V16.25"), "sound": outline("M20.5 10V14")}
