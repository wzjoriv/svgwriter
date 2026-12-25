"""The third screen: a rain radar over the region's map, with the towns, a time line and a legend."""

import math

import vecscript as vs

from .phone import SCREEN

MARGIN = 14
"""Room kept between the town labels and the edges of the screen."""
INSET = 20
"""Room between the screen's edges and the search bar and time line floating over the map."""
STATUS_BAR = 48
"""Height of the frosted strip under the phone's status bar."""
BANDS = (("radar.light", 1.0), ("radar.moderate", 0.62), ("radar.heavy", 0.34))
"""The rings of a cell, outside in: role and share of its radius (the heavier rings need a stronger cell)."""
STOPS = 9
"""Where the time line's knob stops: every quarter hour from now to two hours ahead."""


def to_screen(x: float, z: float) -> tuple[float, float]:
    """A map position (-1 to 1 across and down) on the screen."""
    width, height = SCREEN
    return width / 2 + x * width * 0.44, height * 0.47 + z * height * 0.36


def coast(shore: float) -> vs.elements.Shape:
    """The land: everything above a wavy coastline, a smooth curve through points along the shore.

    *shore* is how far down the map the coast runs (-1 to 1); from 1 on the land fills the map.
    """
    width, height = SCREEN
    if shore >= 1:
        return vs.rect(0, 0, width, height).as_role("radar.land")
    shore = to_screen(0, shore)[1]
    points = [(width * step / 12, shore + 16 * math.sin(step * 1.3) + 6 * math.sin(step * 2.9 + 1)) for step in range(13)]
    land = vs.polygon([(0, 0), (width, 0), *reversed(points)])
    return land.smooth(keep=[0, 1, 2, len(points) + 1]).as_role("radar.land")


def cell(x: float, z: float, radius: float, strength: float) -> vs.Group:
    """One rain cell: soft rings from light at the edge to heavy in the core."""
    cx, cy = to_screen(x, z)
    rings = [vs.ellipse(cx, cy, radius * share * 1.25, radius * share).as_role(role)
             for role, share in BANDS if share >= 1 - strength]
    return vs.Group(*rings)


def timeline(width: float) -> vs.VStack:
    """A play button and a time line over the next two hours, with the hour marks under it.

    The bar (``radar-track``) fills (``radar-progress``) up to the knob (``radar-knob``); :func:`scrubber` sets
    them going once the sheet is laid out.
    """
    button = vs.circle(0, 0, 18).as_role("screen.accent")
    glyph = vs.icon("play", button.r * 1.1, filled=True).as_role("screen.on_accent")
    play = vs.Group(button, glyph.place(button.center + (button.r * 0.06, 0), at="center"))
    track = width - 86
    scrub = vs.Group(vs.rect(0, 0, track, 6, rx=3, id="radar-track").as_role("card"),
                      vs.rect(0, 0, 0, 6, rx=3, id="radar-progress").as_role("screen.accent"),
                      vs.circle(0, 3, 8, id="radar-knob").as_role("screen.knob"))
    marks = vs.HStack(*(vs.text(label, font_size=12).as_role("screen.muted") for label in ("Now", "1 PM", "2 PM")),
                       width=track, justify="space_between")
    legend = vs.HStack(vs.text("Light", font_size=12).as_role("screen.muted"),
                        *(vs.rect(0, 0, 40, 8, rx=4).as_role(role) for role, _ in BANDS),
                        vs.text("Heavy", font_size=12).as_role("screen.muted"), gap=8, align="center")
    return vs.VStack(vs.HStack(play, vs.VStack(scrub, marks, gap=8), gap=18, align="center"), legend, gap=16,
                      width=width, padding=18, corner_radius=22, fill="glass", align="center")


def radar(info: dict[str, str], towns: list[dict[str, str]], roads: list[dict[str, str]],
          storms: list[dict[str, str]]) -> tuple[vs.Group, list[vs.Group]]:
    """The screen's content and the rain cells, which the scene drifts across the map.

    *info* is the place's row of ``places.csv``; *towns*, *roads* and *storms* are its data files: where the towns sit,
    which are joined by a road, and the rain cells (center across and down the map, radius and strength 0 to 1).
    """
    width, height = SCREEN
    where = {row["town"]: to_screen(float(row["x"]), float(row["z"])) for row in towns}
    lines = [vs.line(*where[road["start"]], *where[road["end"]]).as_role("radar.road") for road in roads]
    cells = [cell(float(row["x"]), float(row["z"]), float(row["radius"]), float(row["strength"])) for row in storms]
    weather = vs.Group(*cells, opacity=0.78)
    weather.filter = vs.filters.blur(5)
    labels = []
    for name, (x, y) in where.items():
        dot = vs.circle(x, y, 4.5).as_role("radar.town")
        tag = vs.Overlay(vs.text(name, font_size=11, font_weight="bold").as_role("radar.label"), padding=(3, 7),
                          corner_radius=7, fill="radar.tag")
        tag.place(dot.top_center + (0, -dot.r), at="bottom_center")
        tag.translate(max(MARGIN - tag.bbox.left, 0) + min(width - MARGIN - tag.bbox.right, 0), 0)
        labels += [dot, tag]
    search = vs.HStack(vs.text(f"{info['city']} & region", font_size=15, font_weight="bold").as_role("screen.text"),
                        vs.Spacer(), vs.text("Rain radar", font_size=13).as_role("screen.muted"),
                        width=width - 2 * INSET, padding=(14, 18), corner_radius=20, fill="glass", align="center")
    screen = vs.rect(0, 0, width, height).as_role("radar.sea")
    top = vs.rect(0, 0, width, STATUS_BAR).as_role("glass")
    search.place(top.bottom_center + (0, INSET * 0.6), at="top_center")
    panel = timeline(width - 2 * INSET)
    panel.place(screen.bottom_center + (0, -INSET * 3.4), at="bottom_center")
    content = vs.Group(screen, coast(float(info["shore"])), *lines, weather, *labels, top, search, panel)
    return content, cells


def scrubber(doc: vs.Document, duration: float) -> None:
    """Make the radar's time line a scrub over the *duration* the rain loops in: drag the knob to move the rain.

    The bar fills as the knob travels; in a web page the knob drags and snaps to the quarter hours, in the SVG a
    click on the bar jumps there and a click on the knob steps on.
    """
    track, progress, knob = doc["radar-track"], doc["radar-progress"], doc["radar-knob"]
    progress.animate.tween("width", 0, track.bbox.width, duration=duration, repeat="indefinite")
    knob.interact.scrub(track, steps=STOPS)
