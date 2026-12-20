"""
The interface icons: actions, controls, people and things found in apps.
"""

from __future__ import annotations

import math

from ...model.elements import Element, Rect
from ._constants import INK
from ._draw import dots, group, outline, shape
from ._geometry import Arc, circle, circle_points, number, polygon
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="ui.search")
def search() -> dict[str, Element]:
    """A magnifying glass."""
    return {"lens": outline(circle(10.5, 10.5, 6.5)), "handle": outline("M15.25 15.25L20.5 20.5")}


@ICONS.register(name="ui.menu")
def menu() -> dict[str, Element]:
    """Three stacked lines."""
    return {"lines": outline("M4 6.5H20M4 12H20M4 17.5H20")}


@ICONS.register(name="ui.close")
def close() -> dict[str, Element]:
    """A cross."""
    return {"cross": outline("M6 6L18 18M18 6L6 18")}


@ICONS.register(name="ui.check")
def check() -> dict[str, Element]:
    """A check mark."""
    return {"check": outline("M4.5 12.5L9.5 17.5L19.5 6.5")}


@ICONS.register(name="ui.plus")
def plus() -> dict[str, Element]:
    """A plus sign."""
    return {"plus": outline("M12 5V19M5 12H19")}


@ICONS.register(name="ui.minus")
def minus() -> dict[str, Element]:
    """A minus sign."""
    return {"minus": outline("M5 12H19")}


def _gear(teeth: int = 8, inner: float = 6.75, outer: float = 9.25) -> str:
    """A gear outline with *teeth* flat-topped teeth."""
    points = []
    pitch = math.tau / teeth
    for step in range(teeth):
        middle = step * pitch
        for angle, radius in ((middle - pitch * 0.3, inner), (middle - pitch * 0.17, outer),
                              (middle + pitch * 0.17, outer), (middle + pitch * 0.3, inner)):
            points.append((12 + radius * math.sin(angle), 12 - radius * math.cos(angle)))
    return polygon(points)


@ICONS.register(name="ui.settings")
def settings(*, filled: bool = False) -> dict[str, Element]:
    """A gear."""
    if filled:
        hole = circle(12, 12, 3.5)[0]
        return {"gear": shape(_gear() + f"M{number(15.5)} 12" + hole.command() + "Z", True, holes=True)}
    return {"gear": outline(_gear() + "Z"), "hub": outline(circle(12, 12, 2.75))}


@ICONS.register(name="ui.home")
def home(*, filled: bool = False) -> dict[str, Element]:
    """A house with a door."""
    if filled:
        return {"house": shape("M12 3.5L20.5 10.5V20H3.5V10.5ZM10 19V15.5a2 2 0 0 1 4 0V19Z", True, holes=True)}
    return {"roof": outline("M3 11L12 3.5L21 11"), "walls": outline("M5.5 9.5V20H18.5V9.5"),
            "door": outline("M10 20V15.5a2 2 0 0 1 4 0V20")}


@ICONS.register(name="ui.user")
def user(*, filled: bool = False) -> dict[str, Element]:
    """A person's head and shoulders."""
    return {"head": shape(circle(12, 8, 4), filled),
            "body": shape("M4.5 20.5C4.5 16.5 7.75 14 12 14S19.5 16.5 19.5 20.5Z" if filled
                          else "M4.5 20.5C4.5 16.5 7.75 14 12 14S19.5 16.5 19.5 20.5", filled)}


@ICONS.register(name="ui.bell")
def bell(*, filled: bool = False) -> dict[str, Element]:
    """A bell with its clapper."""
    return {"bell": shape("M6 16.5V11a6 6 0 0 1 12 0V16.5L19.5 18H4.5Z", filled),
            "clapper": outline("M10 21a2 2 0 0 0 4 0")}


def _heart() -> str:
    """Two round lobes meeting in a point at the bottom."""
    left, right, radius, tip = (8.0, 9.0), (16.0, 9.0), 4.5, (12.0, 19.5)
    meet = left[1] - math.sqrt(radius**2 - (12 - left[0]) ** 2)
    lean = math.atan2(tip[1] - left[1], tip[0] - left[0]) + math.acos(radius / math.dist(left, tip))
    lx, ly = left[0] + radius * math.cos(lean), left[1] + radius * math.sin(lean)
    lobe = Arc(*left, radius, lean, math.atan2(meet - left[1], 12 - left[0]) + math.tau)
    other = Arc(*right, radius, math.atan2(meet - right[1], 12 - right[0]), math.pi - lean)
    return f"M{number(tip[0])} {number(tip[1])}L{number(lx)} {number(ly)}" + lobe.command() + other.command() + "Z"


@ICONS.register(name="ui.heart")
def heart(*, filled: bool = False) -> dict[str, Element]:
    """A heart."""
    return {"heart": shape(_heart(), filled)}


@ICONS.register(name="ui.star")
def star(*, filled: bool = False) -> dict[str, Element]:
    """A five-pointed star."""
    outer = circle_points(12, 12.75, 9.5, 5)
    inner = circle_points(12, 12.75, 4.25, 5, turn=math.pi / 5)
    return {"star": shape(polygon([point for pair in zip(outer, inner, strict=True) for point in pair]), filled)}


