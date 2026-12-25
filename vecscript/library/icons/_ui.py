"""
The interface icons: actions, controls, states and the marks found on buttons in apps.
"""

from __future__ import annotations

import math

from ...model.elements import Element, Rect
from ._constants import INK
from ._draw import dots, group, outline, shape, slashed, solid
from ._geometry import Arc, Cubic, Segment, Straight, box, circle, circle_points, number, path_data, polygon
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="ui.search")
def search() -> dict[str, Element]:
    """A magnifying glass."""
    return {"lens": outline(circle(10.5, 10.5, 6.5)), "handle": outline("M15.25 15.25L20.5 20.5")}


@ICONS.register(name="ui.zoom_in")
def zoom_in() -> dict[str, Element]:
    """A magnifying glass with a plus sign in its lens."""
    return {**search(), "sign": outline("M10.5 8V13M8 10.5H13")}


@ICONS.register(name="ui.zoom_out")
def zoom_out() -> dict[str, Element]:
    """A magnifying glass with a minus sign in its lens."""
    return {**search(), "sign": outline("M8 10.5H13")}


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


@ICONS.register(name="ui.sliders")
def sliders(*, filled: bool = False) -> dict[str, Element]:
    """Three lines with a knob on each, set at different places."""
    knobs = [(14, 6), (8.5, 12), (15.5, 18)]
    rails = "".join(f"M4 {number(y)}H{number(x - 2.5)}M{number(x + 2.5)} {number(y)}H20" for x, y in knobs)
    return {"rails": outline(rails), "knobs": group(*(shape(circle(x, y, 2.5), filled) for x, y in knobs))}


@ICONS.register(name="ui.home")
def home(*, filled: bool = False) -> dict[str, Element]:
    """A house with a door."""
    if filled:
        return {"house": shape("M12 3.5L20.5 10.5V20H3.5V10.5ZM10 19V15.5a2 2 0 0 1 4 0V19Z", True, holes=True)}
    return {"roof": outline("M3 11L12 3.5L21 11"), "walls": outline("M5.5 9.5V20H18.5V9.5"),
            "door": outline("M10 20V15.5a2 2 0 0 1 4 0V20")}


BELL: list[Segment] = [Straight(6, 15.5, 6, 10), Arc(12, 10, 6, math.pi, math.tau), Straight(18, 10, 18, 15.5),
                       Straight(18, 15.5, 19.5, 17), Straight(19.5, 17, 4.5, 17), Straight(4.5, 17, 6, 15.5)]
"""The bell's outline."""
CLAPPER = Arc(12, 20, 2, math.pi, 0)


@ICONS.register(name="ui.bell")
def bell(*, filled: bool = False) -> dict[str, Element]:
    """A bell with its clapper."""
    return {"bell": shape(BELL, filled), "clapper": outline([CLAPPER])}


@ICONS.register(name="ui.bell_off")
def bell_off() -> dict[str, Element]:
    """A bell struck through: notifications silenced."""
    return slashed("bell", BELL, [CLAPPER])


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


def _badge(ring: str, mark: str, holes: str, filled: bool) -> dict[str, Element]:
    """A closed outline with a mark inside, the mark cut out of it when *filled*."""
    if filled:
        return {"badge": shape(ring + holes, True, holes=True)}
    return {"badge": outline(ring), "mark": outline(mark)}


RING = "M21 12a9 9 0 1 1-18 0a9 9 0 1 1 18 0Z"
"""The circle around the round badges."""


def _round_badge(mark: str, filled: bool) -> dict[str, Element]:
    """A circle with the lines *mark* inside, carved out of the solid circle when *filled*."""
    if filled:
        return {"badge": solid(RING, mark)}
    return {"badge": outline(RING), "mark": outline(mark)}


@ICONS.register(name="ui.info")
def info(*, filled: bool = False) -> dict[str, Element]:
    """The letter i in a circle."""
    return _badge(RING, "M12 11V16.5M12 7.5h0", "M10 11a2 2 0 0 1 4 0V16.5a2 2 0 0 1-4 0ZM14 7.5a2 2 0 1 1-4 0a2 2 0 1 1 4 0Z",
                  filled)


@ICONS.register(name="ui.help")
def question(*, filled: bool = False) -> dict[str, Element]:
    """A question mark in a circle."""
    return _round_badge("M9.25 9.5a2.75 2.75 0 1 1 3.85 2.52c-.65.29-1.1.9-1.1 1.6V14M12 17h0", filled)


@ICONS.register(name="ui.error")
def error(*, filled: bool = False) -> dict[str, Element]:
    """A cross in a circle."""
    return _round_badge("M9 9L15 15M15 9L9 15", filled)


