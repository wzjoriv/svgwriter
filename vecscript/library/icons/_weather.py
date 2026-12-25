"""
The weather icons: sky, precipitation, wind and the instruments around them.
"""

from __future__ import annotations

import math
from typing import Any

from ...model.elements import Element, Path
from ._constants import GAP, STROKE
from ._draw import dots, outline, shape
from ._geometry import (
    Arc,
    Cloud,
    Segment,
    Straight,
    circle,
    crescent,
    near_polygon,
    number,
    polygon,
    subtract,
    trim,
)
from ._registry import ICONS

__all__: list[str] = []

CLEAR = GAP + STROKE
"""How far a front shape's outline is pushed out to keep a clear gap to what is behind it."""

BIG = Cloud(6.5, 3.5, 12.5, 10.5, 5.5, 17.5, 4, 19)
"""The cloud drawn alone."""
HIGH = Cloud(7, 3, 12.5, 8.5, 4.75, 17.5, 3.5, 15)
"""The cloud with weather falling from it."""


def _rays(cx: float, cy: float, inner: float, outer: float, count: int = 8, *, turn: float = 0.0,
          hidden: Any = None) -> Path:
    """Short rays around ``(cx, cy)`` from *inner* to *outer*, leaving out the ones *hidden* touches."""
    pieces: list[Segment] = []
    for step in range(count):
        angle = turn + math.tau * step / count
        ray = Straight(cx + inner * math.cos(angle), cy + inner * math.sin(angle),
                       cx + outer * math.cos(angle), cy + outer * math.sin(angle))
        if hidden is None or not any(hidden(*ray.at(t / 8)) for t in range(9)):
            pieces.append(ray)
    return outline(pieces)


def _disc(cx: float, cy: float, radius: float, filled: bool, front: Cloud | None = None) -> Path:
    """A disc, cut where the cloud *front* sits in front of it."""
    if front is None:
        return shape(circle(cx, cy, radius), filled)
    grown = front.grown(CLEAR)
    if filled:
        return shape(subtract(circle(cx, cy, radius), lambda x, y: math.dist((x, y), (cx, cy)) <= radius,
                              grown.segments(), grown.covers), True)
    return outline(trim(circle(cx, cy, radius), grown.covers))


def _cloud(cloud: Cloud, filled: bool) -> Path:
    return shape(cloud.data(), filled)


def _streaks(xs: list[float], top: float, length: float, lean: float = 1.25) -> Path:
    """Slanted falling streaks starting at *top*, one at each of *xs*."""
    return outline("".join(f"M{number(x)} {number(top)}l{number(-lean)} {number(length)}" for x in xs))


@ICONS.register(name="weather.sun")
def sun(*, filled: bool = False) -> dict[str, Element]:
    """A disc with eight rays."""
    return {"rays": _rays(12, 12, 7.5, 9.5), "disc": _disc(12, 12, 4, filled)}


@ICONS.register(name="weather.moon")
def moon(*, filled: bool = False) -> dict[str, Element]:
    """A crescent moon opening to the upper right."""
    return {"moon": shape(crescent((11.5, 12.5, 8.5), (17, 7.5, 7)), filled)}


@ICONS.register(name="weather.cloud")
def cloud(*, filled: bool = False) -> dict[str, Element]:
    """One cloud."""
    return {"cloud": _cloud(BIG, filled)}


@ICONS.register(name="weather.clouds")
def clouds(*, filled: bool = False) -> dict[str, Element]:
    """A small cloud behind a larger one."""
    back = Cloud(11, 2.75, 15.25, 7.5, 4.25, 19.25, 2.5, 13.5)
    front = Cloud(5.25, 2.75, 9.75, 14.25, 4.25, 14.25, 3, 20.5)
    grown = front.grown(CLEAR)
    if filled:
        far = shape(subtract(back.segments(), back.covers, grown.segments(), grown.covers), True)
    else:
        far = outline(trim(back.segments(), grown.covers))
    return {"back": far, "front": _cloud(front, filled)}


@ICONS.register(name="weather.partly_cloudy")
def partly_cloudy(*, filled: bool = False) -> dict[str, Element]:
    """The sun half behind a cloud."""
    front = Cloud(10, 3, 14.5, 14.5, 4.25, 18.5, 3.25, 20.5)
    grown = front.grown(CLEAR)
    return {"rays": _rays(9, 9, 5.75, 7.5, turn=math.pi / 8, hidden=grown.covers),
            "sun": _disc(9, 9, 3.25, filled, front), "cloud": _cloud(front, filled)}


