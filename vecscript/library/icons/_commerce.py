"""
The commerce icons: shopping, paying, money and delivery.
"""

from __future__ import annotations

import math

from ...model.elements import Element
from ._constants import GAP, STROKE
from ._draw import dots, outline, shape, solid
from ._geometry import Segment, Straight, box, circle, number, path_data, trim
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="commerce.cart")
def cart(*, filled: bool = False) -> dict[str, Element]:
    """A shopping cart on two wheels."""
    return {"handle": outline("M2.5 3.5H5L5.75 7"),
            "basket": shape("M5.75 7H20.5L18.6 14.4a1.5 1.5 0 0 1-1.45 1.1H8.85a1.5 1.5 0 0 1-1.47-1.2Z", filled),
            "wheels": dots([(9.5, 19.5), (16.5, 19.5)], 1.75)}


@ICONS.register(name="commerce.bag")
def bag(*, filled: bool = False) -> dict[str, Element]:
    """A shopping bag with its handle."""
    return {"bag": shape("M6.2 7.5H17.8a1 1 0 0 1 1 .92L19.9 19.4a1 1 0 0 1-1 1.1H5.1a1 1 0 0 1-1-1.1L5.2 8.42a1 1 0 0 1 1-.92Z", filled),
            "handle": outline("M9 10V6a3 3 0 0 1 6 0V10")}


@ICONS.register(name="commerce.store")
def store() -> dict[str, Element]:
    """A shop front under a scalloped awning."""
    return {"awning": outline("M3.5 9.5L5 4H19L20.5 9.5" + "a2.83 2.83 0 0 1-5.67 0" * 3),
            "walls": outline("M5 12V20.5H19V12M10 20.5V15.5H14V20.5")}


@ICONS.register(name="commerce.credit_card")
def credit_card(*, filled: bool = False) -> dict[str, Element]:
    """A bank card with its stripe."""
    card, marks = box(2.5, 5, 19, 14, 2.5), "M2.5 10H21.5M6 15H9.5"
    if filled:
        return {"card": solid(card, marks)}
    return {"card": outline(card), "marks": outline(marks)}


@ICONS.register(name="commerce.wallet")
def wallet(*, filled: bool = False) -> dict[str, Element]:
    """A wallet with a clasp on its side."""
    body, clasp = box(3, 5, 18, 15, 2.5), "M21 10.5H17a2 2 0 0 0 0 4H21"
    if filled:
        return {"wallet": solid(body, clasp)}
    return {"wallet": outline(body), "clasp": outline(clasp)}


@ICONS.register(name="commerce.banknote")
def banknote(*, filled: bool = False) -> dict[str, Element]:
    """A banknote with a round seal in the middle."""
    note, marks = box(2.5, 6, 19, 12, 2), "M14.75 12a2.75 2.75 0 1 1-5.5 0a2.75 2.75 0 1 1 5.5 0ZM6 12h0M18 12h0"
    if filled:
        return {"note": solid(note, marks)}
    return {"note": outline(note), "marks": outline(marks)}


@ICONS.register(name="commerce.coins")
def coins(*, filled: bool = False) -> dict[str, Element]:
    """Two coins, one in front of the other."""
    front, back = (9, 13.5, 6), (15, 10.5, 6)
    behind = trim(circle(*back), lambda x, y: math.dist((x, y), front[:2]) <= front[2] + GAP + STROKE / 2 + 0.5)
    return {"back": outline(behind), "front": shape(circle(*front), filled)}


@ICONS.register(name="commerce.receipt")
def receipt(*, filled: bool = False) -> dict[str, Element]:
    """A till receipt with a torn edge and printed lines."""
    edge = "".join(f"L{number(18.5 - 2.6 * step)} {19.5 if step % 2 else 21}" for step in range(1, 6))
    paper, lines = f"M5.5 3H18.5V21{edge}Z", "M9 8H15M9 12H15M9 16H12"
    if filled:
        return {"receipt": solid(paper, lines)}
    return {"receipt": outline(paper), "lines": outline(lines)}


@ICONS.register(name="commerce.price_tag")
def price_tag(*, filled: bool = False) -> dict[str, Element]:
    """A hanging price tag with a hole and two lines of print."""
    tag = "M7 9.5L11 4.5H13L17 9.5V19a1.5 1.5 0 0 1-1.5 1.5H8.5A1.5 1.5 0 0 1 7 19Z"
    marks = "M12 9h0M9.75 13.5H14.25M9.75 17H12.75"
    if filled:
        return {"tag": solid(tag, marks)}
    return {"tag": outline(tag), "marks": outline(marks)}


@ICONS.register(name="commerce.percent")
def percent() -> dict[str, Element]:
    """The percent sign: a discount."""
    return {"slash": outline("M18.5 5.5L5.5 18.5"), "rings": outline(path_data(circle(7, 7, 2.5)) + path_data(circle(17, 17, 2.5)))}


@ICONS.register(name="commerce.gift")
def gift(*, filled: bool = False) -> dict[str, Element]:
    """A wrapped present tied with a bow."""
    return {"lid": shape(box(3.5, 8, 17, 4.5, 1), filled),
            "box": outline("M5 12.5V19a1.5 1.5 0 0 0 1.5 1.5H17.5A1.5 1.5 0 0 0 19 19V12.5M12 8V20.5"),
            "bow": outline("M12 8C10 8 7.5 7 7.5 5.25a1.75 1.75 0 0 1 3.5-.25L12 8"
                           "M12 8C14 8 16.5 7 16.5 5.25a1.75 1.75 0 0 0-3.5-.25L12 8")}


@ICONS.register(name="commerce.package")
def package(*, filled: bool = False) -> dict[str, Element]:
    """A parcel seen from a corner, with tape across its top."""
    if filled:
        return {"box": solid("M12 3L20.5 7.5V16.5L12 21L3.5 16.5V7.5Z", "M3.5 7.5L12 12L20.5 7.5M12 12V21")}
    return {"box": outline("M12 3L20.5 7.5V16.5L12 21L3.5 16.5V7.5Z"), "edges": outline("M3.5 7.5L12 12L20.5 7.5M12 12V21"),
            "tape": outline("M7.75 5.25L16.25 9.75")}


WHEELS = ((7, 17.5), (17.5, 17.5))


@ICONS.register(name="commerce.truck")
def truck() -> dict[str, Element]:
    """A delivery truck: a cargo box, a cab and two wheels."""
    body: list[Segment] = [*box(2.5, 5, 12, 12, 1.5), Straight(14.5, 9, 18.5, 9), Straight(18.5, 9, 21.5, 12.5),
                           Straight(21.5, 12.5, 21.5, 17), Straight(21.5, 17, 14.5, 17)]
    kept = trim(body, lambda x, y: any(math.dist((x, y), wheel) <= 2.25 + GAP + STROKE / 2 for wheel in WHEELS))
    return {"body": outline(kept), "wheels": outline(path_data(circle(*WHEELS[0], 2.25)) + path_data(circle(*WHEELS[1], 2.25)))}