@ICONS.register(name="ui.share")
def share(*, filled: bool = False) -> dict[str, Element]:
    """Three nodes joined by two links."""
    nodes = [(17.5, 5.5), (6.5, 12), (17.5, 18.5)]
    radius = 2.5
    links = []
    for (ax, ay), (bx, by) in ((nodes[1], nodes[0]), (nodes[1], nodes[2])):
        length = math.dist((ax, ay), (bx, by))
        ux, uy = (bx - ax) / length, (by - ay) / length
        links.append(f"M{number(ax + ux * radius)} {number(ay + uy * radius)}"
                     f"L{number(bx - ux * radius)} {number(by - uy * radius)}")
    return {"links": outline("".join(links)),
            "nodes": group(*(shape(circle(x, y, radius), filled) for x, y in nodes))}


def _tray() -> Element:
    return outline("M4 15V18a2 2 0 0 0 2 2H18a2 2 0 0 0 2-2V15")


@ICONS.register(name="ui.download")
def download() -> dict[str, Element]:
    """An arrow down into a tray."""
    return {"arrow": outline("M12 3.5V14.5M7.5 10L12 14.5L16.5 10"), "tray": _tray()}


@ICONS.register(name="ui.upload")
def upload() -> dict[str, Element]:
    """An arrow up out of a tray."""
    return {"arrow": outline("M12 14.5V3.5M7.5 8L12 3.5L16.5 8"), "tray": _tray()}


@ICONS.register(name="ui.play")
def play(*, filled: bool = False) -> dict[str, Element]:
    """A triangle pointing right."""
    return {"play": shape("M7.5 4.5L19 12L7.5 19.5Z", filled)}


@ICONS.register(name="ui.pause")
def pause(*, filled: bool = False) -> dict[str, Element]:
    """Two upright bars."""
    bars = [Rect(6, 5, 4, 14, rx=1, stroke=INK), Rect(14, 5, 4, 14, rx=1, stroke=INK)]
    if filled:
        for bar in bars:
            bar.fill = INK
    return {"bars": group(*bars)}


@ICONS.register(name="ui.stop")
def stop(*, filled: bool = False) -> dict[str, Element]:
    """A rounded square."""
    square = Rect(5.5, 5.5, 13, 13, rx=2, stroke=INK)
    if filled:
        square.fill = INK
    return {"stop": square}


def _badge(ring: str, mark: str, holes: str, filled: bool) -> dict[str, Element]:
    """A closed outline with a mark inside, the mark cut out of it when *filled*."""
    if filled:
        return {"badge": shape(ring + holes, True, holes=True)}
    return {"badge": outline(ring), "mark": outline(mark)}


@ICONS.register(name="ui.info")
def info(*, filled: bool = False) -> dict[str, Element]:
    """The letter i in a circle."""
    ring = "M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0Z"
    return _badge(ring, "M12 11V16.5M12 7.5h0", "M10 11a2 2 0 0 1 4 0V16.5a2 2 0 0 1-4 0ZM14 7.5a2 2 0 1 1-4 0a2 2 0 1 1 4 0Z",
                  filled)


@ICONS.register(name="ui.warning")
def warning(*, filled: bool = False) -> dict[str, Element]:
    """An exclamation mark in a triangle."""
    ring = "M10.27 4.5a2 2 0 0 1 3.46 0L20.66 16.5a2 2 0 0 1-1.73 3H5.07a2 2 0 0 1-1.73-3Z"
    return _badge(ring, "M12 9.5V13M12 16.5h0", "M10 9.5a2 2 0 0 1 4 0V13a2 2 0 0 1-4 0ZM14 16.5a2 2 0 1 1-4 0a2 2 0 1 1 4 0Z",
                  filled)


@ICONS.register(name="ui.calendar")
def calendar() -> dict[str, Element]:
    """A page of a calendar with its rings."""
    return {"page": outline("M6 5.5H18a2.5 2.5 0 0 1 2.5 2.5V18a2.5 2.5 0 0 1-2.5 2.5H6A2.5 2.5 0 0 1 3.5 18V8A2.5 2.5 0 0 1 6 5.5ZM3.5 10.5H20.5"),
            "rings": outline("M8 3.5V7.5M16 3.5V7.5")}


@ICONS.register(name="ui.clock")
def clock() -> dict[str, Element]:
    """A clock face with its hands."""
    return {"face": outline(circle(12, 12, 9)), "hands": outline("M12 7V12L15.5 14")}