@ICONS.register(name="ui.success")
def success(*, filled: bool = False) -> dict[str, Element]:
    """A check mark in a circle."""
    return _round_badge("M8 12.5L10.75 15.25L16 9.5", filled)


@ICONS.register(name="ui.warning")
def warning(*, filled: bool = False) -> dict[str, Element]:
    """An exclamation mark in a triangle."""
    ring = "M10.27 4.5a2 2 0 0 1 3.46 0L20.66 16.5a2 2 0 0 1-1.73 3H5.07a2 2 0 0 1-1.73-3Z"
    return _badge(ring, "M12 9.5V13M12 16.5h0", "M10 9.5a2 2 0 0 1 4 0V13a2 2 0 0 1-4 0ZM14 16.5a2 2 0 1 1-4 0a2 2 0 1 1 4 0Z",
                  filled)


PADLOCK = "M7 10.5H17a2.5 2.5 0 0 1 2.5 2.5V18a2.5 2.5 0 0 1-2.5 2.5H7A2.5 2.5 0 0 1 4.5 18V13A2.5 2.5 0 0 1 7 10.5Z"
"""The padlock's body."""


def _padlock(shackle: str, filled: bool) -> dict[str, Element]:
    parts: dict[str, Element] = {"shackle": outline(shackle)}
    if filled:
        parts["body"] = shape(PADLOCK + "M10 14.5a2 2 0 0 1 4 0V16.5a2 2 0 0 1-4 0Z", True, holes=True)
    else:
        parts["body"] = outline(PADLOCK)
        parts["keyhole"] = outline("M12 14.5V16.5")
    return parts


@ICONS.register(name="ui.lock")
def lock(*, filled: bool = False) -> dict[str, Element]:
    """A closed padlock."""
    return _padlock("M7.5 10.5V7.5a4.5 4.5 0 0 1 9 0V10.5", filled)


@ICONS.register(name="ui.unlock")
def unlock(*, filled: bool = False) -> dict[str, Element]:
    """An open padlock, its shackle swung up on one side."""
    return _padlock(path_data([Straight(7.5, 10.5, 7.5, 7.5), Arc(12, 7.5, 4.5, math.pi, math.tau - math.radians(25))]), filled)


@ICONS.register(name="ui.key")
def key() -> dict[str, Element]:
    """A key: a round bow and a shaft with two teeth."""
    reach = 4 * math.sqrt(0.5)
    return {"bow": outline(circle(7.5, 16.5, 4)),
            "shaft": outline(f"M{number(7.5 + reach)} {number(16.5 - reach)}L20.5 3.5M15.5 8.5L18 11M18.5 5.5L20.5 7.5")}


@ICONS.register(name="ui.shield")
def shield(*, filled: bool = False) -> dict[str, Element]:
    """A shield."""
    return {"shield": shape("M12 3L19.5 5.75V11.5C19.5 16 16.5 19.25 12 21C7.5 19.25 4.5 16 4.5 11.5V5.75Z", filled)}


@ICONS.register(name="ui.edit")
def edit() -> dict[str, Element]:
    """A pencil."""
    return {"pencil": outline("M4 20L5 15.75L15.5 5.25a2.12 2.12 0 0 1 3 3L8 18.75ZM13.5 7.25L16.5 10.25")}


@ICONS.register(name="ui.copy")
def copy(*, filled: bool = False) -> dict[str, Element]:
    """Two overlapping pages, the copy in front."""
    return {"original": outline("M15.5 8.5V5.5a2 2 0 0 0-2-2H5.5a2 2 0 0 0-2 2V13.5a2 2 0 0 0 2 2H8.5"),
            "copy": shape(box(8.5, 8.5, 12, 12, 2), filled)}


@ICONS.register(name="ui.cut")
def cut() -> dict[str, Element]:
    """Scissors: two crossed blades and their round handles."""
    blades = []
    for (cx, cy), (tx, ty) in (((6.5, 17.5), (16.5, 3.5)), ((17.5, 17.5), (7.5, 3.5))):
        length = math.dist((cx, cy), (tx, ty))
        blades.append(f"M{number(cx + 2.75 * (tx - cx) / length)} {number(cy + 2.75 * (ty - cy) / length)}"
                      f"L{number(tx)} {number(ty)}")
    return {"blades": outline("".join(blades)),
            "handles": group(outline(circle(6.5, 17.5, 2.75)), outline(circle(17.5, 17.5, 2.75)))}


@ICONS.register(name="ui.crop")
def crop() -> dict[str, Element]:
    """Two corner marks crossing: the crop tool."""
    return {"marks": outline("M6.5 2.5V16a1.5 1.5 0 0 0 1.5 1.5H21.5M2.5 6.5H16a1.5 1.5 0 0 1 1.5 1.5V21.5")}


