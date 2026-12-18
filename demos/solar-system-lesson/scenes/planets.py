"""Eight planets: the orbits to scale, each planet circling the Sun."""

from animations import orbit
from data import read_planets

import svgwriter as svg

from .base import LessonSlide

SUN = (90, 470)            # where the Sun sits
AU = 36                    # pixels per astronomical unit
LABELLED = 2               # orbits beyond this many AU get a name; the inner four share one


class Planets(LessonSlide):
    """The orbits to scale, the planets moving on them."""

    duration = 6.0
    title = "Eight planets"
    subtitle = f"Orbit distances to scale: 1 AU = {AU} px"

    def draw(self, doc: svg.Document) -> None:
        sun_x, sun_y = SUN
        orbits = doc.group()
        bodies = doc.group()
        for index, planet in enumerate(read_planets()):
            radius = planet.au * AU
            orbits += svg.circle(sun_x, sun_y, radius).as_role("orbit")
            body = svg.circle(sun_x + radius, sun_y, planet.radius, fill=planet.color)
            bodies += body
            self.attach(body, orbit, cx=sun_x, cy=sun_y, au=planet.au, speed=self.speed)
            if planet.au > LABELLED:
                doc.text(planet.name, x=sun_x + radius, y=sun_y + 44 + index % 2 * 26,
                         text_anchor="middle").as_role("caption")
        orbits.animate.stagger("fade_in", step=0.15, duration=0.6, begin=0.4)
        sun = doc.circle(sun_x, sun_y, 9).as_role("sun")
        sun.filter = svg.filters.glow(6, color=doc.theme.palette["primary"])
        doc.text("Mercury to Mars", x=sun_x, y=sun_y - 70, text_anchor="middle").as_role("caption")
