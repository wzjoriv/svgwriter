"""
The travel icons: places and maps, finding the way, ways of getting there and somewhere to stay.
"""

from __future__ import annotations

import math

from ...model.elements import Element
from ._draw import dots, group, outline, shape, solid
from ._geometry import Arc, box, circle, number, path_data
from ._registry import ICONS

__all__: list[str] = []


def _pin(cx: float, cy: float, radius: float, tip: float) -> str:
    """A map pin: a circle around ``(cx, cy)`` drawn down to a point *tip* below its center."""
    half = math.asin(radius / tip)
    left, right = math.pi / 2 + (math.pi / 2 - half), math.pi / 2 - (math.pi / 2 - half)
    lx, ly = cx + radius * math.cos(left), cy + radius * math.sin(left)
    return (f"M{number(cx)} {number(cy + tip)}L{number(lx)} {number(ly)}"
            + Arc(cx, cy, radius, left, right + math.tau).command() + "Z")


@ICONS.register(name="travel.location")
def location(*, filled: bool = False) -> dict[str, Element]:
    """A map pin."""
    pin = _pin(12, 9.75, 6.75, 11.75)
    if filled:
        return {"pin": shape(pin + "M15.25 9.75a3.25 3.25 0 1 1-6.5 0a3.25 3.25 0 1 1 6.5 0Z", True, holes=True)}
    return {"pin": outline(pin), "dot": outline(circle(12, 9.75, 2.5))}


@ICONS.register(name="travel.map")
def folded_map(*, filled: bool = False) -> dict[str, Element]:
    """A folded map."""
    sheet, folds = "M3.5 6L9 3.5L15 6L20.5 3.5V18L15 20.5L9 18L3.5 20.5Z", "M9 3.5V18M15 6V20.5"
    if filled:
        return {"map": solid(sheet, folds)}
    return {"map": outline(sheet), "folds": outline(folds)}


@ICONS.register(name="travel.compass")
def compass(*, filled: bool = False) -> dict[str, Element]:
    """A compass: a needle in a ring."""
    return {"ring": outline(circle(12, 12, 9)), "needle": shape("M15.75 8.25L13.5 13.5L8.25 15.75L10.5 10.5Z", filled)}


@ICONS.register(name="travel.navigation")
def navigation(*, filled: bool = False) -> dict[str, Element]:
    """An arrowhead pointing up: the way ahead."""
    return {"arrow": shape("M12 3L19.5 20.5L12 16.5L4.5 20.5Z", filled)}


@ICONS.register(name="travel.route")
def route() -> dict[str, Element]:
    """A winding road between a start and an end."""
    return {"road": outline("M5.5 15.5V9.75a3.25 3.25 0 0 1 6.5 0V14.25a3.25 3.25 0 0 0 6.5 0V8.5"),
            "ends": outline(path_data(circle(5.5, 18, 2.5)) + path_data(circle(18.5, 6, 2.5)))}


@ICONS.register(name="travel.globe")
def globe() -> dict[str, Element]:
    """A globe with a meridian and the equator."""
    return {"globe": outline(circle(12, 12, 9)),
            "lines": outline("M12 3c-2.5 2.5-3.75 5.5-3.75 9s1.25 6.5 3.75 9c2.5-2.5 3.75-5.5 3.75-9S14.5 5.5 12 3ZM3 12H21")}


@ICONS.register(name="travel.building")
def building(*, filled: bool = False) -> dict[str, Element]:
    """An office block with rows of windows and a door."""
    block = "M5 20.5V5a1.5 1.5 0 0 1 1.5-1.5H17.5A1.5 1.5 0 0 1 19 5V20.5"
    windows = "".join(f"M{x:g} {y:g}h0" for y in (7.5, 11, 14.5) for x in (9, 15)) + "M10.5 20.5V17.5H13.5V20.5"
    if filled:
        return {"building": solid(block + "Z", windows), "ground": outline("M3 20.5H21")}
    return {"building": outline(block), "ground": outline("M3 20.5H21"), "windows": outline(windows)}


@ICONS.register(name="travel.bed")
def bed() -> dict[str, Element]:
    """A bed with a pillow: a place to stay."""
    return {"frame": outline("M3 5.5V20M3 16H21V20M21 16V13a2.5 2.5 0 0 0-2.5-2.5H10.5V16"), "pillow": dots([(6.75, 12.25)], 2)}


@ICONS.register(name="travel.luggage")
def luggage(*, filled: bool = False) -> dict[str, Element]:
    """A suitcase with its handle."""
    case, straps = box(4.5, 7, 15, 13.5, 2.5), "M9 7V20.5M15 7V20.5"
    parts: dict[str, Element] = {"handle": outline("M9 7V4.5a1 1 0 0 1 1-1H14a1 1 0 0 1 1 1V7")}
    if filled:
        parts["case"] = solid(case, straps)
    else:
        parts["case"] = outline(case)
        parts["straps"] = outline(straps)
    return parts