@ICONS.register(name="ui.save")
def save(*, filled: bool = False) -> dict[str, Element]:
    """A diskette with its shutter and label."""
    body = "M5.5 3.5H16L20.5 8V18.5a2 2 0 0 1-2 2H5.5a2 2 0 0 1-2-2V5.5a2 2 0 0 1 2-2Z"
    marks = "M7.5 3.5V7.5H14.5V3.5M7.5 20.5V14.5H16.5V20.5"
    if filled:
        return {"disk": solid(body, marks)}
    return {"disk": outline(body), "marks": outline(marks)}


@ICONS.register(name="ui.trash")
def trash() -> dict[str, Element]:
    """A bin with its lid."""
    return {"lid": outline("M3.5 6.5H20.5M9 6.5V4.5a1 1 0 0 1 1-1H14a1 1 0 0 1 1 1V6.5"),
            "can": outline("M5.5 6.5L6.5 19a1.75 1.75 0 0 0 1.75 1.5H15.75a1.75 1.75 0 0 0 1.75-1.5L18.5 6.5M10 10.5V16.5M14 10.5V16.5")}


LIDS: list[Segment] = [Cubic(2.5, 12, 4.75, 7.75, 8, 5.5, 12, 5.5), Cubic(12, 5.5, 16, 5.5, 19.25, 7.75, 21.5, 12),
                       Cubic(21.5, 12, 19.25, 16.25, 16, 18.5, 12, 18.5), Cubic(12, 18.5, 8, 18.5, 4.75, 16.25, 2.5, 12)]
"""The outline of the open eye."""


@ICONS.register(name="ui.eye")
def eye(*, filled: bool = False) -> dict[str, Element]:
    """An open eye."""
    return {"lids": outline("M2.5 12C4.75 7.75 8 5.5 12 5.5S19.25 7.75 21.5 12C19.25 16.25 16 18.5 12 18.5S4.75 16.25 2.5 12Z"),
            "pupil": shape(circle(12, 12, 3), filled)}


@ICONS.register(name="ui.eye_off")
def eye_off() -> dict[str, Element]:
    """An eye struck through: hidden."""
    return slashed("eye", LIDS, circle(12, 12, 3))


@ICONS.register(name="ui.filter")
def funnel(*, filled: bool = False) -> dict[str, Element]:
    """A funnel."""
    return {"funnel": shape("M4.5 4.5H19.5a.75.75 0 0 1 .55 1.25L14 12.5V18.5L10 20.5V12.5L3.95 5.75A.75.75 0 0 1 4.5 4.5Z", filled)}


@ICONS.register(name="ui.sort")
def sort() -> dict[str, Element]:
    """An arrow down beside an arrow up."""
    return {"down": outline("M7.5 4V20M4 16.5L7.5 20L11 16.5"), "up": outline("M16.5 20V4M13 7.5L16.5 4L20 7.5")}


@ICONS.register(name="ui.link")
def link() -> dict[str, Element]:
    """Two links of a chain hooked together."""
    return {"links": outline("M10 14a4.24 4.24 0 0 0 6 0l3-3a4.24 4.24 0 0 0-6-6l-1.25 1.25"
                             "M14 10a4.24 4.24 0 0 0-6 0l-3 3a4.24 4.24 0 0 0 6 6l1.25-1.25")}


@ICONS.register(name="ui.bookmark")
def bookmark(*, filled: bool = False) -> dict[str, Element]:
    """A ribbon bookmark with a notched end."""
    return {"bookmark": shape("M8 3.5H16a1.5 1.5 0 0 1 1.5 1.5V20.5L12 16.5L6.5 20.5V5A1.5 1.5 0 0 1 8 3.5Z", filled)}


@ICONS.register(name="ui.flag")
def flag(*, filled: bool = False) -> dict[str, Element]:
    """A flag waving from a pole."""
    return {"pole": outline("M5 21V4.5"),
            "flag": shape("M5 4.5c3-2 6 1 9 0s4.5-1.5 5.5-.5V14c-1-1-2.5-.5-5.5.5s-6-2-9 0Z", filled)}


@ICONS.register(name="ui.tag")
def tag(*, filled: bool = False) -> dict[str, Element]:
    """A label tag with a hole at its pointed end."""
    body = "M3.5 11.5V5a1.5 1.5 0 0 1 1.5-1.5H11.5L20.5 12.5a1.5 1.5 0 0 1 0 2.12L14.62 20.5a1.5 1.5 0 0 1-2.12 0Z"
    if filled:
        return {"tag": shape(body + "M10 8a2 2 0 1 1-4 0a2 2 0 1 1 4 0Z", True, holes=True)}
    return {"tag": outline(body), "hole": dots([(8, 8)], 1.5)}


