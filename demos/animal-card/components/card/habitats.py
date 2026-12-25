"""The habitat icons: one small glyph per habitat, drawn in a 24 x 24 box in a single color."""

from collections.abc import Callable

import vecscript as vs

Glyph = Callable[[vs.Group, vs.Color], None]


def _forest(icon: vs.Group, ink: vs.Color) -> None:
    crown = vs.paths.regular_polygon(12, 11, 9, 3, corner_radius=1.5)
    trunk = vs.rect(0, 0, 4, 7, rx=1).place(crown.bbox.bottom_center + (0, -1), at="top_center")
    icon.add(vs.path(crown | trunk, fill=ink))


def _night_sky(icon: vs.Group, ink: vs.Color) -> None:
    moon = vs.circle(11, 13, 9)
    bite = moon.copy().update(r=moon.r * 0.8).translate(moon.r * 0.55, -moon.r * 0.45)
    icon.add(vs.path(moon - bite, fill=ink))
    icon.add(vs.paths.star(*bite.center + (bite.r * 0.3, bite.r * 0.1), 3.4, 1.5, tips=4, fill=ink))


def _pond(icon: vs.Group, ink: vs.Color) -> None:
    bulb = vs.circle(12, 15, 7)
    peak = vs.polygon([bulb.at(0.62), bulb.top_center + (0, -bulb.r * 1.05), bulb.at(0.88)])
    icon.add(vs.path(bulb | peak, fill=ink))


def _home(icon: vs.Group, ink: vs.Color) -> None:
    walls = vs.rect(5, 11, 14, 10, rx=1)
    roof = vs.polygon([(0, 0), (11, -9), (22, 0)]).round_corners(1).place(walls.top_center + (0, 1), at="bottom_center")
    door = vs.rect(0, 0, 4, 6, rx=1).place(walls.bottom_center, at="bottom_center")
    icon.add(vs.path((walls | roof) - door, fill=ink))


def _mountains(icon: vs.Group, ink: vs.Color) -> None:
    big = vs.polygon([(1, 21), (9, 5), (17, 21)])
    small = vs.polygon([(10, 21), (16, 10), (23, 21)])
    snow = big & vs.rect(0, 0, 24, 6.5).place(big.top_center, at="top_center")
    icon.add(vs.path((big | small) - snow.offset(0.8), fill=ink), vs.path(snow, fill=ink))


def _antarctic(icon: vs.Group, ink: vs.Color) -> None:
    arm = vs.rect(11, 2, 2, 20, rx=1)
    tip = vs.polyline([(8.5, 4), (12, 7), (15.5, 4)]).stroked(1.8, cap="round")
    spoke = arm | tip | tip.copy().flip_y(about=arm.center)
    icon.add(vs.path(vs.ops.union(*(spoke.copy().rotate(angle, about=arm.center) for angle in (0, 60, 120))), fill=ink))


def _wetland(icon: vs.Group, ink: vs.Color) -> None:
    for x, top in ((7, 6), (12, 3), (17, 7)):
        head = vs.ellipse(x, top + 3, 2, 4)
        stem = vs.rect(0, 0, 2, 21 - top, rx=1).place(head.top_center, at="top_center")
        icon.add(vs.path(head | stem, fill=ink))


def _ocean(icon: vs.Group, ink: vs.Color) -> None:
    for y in (8, 15):
        icon.add(vs.paths.wave(2, y, 20, wavelength=10, amplitude=2.5, fill="none", stroke=ink, stroke_width=2.6,
                                stroke_linecap="round"))


def _meadow(icon: vs.Group, ink: vs.Color) -> None:
    heart = vs.circle(12, 12, 2.8)
    petal = vs.ellipse(heart.center + (0, -heart.r * 2.1), 3.4, 5)
    flower = vs.ops.union(*(petal.copy().rotate(angle, about=heart.center) for angle in range(0, 360, 72)))
    icon.add(vs.path(flower - heart, fill=ink))


def _garden(icon: vs.Group, ink: vs.Color) -> None:
    stem = vs.rect(11, 10, 2, 12, rx=1)
    leaf = vs.circle(0, 0, 6) & vs.circle(6, 0, 6)
    left = leaf.copy().rotate(-35).place(stem.top_center + (-0.5, 2), at="bottom_right")
    icon.add(vs.path(stem | left | left.copy().flip_x(about=stem.center).translate(0, 2), fill=ink))


GLYPHS: dict[str, Glyph] = {"Forest": _forest, "Night sky": _night_sky, "Pond": _pond, "Home": _home,
                            "Mountains": _mountains, "Antarctic": _antarctic, "Wetland": _wetland,
                            "Ocean": _ocean, "Meadow": _meadow, "Garden": _garden}
"""Each habitat's glyph, by the name the card data uses."""


def habitat_icon(habitat: str, ink: vs.Color, *, size: float = 12) -> vs.Group:
    """The glyph of *habitat* in *ink*, *size* units square."""
    icon = vs.Group(vs.rect(0, 0, 24, 24, fill="none"))
    GLYPHS[habitat](icon, ink)
    return icon.fit((size, size))
