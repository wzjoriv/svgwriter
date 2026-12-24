"""Eight planets: the orbits to scale, each planet circling the Sun."""

from animations import orbit
from data import read_planets

import svgwriter as svg

from .base import MARGIN, LessonSlide

LABELED = 2
"""Planets beyond this many AU get a name that rides along; the inner four share one."""
SCALE_BAR = 5
"""Length of the scale bar, in AU."""


class Planets(LessonSlide):
    """The orbits to scale, the planets moving on them."""

    duration = 6.0
    title = "Eight planets"
    subtitle = "Orbit distances to scale"

    def draw(self, doc: svg.Document) -> None:
        planets = read_planets()
        sun = doc.circle(0, 0, 9).as_role("sun")
        sun.place(self.page.center_left + (MARGIN * 1.5, self.header.bbox.height * 0.6))
        sun.filter = svg.filters.glow(6, color=doc.theme.palette["primary"])
        au = (self.page.right - MARGIN - sun.center.x) / planets[-1].au
        orbits, bodies = doc.group(), doc.group()
        for index, planet in enumerate(planets):
            ring = orbits.add(svg.circle(*sun.center, planet.au * au).as_role("orbit"))
            body = bodies.add(svg.circle(0, 0, planet.radius, fill=planet.color))
            body.place(ring.center_right)
            self.attach(body, orbit, cx=sun.center.x, cy=sun.center.y, au=planet.au, speed=self.speed)
            if planet.au > LABELED:
                label = doc.text(planet.name).as_role("caption")
                label.place(body.bottom_center + (0, 10 + index % 2 * 22), at="top_center", keep=True)
            else:
                inner = ring
        doc.text("Mercury to Mars").as_role("caption").place(inner.top_center - (0, 12), at="bottom_center")
        orbits.animate.stagger("fade_in", step=0.15, duration=0.6, begin=0.4)
        sun.to_front()

        bar = doc.add(svg.HStack(svg.line(0, 0, SCALE_BAR * au, 0).as_role("orbit"),
                                 svg.text(f"{SCALE_BAR} AU").as_role("caption"), gap=12, align="center"))
        bar.place(self.page.bottom_left + (MARGIN, -MARGIN * 0.6), at="bottom_left")
