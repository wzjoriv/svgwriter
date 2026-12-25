"""
The device icons: computers, phones and their parts, and the signals and power they run on.
"""

from __future__ import annotations

import math

from ...model.elements import Element, Rect
from ._constants import INK
from ._draw import dots, outline, shape, slashed, solid
from ._geometry import Arc, Segment, box, number, path_data
from ._registry import ICONS

__all__: list[str] = []


@ICONS.register(name="devices.laptop")
def laptop(*, filled: bool = False) -> dict[str, Element]:
    """An open laptop: its screen above a wide base."""
    return {"screen": shape(box(4.5, 4.5, 15, 11, 2), filled), "base": outline("M2.5 19.5H21.5")}


@ICONS.register(name="devices.monitor")
def monitor(*, filled: bool = False) -> dict[str, Element]:
    """A desktop screen on a stand."""
    return {"screen": shape(box(2.5, 3.5, 19, 13, 2), filled), "stand": outline("M12 16.5V20.5M8 20.5H16")}


@ICONS.register(name="devices.tv")
def tv(*, filled: bool = False) -> dict[str, Element]:
    """A television with its antenna."""
    return {"screen": shape(box(2.5, 7, 19, 13, 2.5), filled), "antenna": outline("M8 3L12 7L16 3")}


def _handheld(frame: list[Segment], button: str, filled: bool) -> dict[str, Element]:
    """A device of outline *frame* with a *button* line, carved out of it when *filled*."""
    if filled:
        return {"body": solid(frame, button)}
    return {"body": outline(frame), "button": outline(button)}


@ICONS.register(name="devices.smartphone")
def smartphone(*, filled: bool = False) -> dict[str, Element]:
    """A phone held upright."""
    return _handheld(box(6, 2.5, 12, 19, 2.5), "M11 18H13", filled)


@ICONS.register(name="devices.tablet")
def tablet(*, filled: bool = False) -> dict[str, Element]:
    """A tablet lying on its side."""
    return _handheld(box(2.5, 4.5, 19, 15, 2.5), "M18.25 11V13", filled)


@ICONS.register(name="devices.watch")
def watch(*, filled: bool = False) -> dict[str, Element]:
    """A wristwatch with its strap."""
    face, hands = box(6, 6, 12, 12, 3), "M12 9.5V12L13.75 13.25"
    parts: dict[str, Element] = {"strap": outline("M8.5 6L9.25 3H14.75L15.5 6M8.5 18L9.25 21H14.75L15.5 18")}
    if filled:
        parts["face"] = solid(face, hands)
    else:
        parts["face"] = outline(face)
        parts["hands"] = outline(hands)
    return parts


@ICONS.register(name="devices.speaker")
def speaker(*, filled: bool = False) -> dict[str, Element]:
    """A loudspeaker box with a large cone and a small one."""
    cabinet, cones = box(5, 2.5, 14, 19, 2.5), "M15.5 14.5a3.5 3.5 0 1 1-7 0a3.5 3.5 0 1 1 7 0ZM12 7h0"
    if filled:
        return {"cabinet": solid(cabinet, cones)}
    return {"cabinet": outline(cabinet), "cones": outline(cones)}


@ICONS.register(name="devices.printer")
def printer(*, filled: bool = False) -> dict[str, Element]:
    """A printer with a sheet in it and one coming out."""
    return {"paper": outline("M7 9V4.5a1 1 0 0 1 1-1H16a1 1 0 0 1 1 1V9"),
            "body": shape("M7 17H5a2 2 0 0 1-2-2V11a2 2 0 0 1 2-2H19a2 2 0 0 1 2 2V15a2 2 0 0 1-2 2H17", filled),
            "sheet": outline("M7 13.5H17V19.5a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1Z")}


@ICONS.register(name="devices.keyboard")
def keyboard() -> dict[str, Element]:
    """A keyboard: two rows of keys and a space bar."""
    keys = "".join(f"M{number(x)} {number(y)}h0" for y in (9.5, 12.5) for x in (6.5, 10, 14, 17.5))
    return {"case": outline(box(2.5, 5.5, 19, 13, 2)), "keys": outline(keys + "M8 15.5H16")}


@ICONS.register(name="devices.mouse")
def mouse(*, filled: bool = False) -> dict[str, Element]:
    """A computer mouse with its wheel."""
    return _handheld(box(6, 3, 12, 18, 6), "M12 7V10", filled)


