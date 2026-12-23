"""
The health icons: the heartbeat, first aid and medicine.
"""

from __future__ import annotations

import math

from ...model.elements import Element
from ._draw import outline, solid
from ._geometry import box, number, path_data, transformed
from ._registry import ICONS
from ._ui import _heart

__all__: list[str] = []


@ICONS.register(name="health.pulse")
def pulse() -> dict[str, Element]:
    """A heartbeat trace."""
    return {"trace": outline("M2.5 12H6.5L9 5L15 19L17.5 12H21.5")}


@ICONS.register(name="health.heart_pulse")
def heart_pulse(*, filled: bool = False) -> dict[str, Element]:
    """A heart with a heartbeat trace across it."""
    trace = "M7 12H9.25L10.75 9.5L13.25 14.5L14.75 12H17"
    if filled:
        return {"heart": solid(_heart(), trace)}
    return {"heart": outline(_heart()), "trace": outline(trace)}


@ICONS.register(name="health.first_aid")
def first_aid(*, filled: bool = False) -> dict[str, Element]:
    """A first aid kit with a cross on it."""
    case, cross = box(3, 6.5, 18, 14, 2.5), "M12 10.5V16.5M9 13.5H15"
    parts: dict[str, Element] = {"handle": outline("M9 6.5V4.5a1 1 0 0 1 1-1H14a1 1 0 0 1 1 1V6.5")}
    if filled:
        parts["case"] = solid(case, cross)
    else:
        parts["case"] = outline(case)
        parts["cross"] = outline(cross)
    return parts


@ICONS.register(name="health.hospital")
def hospital(*, filled: bool = False) -> dict[str, Element]:
    """A hospital: a building with a cross and a door."""
    walls, marks = "M4.5 20.5V5a1.5 1.5 0 0 1 1.5-1.5H18A1.5 1.5 0 0 1 19.5 5V20.5", "M12 7V12M9.5 9.5H14.5M10 20.5V16.5H14V20.5"
    if filled:
        return {"building": solid(walls + "Z", marks), "ground": outline("M3 20.5H21")}
    return {"building": outline(walls), "ground": outline("M3 20.5H21"), "marks": outline(marks)}


def _capsule(ax: float, ay: float, bx: float, by: float, radius: float) -> str:
    """A capsule round both ends, from ``(ax, ay)`` to ``(bx, by)``."""
    length = math.dist((ax, ay), (bx, by))
    nx, ny = -(by - ay) / length * radius, (bx - ax) / length * radius
    return (f"M{number(ax + nx)} {number(ay + ny)}L{number(bx + nx)} {number(by + ny)}"
            f"A{number(radius)} {number(radius)} 0 0 0 {number(bx - nx)} {number(by - ny)}"
            f"L{number(ax - nx)} {number(ay - ny)}A{number(radius)} {number(radius)} 0 0 0 {number(ax + nx)} {number(ay + ny)}Z")


@ICONS.register(name="health.pill")
def pill(*, filled: bool = False) -> dict[str, Element]:
    """A capsule pill lying on a slant, its halves divided."""
    body, seam = _capsule(7.25, 16.75, 16.75, 7.25, 4.25), "M9 9L15 15"
    if filled:
        return {"pill": solid(body, seam)}
    return {"pill": outline(body), "seam": outline(seam)}


@ICONS.register(name="health.bandage")
def bandage(*, filled: bool = False) -> dict[str, Element]:
    """An adhesive bandage lying on a slant, with its pad."""
    strip = transformed(path_data(box(2, 8, 20, 8, 4), closed=True), "rotate(-45 12 12)")
    pad = transformed(path_data(box(8.5, 8, 7, 8, 0), closed=True), "rotate(-45 12 12)")
    if filled:
        return {"bandage": solid(strip, pad)}
    return {"bandage": outline(strip), "pad": outline(pad)}


@ICONS.register(name="health.syringe")
def syringe() -> dict[str, Element]:
    """A syringe on a slant, its needle down to the left."""
    barrel = path_data(box(8, 9, 10, 6, 1), closed=True)
    rest = "M18 12H20.5M20.5 9.5V14.5M8 12H3.5M11 9V11M14 9V11"
    return {"barrel": outline(transformed(barrel, "rotate(-45 12 12)")),
            "plunger": outline(transformed(rest, "rotate(-45 12 12)"))}

