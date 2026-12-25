"""
The education icons: books and school, the tools of the lab and the classroom, and ideas.
"""

from __future__ import annotations

import math

from ...model.elements import Element
from ._draw import dots, outline, shape, solid
from ._geometry import Cubic, box, number
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="education.book")
def book(*, filled: bool = False) -> dict[str, Element]:
    """A closed book standing upright."""
    cover = "M4.5 18.5V5A2.5 2.5 0 0 1 7 2.5H19.5V16H7A2.5 2.5 0 0 0 4.5 18.5A2.5 2.5 0 0 0 7 21H19.5V16"
    if filled:
        return {"cover": solid("M4.5 18.5V5A2.5 2.5 0 0 1 7 2.5H19.5V21H7A2.5 2.5 0 0 1 4.5 18.5Z", "M19.5 16H7A2.5 2.5 0 0 0 4.5 18.5")}
    return {"cover": outline(cover)}


@ICONS.register(name="education.book_open")
def book_open(*, filled: bool = False) -> dict[str, Element]:
    """An open book."""
    pages = "M12 6.5C10 5 7 4.5 3 4.5V18C7 18 10 18.5 12 20C14 18.5 17 18 21 18V4.5C17 4.5 14 5 12 6.5Z"
    if filled:
        return {"pages": solid(pages, "M12 6.5V20")}
    return {"pages": outline(pages + "M12 6.5V20")}


@ICONS.register(name="education.graduation_cap")
def graduation_cap(*, filled: bool = False) -> dict[str, Element]:
    """A square academic cap with its tassel."""
    return {"board": shape("M12 4L2.5 9L12 14L21.5 9Z", filled),
            "cap": outline("M6.5 11.5V16c0 1.5 2.5 3 5.5 3s5.5-1.5 5.5-3V11.5"), "tassel": outline("M21.5 9V14.5")}


@ICONS.register(name="education.ruler")
def ruler() -> dict[str, Element]:
    """A ruler with its marks."""
    return {"ruler": outline(box(2.5, 7.5, 19, 9, 1.5)), "marks": outline("M6.5 7.5V10.5M10 7.5V12M13.5 7.5V10.5M17 7.5V12")}


@ICONS.register(name="education.calculator")
def calculator(*, filled: bool = False) -> dict[str, Element]:
    """A calculator: a display above a keypad."""
    case = box(5, 2.5, 14, 19, 2.5)
    keys = "M8.5 6.5H15.5" + "".join(f"M{x:g} {y:g}h0" for y in (11, 14.5, 18) for x in (8.5, 12, 15.5))
    if filled:
        return {"calculator": solid(case, keys)}
    return {"case": outline(case), "keys": outline(keys)}


@ICONS.register(name="education.lightbulb")
def lightbulb(*, filled: bool = False) -> dict[str, Element]:
    """A light bulb: an idea."""
    return {"glass": shape("M9 17.5C9 15.5 6 14 6 9.5a6 6 0 0 1 12 0C18 14 15 15.5 15 17.5Z" if filled
                           else "M9 17.5C9 15.5 6 14 6 9.5a6 6 0 0 1 12 0C18 14 15 15.5 15 17.5", filled),
            "base": outline("M9 17.5H15M10 20.5H14")}


@ICONS.register(name="education.puzzle")
def puzzle(*, filled: bool = False) -> dict[str, Element]:
    """A jigsaw piece."""
    return {"piece": shape("M3.75 7.75H8A2.5 2.5 0 1 1 12 7.75H16.25V12A2.5 2.5 0 1 1 16.25 16V20.25H3.75V16"
                           "A2.5 2.5 0 1 0 3.75 12Z", filled)}


@ICONS.register(name="education.flask")
def flask(*, filled: bool = False) -> dict[str, Element]:
    """A lab flask with liquid in it."""
    glass = "M10.5 3V9L4.75 18.25A1.5 1.5 0 0 0 6 20.5H18A1.5 1.5 0 0 0 19.25 18.25L13.5 9V3"
    parts: dict[str, Element] = {"rim": outline("M9 3H15")}
    if filled:
        parts["glass"] = solid(glass + "Z", "M7.5 14.5H16.5")
    else:
        parts["glass"] = outline(glass)
        parts["level"] = outline("M7.5 14.5H16.5")
    return parts


def _ellipse(rx: float, ry: float, degrees: float) -> str:
    """An ellipse around the grid's center, its long axis turned by *degrees*."""
    turn = math.radians(degrees)
    x, y = rx * math.cos(turn), rx * math.sin(turn)
    return (f"M{number(12 + x)} {number(12 + y)}A{number(rx)} {number(ry)} {number(degrees)} 1 1 {number(12 - x)} {number(12 - y)}"
            f"A{number(rx)} {number(ry)} {number(degrees)} 1 1 {number(12 + x)} {number(12 + y)}Z")


@ICONS.register(name="education.atom")
def atom() -> dict[str, Element]:
    """An atom: three orbits around a nucleus."""
    return {"orbits": outline("".join(_ellipse(9.5, 3.75, degrees) for degrees in (0, 60, 120))), "nucleus": dots([(12, 12)], 1.5)}


STRAND = (Cubic(7, 3, 7, 7.5, 17, 7.5, 17, 12), Cubic(17, 12, 17, 16.5, 7, 16.5, 7, 21))
"""One strand of the helix, from top left to bottom left; the other is its mirror image."""


def _rung(y: float) -> str:
    """A rung across the helix at height *y*, kept a little in from both strands."""
    piece = STRAND[0] if y < 12 else STRAND[1]
    low, high = 0.0, 1.0
    for _ in range(30):
        middle = (low + high) / 2
        low, high = (middle, high) if piece.at(middle)[1] < y else (low, middle)
    reach = abs(piece.at(low)[0] - 12) - 1.75
    return f"M{number(12 - reach)} {number(y)}H{number(12 + reach)}"


@ICONS.register(name="education.dna")
def dna() -> dict[str, Element]:
    """A double helix with its rungs."""
    return {"strands": outline("M7 3c0 4.5 10 4.5 10 9s-10 4.5-10 9M17 3c0 4.5-10 4.5-10 9s10 4.5 10 9"),
            "rungs": outline("".join(_rung(y) for y in (4.5, 10.25, 13.75, 19.5)))}


@ICONS.register(name="education.magnet")
def magnet(*, filled: bool = False) -> dict[str, Element]:
    """A horseshoe magnet."""
    return {"magnet": shape("M5 4.5V12a7 7 0 0 0 14 0V4.5H15V12a3 3 0 0 1-6 0V4.5Z", filled), "poles": outline("M5 8.5H9M15 8.5H19")}