@ICONS.register(name="weather.cloudy_night")
def cloudy_night(*, filled: bool = False) -> dict[str, Element]:
    """The moon half behind a cloud."""
    front = Cloud(5.25, 2.75, 9.75, 14.25, 4.25, 14.25, 3, 20.5)
    grown = front.grown(CLEAR)
    outer, bite = (15, 9, 7), (10.5, 4.5, 6)
    lune = crescent(outer, bite)

    def inside(x: float, y: float) -> bool:
        return math.dist((x, y), outer[:2]) <= outer[2] and math.dist((x, y), bite[:2]) > bite[2]

    if filled:
        far = shape(subtract(lune, inside, grown.segments(), grown.covers), True)
    else:
        far = outline(trim(lune, grown.covers))
    return {"moon": far, "cloud": _cloud(front, filled)}


@ICONS.register(name="weather.rain")
def rain(*, filled: bool = False) -> dict[str, Element]:
    """A cloud with three streaks of rain under it."""
    return {"cloud": _cloud(HIGH, filled), "drops": _streaks([8.75, 12.75, 16.75], 18, 3.5)}


@ICONS.register(name="weather.drizzle")
def drizzle(*, filled: bool = False) -> dict[str, Element]:
    """A cloud with short, scattered drops under it."""
    return {"cloud": _cloud(HIGH, filled),
            "drops": outline("M8 18l-.5 1.25M12 18l-.5 1.25M16 18l-.5 1.25M10 20.5l-.5 1.25M14 20.5l-.5 1.25")}


@ICONS.register(name="weather.snow")
def snow(*, filled: bool = False) -> dict[str, Element]:
    """A cloud with snowflakes falling from it."""
    return {"cloud": _cloud(HIGH, filled), "flakes": dots([(8.5, 18.5), (12.5, 18.5), (16.5, 18.5), (10.5, 21.5), (14.5, 21.5)], 1.25)}


@ICONS.register(name="weather.sleet")
def sleet(*, filled: bool = False) -> dict[str, Element]:
    """A cloud with rain and snow falling together."""
    return {"cloud": _cloud(HIGH, filled), "drops": _streaks([8.75, 16.75], 18, 3.5),
            "flakes": dots([(12.25, 18.75), (11.5, 21.5)], 1.25)}


@ICONS.register(name="weather.hail")
def hail(*, filled: bool = False) -> dict[str, Element]:
    """A cloud with hailstones under it."""
    stones = [(8.5, 18.75), (12.5, 21), (16.5, 18.75)]
    return {"cloud": _cloud(HIGH, filled), "stones": dots(stones, 1.75)}


BOLT = [(13.5, 12), (9, 17.5), (12.5, 17.5), (10.5, 22), (16, 15.5), (12.5, 15.5), (14.5, 12)]
"""The lightning bolt's corners."""


@ICONS.register(name="weather.storm")
def storm(*, filled: bool = False) -> dict[str, Element]:
    """A cloud with a lightning bolt breaking through its base."""
    if filled:
        from ...ops import difference, stroked

        area = Path(polygon(BOLT))
        body = shape(str(difference(Path(HIGH.data()), stroked(area, 2 * CLEAR, join="round"))), True)
    else:
        body = outline(trim(HIGH.segments(), lambda x, y: near_polygon(BOLT, x, y, CLEAR)))
    return {"cloud": body, "bolt": shape(polygon(BOLT), filled)}


@ICONS.register(name="weather.wind")
def wind() -> dict[str, Element]:
    """Three gusts, each curling at its end."""
    return {"gusts": outline("M3 9H13.5a2.75 2.75 0 1 0-2.75-2.75M3 13H18a2.75 2.75 0 1 1-2.75 2.75M3 17H10")}


@ICONS.register(name="weather.fog")
def fog() -> dict[str, Element]:
    """Bands of mist, some broken."""
    return {"bands": outline("M5 6.5H17M3 10.5H14M17.5 10.5H21M6 14.5H20M4 18.5H9.5M13 18.5H18")}


def _drop(cx: float, cy: float, radius: float, tip: float) -> str:
    """A drop: a circle around ``(cx, cy)`` drawn up to a point *tip* above its center."""
    half = math.asin(radius / tip)
    left, right = -math.pi / 2 - (math.pi / 2 - half), -math.pi / 2 + (math.pi / 2 - half)
    rx, ry = cx + radius * math.cos(right), cy + radius * math.sin(right)
    return (f"M{number(cx)} {number(cy - tip)}L{number(rx)} {number(ry)}"
            + Arc(cx, cy, radius, right, left + math.tau).command() + "Z")


