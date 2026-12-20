"""The first screen: the city, the temperature now, the sky over it, the next hours and four details."""

import svgwriter as svg

from .icons import LABELS, icon
from .phone import SCREEN

HOURS = 6
"""Hours the strip shows."""
HERO = 116
"""Size of the big icon."""
STREAKS = ((0.30, 0.0), (0.48, 0.35), (0.66, 0.7), (0.39, 0.55), (0.57, 0.2))
"""Where each falling streak of the big icon starts across it, and its phase in the loop."""


def hour_cell(row: dict[str, str]) -> svg.VStack:
    """One hour of the strip: the time, its icon and the temperature."""
    return svg.VStack(svg.text(row["hour"], font_size=13).as_role("screen.muted"), icon(row["condition"], 34),
                      svg.text(f"{row['temperature']}°", font_size=17, font_weight="bold").as_role("screen.text"),
                      gap=8, align="center")


def detail(label: str, value: str, note: str, *, width: float) -> svg.VStack:
    """A small tile: what it measures, the reading and a word on it."""
    return svg.VStack(svg.text(label.upper(), font_size=11, letter_spacing=1.2).as_role("screen.muted"),
                      svg.text(value, font_size=24, font_weight="bold").as_role("screen.text"),
                      svg.text(note, font_size=12).as_role("screen.muted"),
                      gap=4, width=width, padding=(12, 14), corner_radius=18, fill="card")


def today(city: str, now: dict[str, str], hours: list[dict[str, str]], *, low: str, high: str,
          href: str) -> tuple[svg.VStack, list[svg.Line]]:
    """The screen's content and the rain streaks under its big icon, which the scene sets falling.

    *now* is the first row of the hourly data; the city name links to *href*.
    """
    width, _ = SCREEN
    inner = width - 40
    place = svg.text(city, font_size=26, font_weight="bold").as_role("screen.text")
    place.link(href, target="_top")
    hero = icon(now["condition"], HERO)
    streaks = [svg.line(HERO * x, HERO * 0.7, HERO * x - 6, HERO * 0.82, stroke_width=4).as_role("icon.rain")
               for x, _ in STREAKS] if now["condition"] in ("rain", "storm") else []
    if streaks:
        hero["drops"].remove()
    for streak in streaks:
        hero.add(streak)
    header = svg.VStack(svg.text("MY LOCATION", font_size=12, letter_spacing=2).as_role("screen.muted"), place,
                        svg.text(f"{now['temperature']}°", font_size=88, font_weight=200).as_role("screen.text"),
                        svg.text(LABELS[now["condition"]], font_size=18).as_role("screen.text"),
                        svg.text(f"H:{high}°  L:{low}°", font_size=15).as_role("screen.muted"), gap=4, align="center")
    strip = svg.HStack(*(hour_cell(row) for row in hours[:HOURS]), width=inner, justify="space_between",
                       padding=(14, 16), corner_radius=22, fill="card")
    tiles = svg.Grid(detail("Wind", "12 mph", "Gusts to 20", width=(inner - 12) / 2),
                     detail("Humidity", "86%", "Dew point 57°", width=(inner - 12) / 2),
                     detail("UV index", "2", "Low", width=(inner - 12) / 2),
                     detail("Sunset", "7:48", "Sunrise 6:12", width=(inner - 12) / 2), columns=2, gap=12)
    content = svg.VStack(header, hero, svg.text("Rain easing by 5 PM, clear skies tonight", font_size=14)
                         .as_role("screen.muted"), strip, tiles, gap=14, align="center", width=width,
                         padding=(64, 20, 0, 20))
    return content, streaks
