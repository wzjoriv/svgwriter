"""The third screen: a rain radar over the region's map, with the towns, a time line and a legend."""

import math

import svgwriter as svg

from .phone import SCREEN

CELLS = ((-0.35, 0.25, 70, 1.0), (0.25, 0.45, 52, 0.75), (0.5, -0.4, 40, 0.5), (-0.65, -0.2, 34, 0.4))
"""Rain cells: center across and down the map (-1 to 1), radius and strength (0 to 1)."""
BANDS = (("radar.light", 1.0), ("radar.moderate", 0.62), ("radar.heavy", 0.34))
"""The rings of a cell, outside in: role and share of its radius (the heavier rings need a stronger cell)."""
COAST = 0.62
"""How far down the map the coast runs, -1 to 1."""
ROADS = (("Fenwick", "Millbrook"), ("Millbrook", "Port Halden"), ("Millbrook", "Kestrel Ridge"),
         ("Millbrook", "Alder Bay"), ("Kestrel Ridge", "Larkspur"), ("Port Halden", "Alder Bay"))


def to_screen(x: float, z: float) -> tuple[float, float]:
    """A map position (-1 to 1 across and down) on the screen."""
    width, height = SCREEN
    return width / 2 + x * width * 0.44, height * 0.47 + z * height * 0.36


def coast() -> svg.Path:
    """The land: everything above a wavy coastline."""
    width, height = SCREEN
    shore = to_screen(0, COAST)[1]
    points = [(width * step / 12, shore + 16 * math.sin(step * 1.3) + 6 * math.sin(step * 2.9 + 1)) for step in range(13)]
    outline = svg.path().move_to(0, 0).line_to(width, 0).line_to(*points[-1])
    for (x1, y1), (x2, y2) in zip(reversed(points[1:]), reversed(points[:-1]), strict=True):
        outline.quad_to(x1, y1, (x1 + x2) / 2, (y1 + y2) / 2)
    return outline.line_to(*points[0]).close().as_role("map.land")


def cell(x: float, z: float, radius: float, strength: float) -> svg.Group:
    """One rain cell: soft rings from light at the edge to heavy in the core."""
    cx, cy = to_screen(x, z)
    rings = [svg.ellipse(cx, cy, radius * share * 1.25, radius * share).as_role(role)
             for role, share in BANDS if share >= 1 - strength]
    return svg.Group(*rings)


def timeline(width: float) -> svg.VStack:
    """A play button and a scrubber over the next two hours, with the hour marks under it."""
    play = svg.Group(svg.circle(18, 18, 18).as_role("screen.accent"),
                     svg.polygon([(14, 11), (14, 25), (26, 18)]).as_role("screen.on_accent"))
    track = width - 86
    scrub = svg.Group(svg.rect(0, 0, track, 6, rx=3).as_role("card"),
                      svg.rect(0, 0, track * 0.35, 6, rx=3).as_role("screen.accent"),
                      svg.circle(track * 0.35, 3, 8).as_role("screen.knob"))
    marks = svg.HStack(*(svg.text(label, font_size=12).as_role("screen.muted") for label in ("Now", "1 PM", "2 PM")),
                       width=track, justify="space_between")
    legend = svg.HStack(svg.text("Light", font_size=12).as_role("screen.muted"),
                        *(svg.rect(0, 0, 40, 8, rx=4).as_role(role) for role, _ in BANDS),
                        svg.text("Heavy", font_size=12).as_role("screen.muted"), gap=8, align="center")
    return svg.VStack(svg.HStack(play, svg.VStack(scrub, marks, gap=8), gap=18, align="center"), legend, gap=16,
                      width=width, padding=18, corner_radius=22, fill="glass", align="center")


def radar(towns: list[dict[str, str]]) -> tuple[svg.Group, list[svg.Group]]:
    """The screen's content and the rain cells, which the scene drifts across the map."""
    width, height = SCREEN
    where = {row["town"]: to_screen(float(row["x"]), float(row["z"])) for row in towns}
    roads = [svg.line(*where[start], *where[end]).as_role("map.road") for start, end in ROADS]
    lake = svg.ellipse(*to_screen(0.45, -0.68), 30, 14).as_role("map.sea")
    cells = [cell(*spec) for spec in CELLS]
    weather = svg.Group(*cells, opacity=0.78)
    weather.filter = svg.filters.blur(5)
    labels = []
    for name, (x, y) in where.items():
        labels.append(svg.circle(x, y, 4.5).as_role("map.town"))
        tag = svg.Overlay(svg.text(name, font_size=11, font_weight="bold").as_role("map.label"), padding=(3, 7),
                          corner_radius=7, fill="map.tag")
        tag.translate(x - tag.bbox.width / 2, y - tag.bbox.height - 8)
        labels.append(tag)
    search = svg.HStack(svg.text("Port Halden & region", font_size=15, font_weight="bold").as_role("screen.text"),
                        svg.Spacer(), svg.text("Rain radar", font_size=13).as_role("screen.muted"),
                        width=width - 40, padding=(14, 18), corner_radius=20, fill="glass", align="center")
    search.translate(20, 60)
    panel = timeline(width - 40)
    panel.translate(20, height - 170)
    top = svg.rect(0, 0, width, 48).as_role("glass")
    content = svg.Group(svg.rect(0, 0, width, height).as_role("map.sea"), coast(), lake, *roads, weather, *labels,
                        top, search, panel)
    return content, cells