@ICONS.register(name="weather.humidity")
def humidity(*, filled: bool = False) -> dict[str, Element]:
    """A drop of water with a glint."""
    parts: dict[str, Element] = {"drop": shape(_drop(12, 14.5, 6.5, 11.5), filled)}
    if not filled:
        parts["glint"] = outline("M9 15a3 3 0 0 0 3 3")
    return parts


@ICONS.register(name="weather.snowflake")
def snowflake() -> dict[str, Element]:
    """Six arms, each with a pair of twigs."""
    commands = []
    for step in range(6):
        angle = -math.pi / 2 + math.tau * step / 6
        ux, uy = math.cos(angle), math.sin(angle)
        tip = (12 + 9 * ux, 12 + 9 * uy)
        fork = (12 + 6 * ux, 12 + 6 * uy)
        commands.append(f"M12 12L{number(tip[0])} {number(tip[1])}")
        for side in (-1, 1):
            twig = angle + side * math.pi / 4 * 3
            commands.append(f"M{number(fork[0])} {number(fork[1])}l{number(2.5 * math.cos(twig + math.pi))} "
                            f"{number(2.5 * math.sin(twig + math.pi))}")
    return {"arms": outline("".join(commands))}


def _horizon_sun(arrow: str) -> dict[str, Element]:
    """Half a sun on the horizon with rays and *arrow* above it."""
    rays = [Straight(12 + 6.75 * math.cos(a), 17 + 6.75 * math.sin(a), 12 + 8.75 * math.cos(a), 17 + 8.75 * math.sin(a))
            for a in (math.radians(d) for d in (-165, -130, -50, -15))]
    return {"horizon": outline("M3 21H21"), "sun": outline("M8 17a4 4 0 0 1 8 0"), "rays": outline(rays),
            "arrow": outline(arrow)}


@ICONS.register(name="weather.sunrise")
def sunrise() -> dict[str, Element]:
    """The sun on the horizon with an arrow rising above it."""
    return _horizon_sun("M12 10V3M9 6l3-3 3 3")


@ICONS.register(name="weather.sunset")
def sunset() -> dict[str, Element]:
    """The sun on the horizon with an arrow sinking toward it."""
    return _horizon_sun("M12 3V10M9 7l3 3 3-3")


@ICONS.register(name="weather.thermometer")
def thermometer() -> dict[str, Element]:
    """A thermometer with its level showing."""
    side = math.sqrt(4.25**2 - 2**2)
    tube = f"M10 {number(17 - side)}V5a2 2 0 0 1 4 0V{number(17 - side)}a4.25 4.25 0 1 1-4 0Z"
    return {"tube": outline(tube), "level": outline("M12 17V9")}


@ICONS.register(name="weather.umbrella")
def umbrella(*, filled: bool = False) -> dict[str, Element]:
    """An open umbrella with a hooked handle."""
    canopy = "M3 12a9 9 0 0 1 18 0a3 3 0 0 0-6 0a3 3 0 0 0-6 0a3 3 0 0 0-6 0Z"
    return {"canopy": shape(canopy, filled), "handle": outline("M12 12v7a2 2 0 0 1-4 0")}


@ICONS.register(name="weather.tornado")
def tornado() -> dict[str, Element]:
    """A funnel of narrowing, drifting bands."""
    return {"funnel": outline("M3 4.5H21M5 8.5H18M8 12.5H17M10 16.5H15M11 20.5H13")}



@ICONS.register(name="weather.clear_night")
def clear_night(*, filled: bool = False) -> dict[str, Element]:
    """A crescent moon with two small stars."""
    return {"moon": shape(crescent((10.5, 13.5, 7.5), (15.5, 9, 6.25)), filled),
            "stars": outline("M17.5 3.5V7.5M15.5 5.5H19.5M20 11V13.5M18.75 12.25H21.25")}


@ICONS.register(name="weather.sun_dim")
def sun_dim(*, filled: bool = False) -> dict[str, Element]:
    """A disc ringed by dots in place of rays: a weak sun."""
    points = "".join(f"M{number(12 + 8 * math.cos(math.tau * step / 8))} {number(12 + 8 * math.sin(math.tau * step / 8))}h0"
                     for step in range(8))
    return {"rays": outline(points), "disc": _disc(12, 12, 4, filled)}


@ICONS.register(name="weather.rainbow")
def rainbow() -> dict[str, Element]:
    """Three bands of a rainbow."""
    return {"bands": outline("M2.5 18a9.5 9.5 0 0 1 19 0M6 18a6 6 0 0 1 12 0M9.5 18a2.5 2.5 0 0 1 5 0")}