@ICONS.register(name="travel.ticket")
def ticket(*, filled: bool = False) -> dict[str, Element]:
    """A ticket with notched sides and a torn-off stub."""
    body = ("M3 8.5V6.5A1.5 1.5 0 0 1 4.5 5H19.5A1.5 1.5 0 0 1 21 6.5V8.5a3.5 3.5 0 0 0 0 7V17.5a1.5 1.5 0 0 1-1.5 1.5H4.5"
            "A1.5 1.5 0 0 1 3 17.5V15.5a3.5 3.5 0 0 0 0-7Z")
    perforation = "M14.5 5V7M14.5 11V13M14.5 17V19"
    if filled:
        return {"ticket": solid(body, perforation)}
    return {"ticket": outline(body), "perforation": outline(perforation)}


@ICONS.register(name="travel.car")
def car(*, filled: bool = False) -> dict[str, Element]:
    """A car seen from the front."""
    body, lights = box(3, 11, 18, 6.5, 2), "M7 14.25h0M17 14.25h0"
    parts: dict[str, Element] = {
        "roof": outline("M5 11L6.6 6.2A1.75 1.75 0 0 1 8.26 5H15.74a1.75 1.75 0 0 1 1.66 1.2L19 11"),
        "wheels": outline("M5.5 17.5V20M18.5 17.5V20")}
    if filled:
        parts["body"] = solid(body, lights)
    else:
        parts["body"] = outline(body)
        parts["lights"] = outline(lights)
    return parts


@ICONS.register(name="travel.bus")
def bus(*, filled: bool = False) -> dict[str, Element]:
    """A bus seen from the front."""
    body, marks = box(4.5, 3, 15, 15, 2.5), "M4.5 10.5H19.5M8 14.5h0M16 14.5h0"
    parts: dict[str, Element] = {"wheels": outline("M7.5 18V20.5M16.5 18V20.5")}
    if filled:
        parts["body"] = solid(body, marks)
    else:
        parts["body"] = outline(body)
        parts["marks"] = outline(marks)
    return parts


@ICONS.register(name="travel.train")
def train(*, filled: bool = False) -> dict[str, Element]:
    """A train seen from the front, on its rails."""
    body, marks = box(5.5, 3, 13, 14, 3.5), "M5.5 10H18.5M9 13.5h0M15 13.5h0"
    parts: dict[str, Element] = {"rails": outline("M8.5 17L6 21M15.5 17L18 21")}
    if filled:
        parts["body"] = solid(body, marks)
    else:
        parts["body"] = outline(body)
        parts["marks"] = outline(marks)
    return parts


@ICONS.register(name="travel.plane")
def plane(*, filled: bool = False) -> dict[str, Element]:
    """An airplane seen from above, flying up."""
    return {"plane": shape("M12 2.5c1 0 1.75 1 1.75 2.5V9.5L21 14V16.25L13.75 14V18.25L16 20V21.5L12 20.5L8 21.5V20"
                           "L10.25 18.25V14L3 16.25V14L10.25 9.5V5C10.25 3.5 11 2.5 12 2.5Z", filled)}


@ICONS.register(name="travel.ship")
def ship(*, filled: bool = False) -> dict[str, Element]:
    """A ship with its cabin and funnel."""
    return {"hull": shape("M3 14.5H21L19 19.5a1.5 1.5 0 0 1-1.4 1H6.4a1.5 1.5 0 0 1-1.4-1Z", filled),
            "cabin": outline("M6.5 14.5V10H17.5V14.5M10 10V5.5H14V10")}


@ICONS.register(name="travel.bicycle")
def bicycle() -> dict[str, Element]:
    """A bicycle seen from the side."""
    return {"wheels": group(outline(circle(5.5, 16, 3.5)), outline(circle(18.5, 16, 3.5))),
            "frame": outline("M5.5 16L9 9H15.5L18.5 16M9 9L12 16H5.5M12 16L15.5 9M7.5 6H10.5M9 6V9M15.5 9L14.5 6H17")}


@ICONS.register(name="travel.walk")
def walk() -> dict[str, Element]:
    """A person walking."""
    return {"head": dots([(13.5, 4.5)], 2),
            "body": outline("M12.5 8.5L10.5 14L14 17L15 21M10.5 14L8 21M12.5 8.5L9 10.5L7.5 13.5M12.5 8.5L14.5 11.5L17.5 12.5")}


@ICONS.register(name="travel.anchor")
def anchor() -> dict[str, Element]:
    """An anchor."""
    return {"ring": outline(circle(12, 5, 2)), "anchor": outline("M12 7V21M8.5 10H15.5M5 13a7 7 0 0 0 14 0M3 13H7M17 13H21")}


@ICONS.register(name="travel.fuel")
def fuel(*, filled: bool = False) -> dict[str, Element]:
    """A fuel pump with its hose."""
    pump, gauge = "M4.5 20.5V5a1.5 1.5 0 0 1 1.5-1.5H12.5A1.5 1.5 0 0 1 14 5V20.5", "M7 7.5H11.5V11H7Z"
    parts: dict[str, Element] = {"ground": outline("M3 20.5H15.5"),
                                 "hose": outline("M14 10.5H16a1.5 1.5 0 0 1 1.5 1.5V16.5a1.5 1.5 0 0 0 3 0V8.5L18 6")}
    if filled:
        parts["pump"] = solid(pump + "Z", gauge)
    else:
        parts["pump"] = outline(pump)
        parts["gauge"] = outline(gauge)
    return parts
