"""The second screen: the week ahead, one row a day with its icon, chance of rain and temperature range."""

import svgwriter as svg

from .icons import icon
from .phone import SCREEN

TRACK = 80
"""Length of the range bar of a day."""


def range_bar(low: float, high: float, *, span: tuple[float, float], ramp: list[str]) -> svg.Group:
    """A rounded track for the week's range with the day's part of it filled, cold to warm."""
    bottom, top = span
    start, end = (TRACK * (value - bottom) / (top - bottom) for value in (low, high))
    colors = svg.batch.colormap(ramp, [low, high], vmin=bottom, vmax=top)
    shade = svg.gradients.blend(*(svg.Color(tuple(color)) for color in colors))
    return svg.Group(svg.rect(0, 0, TRACK, 6, rx=3).as_role("card"),
                     svg.rect(start, 0, max(end - start, 6), 6, rx=3, fill=shade))


def day_row(row: dict[str, str], *, span: tuple[float, float], ramp: list[str], width: float) -> svg.HStack:
    """One day: its name, icon and chance of rain, then the low, the range bar and the high."""
    rain = int(row["rain"])
    chance = svg.text(f"{rain}%" if rain else "", font_size=13, font_weight="bold").as_role("screen.rain")
    return svg.HStack(svg.Overlay(svg.text(row["day"], font_size=17, font_weight="bold").as_role("screen.text"),
                                  width=52, align="left"),
                      svg.VStack(icon(row["condition"], 30), svg.Overlay(chance, height=14), gap=0, align="center",
                                 width=34),
                      svg.Spacer(),
                      svg.Overlay(svg.text(f"{row['low']}°", font_size=17).as_role("screen.muted"), width=34,
                                  align="right"),
                      range_bar(float(row["low"]), float(row["high"]), span=span, ramp=ramp),
                      svg.Overlay(svg.text(f"{row['high']}°", font_size=17, font_weight="bold").as_role("screen.text"),
                                  width=34, align="right"),
                      gap=10, align="center", width=width)


def forecast(city: str, days: list[dict[str, str]], *, ramp: list[str]) -> svg.VStack:
    """The screen's content: a heading, the days in a card with rules between them and a note on the week."""
    width, _ = SCREEN
    inner = width - 40
    span = (min(float(row["low"]) for row in days) - 2, max(float(row["high"]) for row in days) + 2)
    rows: list[svg.Element] = []
    for index, row in enumerate(days):
        if index:
            rows.append(svg.rect(0, 0, inner - 32, 1).as_role("screen.rule"))
        rows.append(day_row(row, span=span, ramp=ramp, width=inner - 32))
    card = svg.VStack(svg.text("7-DAY FORECAST", font_size=12, letter_spacing=2).as_role("screen.muted"), *rows,
                      gap=9, width=inner, padding=16, corner_radius=22, fill="card")
    alert = svg.VStack(svg.text("WEEKEND STORMS", font_size=12, letter_spacing=2).as_role("screen.alert"),
                       svg.text("Thunderstorms likely Sunday afternoon,", font_size=14).as_role("screen.text"),
                       svg.text("with gusts up to 45 mph along the coast.", font_size=14).as_role("screen.text"),
                       gap=6, width=inner, padding=16, corner_radius=22, fill="card")
    heading = svg.VStack(svg.text(city, font_size=26, font_weight="bold").as_role("screen.text"),
                         svg.text("Warming to 74° by Friday", font_size=15).as_role("screen.muted"), gap=4,
                         align="center")
    return svg.VStack(heading, card, alert, gap=14, align="center", width=width, padding=(64, 20, 0, 20))
