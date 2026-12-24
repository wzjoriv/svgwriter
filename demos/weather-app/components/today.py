"""The first screen: the city, the temperature now, the sky over it, the next hours and four details."""

import svgwriter as svg

from .icons import icon
from .phone import SCREEN

HOURS = 6
"""Hours the strip shows."""
HERO = 116
"""Size of the big icon."""
STREAKS = ((0.1, 0.0), (0.5, 0.35), (0.9, 0.7), (0.3, 0.55), (0.7, 0.2))
"""Where each falling streak of the big icon starts across its drops, and its phase in the loop."""
SLANT = 0.4
"""How far a streak leans back for its length, the way rain blows."""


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


def today(info: dict[str, str], hours: list[dict[str, str]], *, low: str, high: str,
          href: str) -> tuple[svg.VStack, list[svg.Line]]:
    """The screen's content and the rain streaks under its big icon, which the scene sets falling.

    *info* is the place's row of ``places.csv``, *hours* its hourly data, whose first row is now; the city name links
    to *href*.
    """
    width, _ = SCREEN
    inner = width - 40
    now = hours[0]
    place = svg.text(info["city"], font_size=26, font_weight="bold").as_role("screen.text")
    place.link(href, target="_top")
    hero = icon(now["condition"], HERO)
    streaks = []
    if now["condition"] in ("rain", "storm"):
        drops = hero["drops"].bbox
        fall = drops.height * 0.9
        for share, _ in STREAKS:
            top = drops.top_left + (drops.width * share, -fall * 0.25)
            streaks.append(svg.line(*top, *(top + (-fall * SLANT, fall)), stroke_width=4).as_role("icon.rain"))
        hero["drops"].remove()
    for streak in streaks:
        hero.add(streak)
    header = svg.VStack(svg.text("MY LOCATION", font_size=12, letter_spacing=2).as_role("screen.muted"), place,
                        svg.text(f"{now['temperature']}°", font_size=88, font_weight=200).as_role("screen.text"),
                        svg.text(info["now_label"], font_size=18).as_role("screen.text"),
                        svg.text(f"H:{high}°  L:{low}°", font_size=15).as_role("screen.muted"), gap=4, align="center")
    strip = svg.HStack(*(hour_cell(row) for row in hours[:HOURS]), width=inner, justify="space_between",
                       padding=(14, 16), corner_radius=22, fill="card")
    side = (inner - 12) / 2
    tiles = svg.Grid(detail("Wind", f"{info['wind']} {info['wind_unit']}", f"Gusts to {info['gust']}", width=side),
                     detail("Humidity", info["humidity"], f"Dew point {info['dew']}°", width=side),
                     detail("UV index", info["uv"], info["uv_note"], width=side),
                     detail("Sunset", info["sunset"], f"Sunrise {info['sunrise']}", width=side), columns=2, gap=12)
    content = svg.VStack(header, hero, svg.text(info["outlook"], font_size=14)
                         .as_role("screen.muted"), strip, tiles, gap=14, align="center", width=width,
                         padding=(64, 20, 0, 20))
    return content, streaks
