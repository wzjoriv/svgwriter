"""The title slide: the lesson's name and its goals, each fading in after the last, beside a rising Sun."""

from data import read_planets

import svgwriter as svg

from .base import MARGIN, LessonSlide

GOALS = ("How far the planets are from the Sun", "How big the Sun is next to another star",
         "Why scale models help us compare")
ORBITS = (1.4, 1.75, 2.15, 2.6)
"""The rings around the Sun, in Sun radii."""
ON_ORBIT = (0.4, 0.45, 0.535, 0.585)
"""Where each ring's planet sits along it (0 is the ring's right end, going clockwise)."""


class TitleSlide(LessonSlide):
    """The lesson's name and what students will learn."""

    duration = 4.0
    title = "The Solar System"
    subtitle = "Science, lesson 4: distances and sizes"
    heading_top = MARGIN + 60

    def draw(self, doc: svg.Document) -> None:
        planets = read_planets()
        sun = doc.circle(0, 0, self.page.height * 0.3).as_role("sun")
        sun.place(self.page.center_right + (sun.r * 0.3, 0))
        sun.filter = svg.filters.glow(sun.r * 0.12, color=doc.theme.palette["primary"])
        outer = planets[-len(ORBITS):]
        for index, (scale, along, planet) in enumerate(zip(ORBITS, ON_ORBIT, outer, strict=True)):
            orbit = doc.circle(*sun.center, sun.r * scale).as_role("orbit")
            body = doc.circle(0, 0, planet.radius * 1.4, fill=planet.color)
            body.place(orbit.at(along))
            for drawn in (orbit, body):
                drawn.animate.fade_in(0.6, begin=(0.3 + index * 0.15) / self.speed)
        sun.to_front()

        intro = svg.text("Today we will learn", font_size=34).as_role("subtitle")
        rows = [svg.HStack(svg.circle(0, 0, 7, fill=planet.color), svg.text(goal, font_size=30).as_role("text"),
                           gap=22, align="center")
                for goal, planet in zip(GOALS, planets[1:], strict=False)]
        goals = doc.add(svg.VStack(intro, svg.VStack(*rows, gap=26, align="start", padding=(0, 0, 0, 6)), gap=34,
                                   align="start"))
        goals.below(self.header, gap=self.page.height * 0.1, align="left")
        for index, row in enumerate(rows):
            row.animate.fade_in(0.6, begin=(0.8 + index * 0.6) / self.speed)