@ICONS.register(name="ui.lock")
def lock(*, filled: bool = False) -> dict[str, Element]:
    """A closed padlock."""
    body = "M7 10.5H17a2.5 2.5 0 0 1 2.5 2.5V18a2.5 2.5 0 0 1-2.5 2.5H7A2.5 2.5 0 0 1 4.5 18V13A2.5 2.5 0 0 1 7 10.5Z"
    parts: dict[str, Element] = {"shackle": outline("M7.5 10.5V7.5a4.5 4.5 0 0 1 9 0V10.5")}
    if filled:
        parts["body"] = shape(body + "M10 14.5a2 2 0 0 1 4 0V16.5a2 2 0 0 1-4 0Z", True, holes=True)
    else:
        parts["body"] = outline(body)
        parts["keyhole"] = outline("M12 14.5V16.5")
    return parts


@ICONS.register(name="ui.mail")
def mail() -> dict[str, Element]:
    """A closed envelope."""
    return {"envelope": outline("M5.5 5.5H18.5a2.5 2.5 0 0 1 2.5 2.5V16a2.5 2.5 0 0 1-2.5 2.5H5.5A2.5 2.5 0 0 1 3 16V8A2.5 2.5 0 0 1 5.5 5.5Z"),
            "flap": outline("M3.5 7.5L12 13.5L20.5 7.5")}


def _pin(cx: float, cy: float, radius: float, tip: float) -> str:
    """A map pin: a circle around ``(cx, cy)`` drawn down to a point *tip* below its center."""
    half = math.asin(radius / tip)
    left, right = math.pi / 2 + (math.pi / 2 - half), math.pi / 2 - (math.pi / 2 - half)
    lx, ly = cx + radius * math.cos(left), cy + radius * math.sin(left)
    return (f"M{number(cx)} {number(cy + tip)}L{number(lx)} {number(ly)}"
            + Arc(cx, cy, radius, left, right + math.tau).command() + "Z")


@ICONS.register(name="ui.location")
def location(*, filled: bool = False) -> dict[str, Element]:
    """A map pin."""
    pin = _pin(12, 9.75, 6.75, 11.75)
    if filled:
        return {"pin": shape(pin + "M15.25 9.75a3.25 3.25 0 1 1-6.5 0a3.25 3.25 0 1 1 6.5 0Z", True, holes=True)}
    return {"pin": outline(pin), "dot": outline(circle(12, 9.75, 2.5))}


@ICONS.register(name="ui.edit")
def edit() -> dict[str, Element]:
    """A pencil."""
    return {"pencil": outline("M4 20L5 15.75L15.5 5.25a2.12 2.12 0 0 1 3 3L8 18.75ZM13.5 7.25L16.5 10.25")}


@ICONS.register(name="ui.trash")
def trash() -> dict[str, Element]:
    """A bin with its lid."""
    return {"lid": outline("M3.5 6.5H20.5M9 6.5V4.5a1 1 0 0 1 1-1H14a1 1 0 0 1 1 1V6.5"),
            "can": outline("M5.5 6.5L6.5 19a1.75 1.75 0 0 0 1.75 1.5H15.75a1.75 1.75 0 0 0 1.75-1.5L18.5 6.5M10 10.5V16.5M14 10.5V16.5")}


@ICONS.register(name="ui.eye")
def eye(*, filled: bool = False) -> dict[str, Element]:
    """An open eye."""
    return {"lids": outline("M2.5 12C4.75 7.75 8 5.5 12 5.5S19.25 7.75 21.5 12C19.25 16.25 16 18.5 12 18.5S4.75 16.25 2.5 12Z"),
            "pupil": shape(circle(12, 12, 3), filled)}


@ICONS.register(name="ui.more")
def more() -> dict[str, Element]:
    """Three dots in a row."""
    return {"dots": dots([(5.5, 12), (12, 12), (18.5, 12)], 2)}



@ICONS.register(name="ui.signal")
def signal() -> dict[str, Element]:
    """Four bars rising left to right, the strength of a cellular signal."""
    return {"bars": outline("".join(f"M{number(4.5 + 5 * step)} 19.5V{number(16 - 3.5 * step)}" for step in range(4)))}


@ICONS.register(name="ui.wifi")
def wifi() -> dict[str, Element]:
    """Three arcs fanning up from a dot, a wireless network."""
    arcs = []
    for radius in (4.5, 9.0, 13.5):
        reach = radius * math.sqrt(0.5)
        arcs.append(f"M{number(12 - reach)} {number(19.5 - reach)}"
                    f"A{number(radius)} {number(radius)} 0 0 1 {number(12 + reach)} {number(19.5 - reach)}")
    return {"arcs": outline("".join(arcs)), "dot": dots([(12, 19.5)], 1.5)}


@ICONS.register(name="ui.battery")
def battery(*, filled: bool = False) -> dict[str, Element]:
    """A battery lying on its side; the solid variant shows its charge."""
    parts: dict[str, Element] = {
        "body": outline("M5 7H17a2.5 2.5 0 0 1 2.5 2.5V14.5a2.5 2.5 0 0 1-2.5 2.5H5a2.5 2.5 0 0 1-2.5-2.5V9.5A2.5 2.5 0 0 1 5 7Z"),
        "terminal": outline("M22 10.5V13.5")}
    if filled:
        parts["charge"] = Rect(5.5, 10, 11, 4, rx=0.75, fill=INK, stroke="none")
    return parts
