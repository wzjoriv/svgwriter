"""The planets in 3D: the orbits tipped towards the class, each planet circling the Sun."""

from components import Orrery
from data import read_planets

import svgwriter as svg

from .base import LessonSlide

LABELED = frozenset({"Earth", "Jupiter", "Saturn", "Uranus", "Neptune"})
"""The planets named on the slide; the inner ones sit too close together for a label each."""


class Orbits3D(LessonSlide):
    """The Solar System seen at a slant, the planets moving on their rings."""

    duration = 6.0
    title = "The planets in 3D"
    subtitle = "One flat plane, seen at a slant: distances on a square-root scale"

    def draw(self, doc: svg.Document) -> None:
        below = (self.header.bottom + self.page.bottom) / 2
        self.orrery = Orrery(doc, read_planets(), x=self.page.center.x, y=below, width=self.page.width * 0.74,
                             labeled=LABELED)
        self.orrery.rings.animate.stagger("fade_in", step=0.1, duration=0.6, begin=0.3)

    def step(self, seconds: float) -> None:
        self.orrery.show(seconds * self.speed)