@ICONS.register(name="devices.gamepad")
def gamepad(*, filled: bool = False) -> dict[str, Element]:
    """A game controller: a cross of buttons on the left, two buttons on the right."""
    body = ("M7 6.5H17a4.5 4.5 0 0 1 4.43 3.7L21.9 14.4a2.6 2.6 0 0 1-4.55 2.25L15.75 15H8.25L6.65 16.65a2.6 2.6 0 0 1-4.55-2.25"
            "L2.57 10.2A4.5 4.5 0 0 1 7 6.5Z")
    marks = "M7.5 9.5V12.5M6 11H9M15.5 11.75h0M18 9.75h0"
    if filled:
        return {"body": solid(body, marks)}
    return {"body": outline(body), "buttons": outline(marks)}


@ICONS.register(name="devices.cpu")
def cpu(*, filled: bool = False) -> dict[str, Element]:
    """A processor chip with its pins."""
    chip, core = box(6, 6, 12, 12, 2), box(9.5, 9.5, 5, 5, 1)
    parts: dict[str, Element] = {"pins": outline("M9.5 3V6M14.5 3V6M9.5 18V21M14.5 18V21M3 9.5H6M3 14.5H6M18 9.5H21M18 14.5H21")}
    if filled:
        parts["chip"] = solid(chip, path_data(core, closed=True))
    else:
        parts["chip"] = outline(chip)
        parts["core"] = outline(core)
    return parts


@ICONS.register(name="devices.server")
def server(*, filled: bool = False) -> dict[str, Element]:
    """Two server units in a rack, each with its lights."""
    units, lights = [box(3, 3.5, 18, 7.5, 2), box(3, 13, 18, 7.5, 2)], "M7 7.25h0M10.5 7.25h0M7 16.75h0M10.5 16.75h0"
    if filled:
        return {"units": solid(path_data(units[0], closed=True) + path_data(units[1], closed=True), lights)}
    return {"units": outline(path_data(units[0], closed=True) + path_data(units[1], closed=True)), "lights": outline(lights)}


@ICONS.register(name="devices.plug")
def plug(*, filled: bool = False) -> dict[str, Element]:
    """A power plug with its prongs and cord."""
    return {"prongs": outline("M9 3V7.5M15 3V7.5"), "body": shape("M6 7.5H18V11a6 6 0 0 1-12 0Z", filled),
            "cord": outline("M12 17V21")}


@ICONS.register(name="devices.signal")
def signal() -> dict[str, Element]:
    """Four bars rising left to right, the strength of a cellular signal."""
    return {"bars": outline("".join(f"M{number(4.5 + 5 * step)} 19.5V{number(16 - 3.5 * step)}" for step in range(4)))}


def _wifi_arcs() -> list[Segment]:
    return [Arc(12, 19.5, radius, -3 * math.pi / 4, -math.pi / 4) for radius in (4.5, 9.0, 13.5)]


@ICONS.register(name="devices.wifi")
def wifi() -> dict[str, Element]:
    """Three arcs fanning up from a dot, a wireless network."""
    return {"arcs": outline(_wifi_arcs()), "dot": dots([(12, 19.5)], 1.5)}


@ICONS.register(name="devices.wifi_off")
def wifi_off() -> dict[str, Element]:
    """The wireless arcs struck through: no network."""
    return {**slashed("arcs", _wifi_arcs()), "dot": dots([(12, 19.5)], 1.5)}


BATTERY = "M5 7H17a2.5 2.5 0 0 1 2.5 2.5V14.5a2.5 2.5 0 0 1-2.5 2.5H5a2.5 2.5 0 0 1-2.5-2.5V9.5A2.5 2.5 0 0 1 5 7Z"
"""A battery lying on its side, without its terminal."""


@ICONS.register(name="devices.battery")
def battery(*, filled: bool = False) -> dict[str, Element]:
    """A battery lying on its side; the solid variant shows its charge."""
    parts: dict[str, Element] = {"body": outline(BATTERY), "terminal": outline("M22 10.5V13.5")}
    if filled:
        parts["charge"] = Rect(5.5, 10, 11, 4, rx=0.75, fill=INK, stroke="none")
    return parts


@ICONS.register(name="devices.battery_low")
def battery_low() -> dict[str, Element]:
    """A battery with a sliver of charge left."""
    return {"body": outline(BATTERY), "terminal": outline("M22 10.5V13.5"), "charge": outline("M6.5 10.5V13.5")}


@ICONS.register(name="devices.battery_charging")
def battery_charging() -> dict[str, Element]:
    """A battery with a lightning bolt in it: charging."""
    return {"body": outline(BATTERY), "terminal": outline("M22 10.5V13.5"), "bolt": outline("M12 9.5L9.25 12.25H12.75L10 15")}
