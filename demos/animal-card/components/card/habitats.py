"""The habitat icons: one small glyph per habitat, drawn in a 24 x 24 box in a single color."""

from collections.abc import Callable

import svgwriter as svg

Glyph = Callable[[svg.Group, svg.Color], None]


def _forest(icon: svg.Group, ink: svg.Color) -> None:
    icon.polygon([(12, 2), (20, 15), (4, 15)], fill=ink)
    icon.rect(10, 15, 4, 7, fill=ink)


def _night_sky(icon: svg.Group, ink: svg.Color) -> None:
    icon.path("M15 3 A9 9 0 1 0 21 17 A7 7 0 1 1 15 3 Z", fill=ink)
    icon.circle(19, 5, 1.5, fill=ink)


def _pond(icon: svg.Group, ink: svg.Color) -> None:
    icon.path("M12 2 C12 2 5 11 5 15 A7 7 0 0 0 19 15 C19 11 12 2 12 2 Z", fill=ink)


def _home(icon: svg.Group, ink: svg.Color) -> None:
    icon.polygon([(12, 3), (22, 12), (19, 12), (19, 21), (5, 21), (5, 12), (2, 12)], fill=ink)


def _mountains(icon: svg.Group, ink: svg.Color) -> None:
    icon.polygon([(1, 21), (9, 6), (13, 13), (16, 9), (23, 21)], fill=ink)


def _antarctic(icon: svg.Group, ink: svg.Color) -> None:
    for angle in (0, 60, 120):
        icon.add(svg.rect(11, 2, 2, 20, rx=1, fill=ink).rotate(angle, about=(12, 12)))


def _wetland(icon: svg.Group, ink: svg.Color) -> None:
    for x, top in ((7, 6), (12, 3), (17, 7)):
        icon.rect(x - 1, top, 2, 21 - top, rx=1, fill=ink)
        icon.ellipse(x, top + 3, 2, 4, fill=ink)


def _ocean(icon: svg.Group, ink: svg.Color) -> None:
    for y in (8, 15):
        icon.path(f"M2 {y} Q7 {y - 5} 12 {y} T22 {y}", fill="none", stroke=ink, stroke_width=2.6,
                  stroke_linecap="round")


def _meadow(icon: svg.Group, ink: svg.Color) -> None:
    for angle in range(0, 360, 72):
        icon.add(svg.ellipse(12, 6, 3.4, 5, fill=ink).rotate(angle, about=(12, 11)))
    icon.circle(12, 11, 2.6, fill="#ffffff")


def _garden(icon: svg.Group, ink: svg.Color) -> None:
    icon.rect(11, 10, 2, 12, rx=1, fill=ink)
    icon.path("M12 12 C5 12 3 6 4 3 C9 3 12 6 12 12 Z", fill=ink)
    icon.path("M12 14 C19 14 21 8 20 5 C15 5 12 8 12 14 Z", fill=ink)


GLYPHS: dict[str, Glyph] = {"Forest": _forest, "Night sky": _night_sky, "Pond": _pond, "Home": _home,
                            "Mountains": _mountains, "Antarctic": _antarctic, "Wetland": _wetland,
                            "Ocean": _ocean, "Meadow": _meadow, "Garden": _garden}
"""Each habitat's glyph, by the name the card data uses."""


def habitat_icon(habitat: str, ink: svg.Color, *, size: float = 12) -> svg.Group:
    """The glyph of *habitat* in *ink*, *size* units square."""
    icon = svg.Group(svg.rect(0, 0, 24, 24, fill="none"))
    GLYPHS[habitat](icon, ink)
    return icon.fit((size, size))