@ICONS.register(name="ui.pin")
def pin(*, filled: bool = False) -> dict[str, Element]:
    """A push pin."""
    return {"head": outline("M8.5 3.5H15.5"), "body": shape("M10 3.5V9.5L6.5 14H17.5L14 9.5V3.5", filled),
            "needle": outline("M12 14V20.5")}


@ICONS.register(name="ui.eye_dropper")
def eye_dropper() -> dict[str, Element]:
    """A dropper picking up a color."""
    return {"bulb": outline("M14 6.5L16 4.5a2.12 2.12 0 0 1 3 0l.5 .5a2.12 2.12 0 0 1 0 3L17.5 10"),
            "tube": outline("M12.5 8.5L15.5 11.5M14 10L6.5 17.5L5 20.5L3.5 19L6.5 17.5")}


@ICONS.register(name="ui.more")
def more() -> dict[str, Element]:
    """Three dots in a row."""
    return {"dots": dots([(5.5, 12), (12, 12), (18.5, 12)], 2)}


@ICONS.register(name="ui.more_vertical")
def more_vertical() -> dict[str, Element]:
    """Three dots in a column."""
    return {"dots": dots([(12, 5.5), (12, 12), (12, 18.5)], 2)}


@ICONS.register(name="ui.grip")
def grip() -> dict[str, Element]:
    """Six dots in two columns: a handle to drag by."""
    return {"dots": dots([(x, y) for y in (6, 12, 18) for x in (9, 15)], 1.75)}


@ICONS.register(name="ui.power")
def power() -> dict[str, Element]:
    """The power symbol: a broken circle with a line through its gap."""
    return {"ring": outline([Arc(12, 13, 8, math.radians(-55), math.radians(235))]), "line": outline("M12 3V11.5")}


@ICONS.register(name="ui.log_in")
def log_in() -> dict[str, Element]:
    """An arrow going into a doorway on the right."""
    return {"door": outline("M14 3.5H18a2.5 2.5 0 0 1 2.5 2.5V18a2.5 2.5 0 0 1-2.5 2.5H14"),
            "arrow": outline("M3.5 12H14.5M10.5 8L14.5 12L10.5 16")}


@ICONS.register(name="ui.log_out")
def log_out() -> dict[str, Element]:
    """An arrow leaving a doorway on the left."""
    return {"door": outline("M10 3.5H6A2.5 2.5 0 0 0 3.5 6V18A2.5 2.5 0 0 0 6 20.5H10"),
            "arrow": outline("M9.5 12H20.5M16.5 8L20.5 12L16.5 16")}


@ICONS.register(name="ui.contrast")
def contrast() -> dict[str, Element]:
    """A circle, its right half solid: contrast, or following the system's light or dark setting."""
    return {"ring": outline(circle(12, 12, 9)), "half": shape("M12 3a9 9 0 0 1 0 18Z", True)}


@ICONS.register(name="ui.toggle")
def toggle(*, filled: bool = False) -> dict[str, Element]:
    """A switch turned on: a pill with its knob at the right."""
    track = box(2.5, 6.5, 19, 11, 5.5)
    if filled:
        return {"switch": shape(path_data(track, closed=True) + "M19.5 12a3.5 3.5 0 1 1-7 0a3.5 3.5 0 1 1 7 0Z", True, holes=True)}
    return {"track": outline(track), "knob": outline(circle(16, 12, 2.5))}


@ICONS.register(name="ui.checkbox")
def checkbox(*, filled: bool = False) -> dict[str, Element]:
    """A ticked box."""
    square, mark = box(3.5, 3.5, 17, 17, 3), "M8 12.25L10.75 15L16 9.25"
    if filled:
        return {"box": solid(square, mark)}
    return {"box": outline(square), "check": outline(mark)}


@ICONS.register(name="ui.loader")
def loader() -> dict[str, Element]:
    """Eight short strokes in a ring: something is loading."""
    commands = []
    for step in range(8):
        angle = math.tau * step / 8
        ux, uy = math.sin(angle), -math.cos(angle)
        commands.append(f"M{number(12 + 4.5 * ux)} {number(12 + 4.5 * uy)}L{number(12 + 8.5 * ux)} {number(12 + 8.5 * uy)}")
    return {"strokes": outline("".join(commands))}


@ICONS.register(name="ui.blocks")
def blocks(*, filled: bool = False) -> dict[str, Element]:
    """Four squares, one of them lifted off the others: add-ons."""
    squares = [Rect(3.5, 3.5, 7, 7, rx=1.5), Rect(3.5, 13.5, 7, 7, rx=1.5), Rect(13.5, 13.5, 7, 7, rx=1.5),
               Rect(13.5, 3.5, 7, 7, rx=1.5).rotate(15)]
    if filled:
        for square in squares:
            square.fill = INK
    return {f"block_{index}": square for index, square in enumerate(squares, 1)}
