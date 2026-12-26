"""A 3D orrery: the Sun and the planets as `scene3d` spheres on tilted orbit rings, with labels that follow them."""

import math

import numpy as np

import vecscript as vs
from vecscript import scene3d

TILT = 30
"""Camera elevation in degrees: how far the orbit plane is tipped towards the viewer."""
TURN = 20
"""Camera azimuth in degrees."""
EARTH_TURN = 50.0
"""Degrees per second for a planet at 1 AU; the period grows with the distance to the power 3/2."""
SUN = 0.32
"""The Sun's radius in world units (not to scale)."""
SIZE = 0.022
"""World units of planet radius per drawn pixel in ``planets.csv``."""
RING_POINTS = 120
SUNWARD = (-1.0, 0.0, 0.0)
"""Direction of the Sun from a planet at its starting place, on the +x axis: the light each planet is drawn with."""


def distance(au: float) -> float:
    """Orbit radius in world units: the square root of the distance in AU, so the inner planets keep room."""
    return math.sqrt(au)


class Orrery:
    """The Sun and *planets* on their rings, *width* px across, centered at (x, y) on *doc*.

    The Sun is a :class:`~vecscript.scene3d.View3D`; each planet is a small view of its own sphere, lit from
    the Sun's side with ``light=`` (a direction fixed in the world), so moving it is a translation, and a turn
    that keeps its lit side towards the Sun, that bake into SMIL. :meth:`show` turns the planets to a moment; labels and the
    hiding of planets behind the Sun follow from :meth:`~vecscript.scene3d.View3D.project`.
    """

    def __init__(self, doc: vs.Document, planets: list, *, x: float, y: float, width: float,
                 labeled: frozenset[str] = frozenset()) -> None:
        self.planets = planets
        outer = distance(max(planet.au for planet in planets))
        span = outer * 2 * 1.08
        height = span * 0.62
        self.camera = scene3d.OrthographicCamera(height=height).orbit(azimuth=TURN, elevation=TILT, distance=40)
        self.scale = width / span
        rings = doc.group()
        sun = scene3d.World()
        sun.add(scene3d.sphere(SUN, segments=28, rings=14, material=scene3d.Flat(doc.theme.palette["primary"])))
        self.sun = scene3d.View3D(sun, self.camera, width=width, height=height * self.scale)
        self.sun.translate(x - width / 2, y - height * self.scale / 2)
        self.sun.filter = vs.filters.glow(10, color=doc.theme.palette["primary"])
        for planet in planets:
            radius = distance(planet.au)
            points = self.sun.project_points([(radius * math.cos(a), 0, radius * math.sin(a))
                                              for a in np.linspace(0, 2 * math.pi, RING_POINTS, endpoint=False)])
            rings += vs.polygon(points).as_role("orbit")
        doc += self.sun
        self.center = self.sun.project((0, 0, 0))
        lit = self.sun.project(SUNWARD)
        self.lit_angle = math.atan2(lit.y - self.center.y, lit.x - self.center.x)
        self.bodies, self.labels = [], []
        for planet in planets:
            size = planet.radius * SIZE
            frame = size * 2.4
            look = scene3d.OrthographicCamera(height=frame).orbit(azimuth=TURN, elevation=TILT, distance=40)
            ball = scene3d.View3D(scene3d.sphere(size, segments=36, rings=18, material=scene3d.Lambert(planet.color,
                                                                                                        ambient=0.25)),
                                  look, width=frame * self.scale, height=frame * self.scale, light=SUNWARD)
            doc += ball
            self.bodies.append(ball)
            label = None
            if planet.name in labeled:
                label = doc.text(planet.name, x=0, y=0, text_anchor="middle").as_role("caption")
            self.labels.append(label)
        self.rings = rings
        self.show(0.0)

    def show(self, seconds: float) -> None:
        """Turn every planet to where it is after *seconds*."""
        toward = np.array(self.camera.position) / np.linalg.norm(self.camera.position)
        places = []
        for planet in self.planets:
            radius = distance(planet.au)
            angle = math.radians(EARTH_TURN * seconds / planet.au ** 1.5)
            places.append(np.array([radius * math.cos(angle), 0.0, -radius * math.sin(angle)]))
        spots = self.sun.project_points(places)
        for planet, ball, label, where, spot in zip(self.planets, self.bodies, self.labels, places, spots, strict=True):
            point = vs.Point(float(spot[0]), float(spot[1]))
            frame = planet.radius * SIZE * 2.4 * self.scale
            sunward = math.degrees(math.atan2(self.center.y - point.y, self.center.x - point.x) - self.lit_angle)
            ball.matrix = vs.Matrix.translate(point.x, point.y) @ vs.Matrix.rotate(sunward) \
                @ vs.Matrix.translate(-frame / 2, -frame / 2)
            behind = float(where @ toward) < 0
            covered = math.hypot(point.x - self.center.x, point.y - self.center.y) < SUN * self.scale
            ball.opacity = 0 if behind and covered else 1
            if label is not None:
                label.x, label.y = point.x, point.y + frame / 2 + 18
                label.opacity = ball.opacity
