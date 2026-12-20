"""Weather icons drawn from circles and strokes: sun, moon, clouds, rain and a storm, each *size* wide."""

import math

import svgwriter as svg

RAYS = 8


def sun(size: float) -> svg.Group:
    """A disc with short rays around it."""
    middle, core = size / 2, size * 0.22
    rays = []
    for step in range(RAYS):
        angle = math.tau * step / RAYS
        inner, outer = size * 0.32, size * 0.46
        rays.append(svg.line(middle + inner * math.cos(angle), middle + inner * math.sin(angle),
                             middle + outer * math.cos(angle), middle + outer * math.sin(angle),
                             stroke_width=size * 0.07).as_role("icon.ray"))
    return svg.Group(*rays, svg.circle(middle, middle, core).as_role("icon.sun"))


def moon(size: float) -> svg.Group:
    """A crescent: a disc with a smaller one taken out of its upper right."""
    middle = size / 2
    shape = svg.ops.difference(svg.circle(middle, middle, size * 0.36),
                               svg.circle(middle + size * 0.2, middle - size * 0.14, size * 0.3))
    return svg.Group(svg.path(shape).as_role("icon.moon"))


def cloud_outline(x: float, y: float, width: float) -> svg.PathData:
    """A cloud *width* wide whose flat base sits at *y*, its left end at *x*: three puffs on a rounded bar."""
    unit = width / 100
    return svg.ops.union(svg.circle(x + 30 * unit, y - 22 * unit, 20 * unit),
                         svg.circle(x + 58 * unit, y - 32 * unit, 27 * unit),
                         svg.circle(x + 80 * unit, y - 18 * unit, 18 * unit),
                         svg.rect(x + 10 * unit, y - 30 * unit, 80 * unit, 30 * unit, rx=15 * unit))


def cloud(size: float, *, role: str = "icon.cloud") -> svg.Group:
    """One cloud filling the lower part of the box."""
    return svg.Group(svg.path(cloud_outline(0, size * 0.78, size)).as_role(role))


def partly(size: float) -> svg.Group:
    """The sun peeking out from behind a cloud."""
    behind = sun(size * 0.72).translate(size * 0.04, 0)
    return svg.Group(behind, svg.path(cloud_outline(size * 0.08, size * 0.86, size * 0.92)).as_role("icon.cloud"))


def cloudy(size: float) -> svg.Group:
    """A grey cloud behind a white one."""
    return svg.Group(svg.path(cloud_outline(size * 0.2, size * 0.6, size * 0.8)).as_role("icon.cloud.dark"),
                     svg.path(cloud_outline(0, size * 0.84, size * 0.86)).as_role("icon.cloud"))


def drops(size: float, *, top: float, count: int = 3) -> list[svg.Line]:
    """Slanted rain streaks under a cloud, starting at *top*."""
    length, lean = size * 0.16, size * 0.05
    return [svg.line(size * (0.28 + 0.2 * step), top, size * (0.28 + 0.2 * step) - lean, top + length,
                     stroke_width=size * 0.06).as_role("icon.rain") for step in range(count)]


def rain(size: float) -> svg.Group:
    """A cloud with rain falling from it."""
    return svg.Group(svg.path(cloud_outline(0, size * 0.62, size)).as_role("icon.cloud"),
                     *drops(size, top=size * 0.72))


def storm(size: float) -> svg.Group:
    """A dark cloud with a lightning bolt."""
    unit = size / 100
    bolt = svg.polygon([(52 * unit, 56 * unit), (36 * unit, 80 * unit), (50 * unit, 80 * unit), (42 * unit, 100 * unit),
                        (66 * unit, 72 * unit), (52 * unit, 72 * unit), (60 * unit, 56 * unit)]).as_role("icon.bolt")
    return svg.Group(svg.path(cloud_outline(0, size * 0.62, size)).as_role("icon.cloud.dark"), bolt)


ICONS = {"sunny": sun, "clear-night": moon, "partly": partly, "cloudy": cloudy, "rain": rain, "storm": storm}
"""The condition names of the data files and the icon each one draws."""
LABELS = {"sunny": "Sunny", "clear-night": "Clear", "partly": "Partly cloudy", "cloudy": "Cloudy",
          "rain": "Light rain", "storm": "Thunderstorms"}


def icon(condition: str, size: float) -> svg.Group:
    """The icon for *condition*, a *size* by *size* group with its corner at the origin."""
    drawn = ICONS[condition](size)
    drawn.add(svg.rect(0, 0, size, size, fill="none", stroke="none"))
    return drawn
